"""Turn the rows of accepted tables into candidate transmissions.

Multi-value cells are read with the type-aware extractors of ``values`` and aligned across fields.
When the alignment is not provable the row is quarantined: a wrong PI is worse than a missing one.
"""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date
import re
from typing import TYPE_CHECKING

from .classify import cell_at, classify_table, combine_status, row_evidence
from .columns import map_columns
from .tables import PageInfo, parse_tables
from .values import (
    clean_name, clean_ps, dab_channel, is_no_value, parse_eid, parse_erp, parse_frequencies, parse_number, parse_pi,
    parse_polarization, parse_sid,
)


if TYPE_CHECKING:
    from .mediawiki import PageRecord


@dataclass
class CandidateRow:
    page: PageInfo
    table_index: int
    row_index: int
    locator: str
    kind: str
    status: str
    site_name: str
    site_lat: float | None = None
    site_lon: float | None = None
    wikidata_qid: str | None = None
    programme_name: str | None = None
    programme_link_title: str | None = None
    region: str | None = None
    sid: int | None = None
    sid_kind: str | None = None
    eid: int | None = None
    ensemble_name: str | None = None
    dab_channel: str | None = None
    frequency_hz: int | None = None
    pi: str | None = None
    pi_pattern: str | None = None
    pi_role: str | None = None
    rds_ps: str | None = None
    erp_w: float | None = None
    erp_max_w: float | None = None
    erp_qualifier: str | None = None
    polarization: str | None = None
    antenna_height_agl_m: float | None = None
    raw: dict = field(default_factory=dict)
    locators: dict = field(default_factory=dict)
    flags: list = field(default_factory=list)
    pairing: str = "explicit"
    quarantined: bool = False
    frequencies_hz: list = field(default_factory=list)
    context: tuple = ()
    pi_source: "PageRecord | None" = None


@dataclass
class TableReport:
    table_index: int
    heading_path: tuple
    headers: list
    kind: str
    accepted: bool
    reason: str | None
    status: str
    status_basis: str
    override: dict | None = None
    unrecognised_columns: list = field(default_factory=list)
    flags: list = field(default_factory=list)
    rows: int = 0
    candidates: int = 0
    quarantined: int = 0
    skipped: Counter = field(default_factory=Counter)


@dataclass
class PageResult:
    page: PageInfo
    tables: list
    candidates: list
    quarantine: list


def align(lists):
    """Align value lists of one row.

    ``lists`` maps a name to ``(values, inherited)``. Returns ``(pairing, combinations)`` where each
    combination maps a name to a value index (or ``None`` for an empty list); ``pairing`` is
    ``explicit``, ``broadcast``, ``zip`` or ``ambiguous`` (``combinations`` is then empty).
    """
    multi = {name: (len(values), inherited) for name, (values, inherited) in lists.items() if len(values) > 1}
    single = {name: (0 if values else None) for name, (values, _) in lists.items() if len(values) <= 1}
    if not multi:
        return "explicit", [single]
    if len(multi) == 1:
        name = next(iter(multi))
        return "broadcast", [{**single, name: index} for index in range(multi[name][0])]
    lengths = {length for length, _ in multi.values()}
    if len(lengths) > 1 or any(inherited for _, inherited in multi.values()):
        return "ambiguous", []
    return "zip", [{**single, **{name: index for name in multi}} for index in range(lengths.pop())]


def shared(cell):
    """A cell filled from above, or spanning several rows, belongs to all those rows as one value."""
    return cell is not None and (cell.inherited_from is not None or cell.row_span != 1)


def site_name(page, language):
    for prefix in language.site_title_prefixes:
        if page.title.startswith(prefix) and len(page.title) > len(prefix):
            return page.title[len(prefix):]
    return page.title


def strip_status_marks(text, language):
    """Remove ``(bis 2019)``-style former and planned markers from a programme name."""
    for pattern in (*language.row_former_patterns, *language.row_planned_patterns):
        text = pattern.sub(" ", text)
    return clean_name(text)


class RowReader:
    """Read the typed values of one row; ``problems`` collects everything that did not parse."""

    def __init__(self, table, row, column_map, language):
        self.table, self.row, self.map, self.language = table, row, column_map, language
        self.raw, self.locators, self.problems = {}, {}, []

    def cell(self, name):
        spec = self.map.get(name)
        cell = cell_at(self.row, spec)
        if cell is not None and not cell.hidden:
            self.raw[name] = cell.text
            self.locators[name] = cell.locator
        return spec, cell

    def present(self, cell):
        return cell is not None and not is_no_value(cell.text, self.language.no_value)

    def frequencies(self):
        spec, cell = self.cell("frequency_hz")
        if cell is None or not (cell.text or cell.sort_value):
            return [], None
        values, problems = parse_frequencies(cell.text, spec.unit or "MHz", cell.sort_value)
        self.problems.extend(problems)
        return values, cell

    def programmes(self):
        spec, cell = self.cell("programme")
        if not self.present(cell):
            return [], cell, None
        lines = [strip_status_marks(line, self.language) for line in cell.lines] or [cell.text]
        lines = [line for line in lines if line]
        if len(lines) > 1 and len(cell.links) == len(lines):
            return [(line, link["title"]) for line, link in zip(lines, cell.links)], cell, None
        if len(lines) > 1:
            return [(strip_status_marks(cell.text, self.language), cell.links[0]["title"] if cell.links else None)], cell, \
                "programme_multiline"
        if not lines:
            return [], cell, None
        return [(lines[0], cell.links[0]["title"] if cell.links else None)], cell, None

    def pi_tokens(self):
        tokens, inherited = [], False
        for name, forced in (("pi", None), ("pi_switched", "switched")):
            spec, cell = self.cell(name)
            if not self.present(cell):
                continue
            found, problems = parse_pi(cell.text, self.language.pi_switched_words)
            self.problems.extend(problems)
            marked = any(token.role == "switched" for token in found)
            for token in found:
                role = forced or token.role or ("main" if marked else None)
                tokens.append((token, role))
            inherited = inherited or shared(cell)
        return tokens, inherited

    def ps_values(self):
        spec, cell = self.cell("rds_ps")
        if not self.present(cell):
            return []
        return [clean_ps(line) for line in cell.lines if clean_ps(line)] or [clean_ps(cell.text)]

    def erp(self, name):
        spec, cell = self.cell(name)
        if not self.present(cell):
            return None, None
        erp, problem = parse_erp(cell.text, spec.unit or "kW", self.language.no_value)
        if problem:
            self.problems.append(f"{name}:{problem}")
        return erp.watts, erp.qualifier

    def polarization(self):
        spec, cell = self.cell("polarization")
        if cell is None:
            return None
        value, problem = parse_polarization(cell.text, self.language.polarization, self.language.no_value)
        if problem:
            self.problems.append(problem)
        return value

    def number(self, name):
        spec, cell = self.cell(name)
        if cell is None:
            return None
        value, problem = parse_number(cell.text, self.language.no_value)
        if problem:
            self.problems.append(f"{name}:{problem}")
        return value

    def text(self, name):
        spec, cell = self.cell(name)
        return cell.text if self.present(cell) else None


def extract_fm_row(table, row, verdict, language, as_of, page, counters):
    notes = []
    evidence, planned = row_evidence(row, verdict.column_map, language, as_of, notes)
    if planned:
        counters["planned"] += 1
        return []
    status = combine_status(verdict.status, evidence, notes)
    reader = RowReader(table, row, verdict.column_map, language)
    frequencies, frequency_cell = reader.frequencies()
    programmes, programme_cell, programme_problem = reader.programmes()
    if not frequencies:
        counters["no_frequency"] += 1
        return []
    if not programmes:
        counters["no_programme"] += 1
        return []
    pis, pi_inherited = reader.pi_tokens()
    ps_values = reader.ps_values()
    erp_w, erp_qualifier = reader.erp("erp_w")
    erp_max_w, max_qualifier = reader.erp("erp_max_w")
    base = dict(
        page=page, table_index=table.index, row_index=row.source_index,
        locator=(frequency_cell or programme_cell).locator, kind="fm", status=status,
        site_name=site_name(page, language), site_lat=page.lat, site_lon=page.lon, wikidata_qid=page.wikidata_qid,
        region=reader.text("region"), erp_w=erp_w, erp_max_w=erp_max_w, erp_qualifier=erp_qualifier or max_qualifier,
        polarization=reader.polarization(), antenna_height_agl_m=reader.number("antenna_height_agl_m"),
        raw=reader.raw, locators=reader.locators, context=row.context,
    )
    flags = [*notes, *reader.problems]
    if programme_problem:
        flags.append(programme_problem)
    distinct_programmes = list(dict.fromkeys(programmes))
    pairing, combinations = ("ambiguous", []) if programme_problem else align({
        "frequency": (frequencies, shared(frequency_cell)),
        "pi": ([token for token, _ in pis], pi_inherited),
        "programme": (distinct_programmes, shared(programme_cell)),
    })
    if pairing == "ambiguous":
        counters["quarantined"] += 1
        flags.append("pairing_ambiguous")
        return [CandidateRow(
            **base, programme_name=distinct_programmes[0][0], programme_link_title=distinct_programmes[0][1],
            frequencies_hz=list(frequencies), pairing="ambiguous", quarantined=True, flags=flags)]
    result = []
    for combination in combinations:
        pi_index = combination["pi"]
        token, role = pis[pi_index] if pi_index is not None else (None, None)
        name, link = distinct_programmes[combination["programme"]]
        ps = None
        if ps_values:
            if len(ps_values) == 1:
                ps = ps_values[0]
            elif len(ps_values) == len(pis) and pi_index is not None:
                ps = ps_values[pi_index]
        candidate_flags = list(flags)
        if len(ps_values) > 1 and ps is None:
            candidate_flags.append("ps_unaligned")
        result.append(CandidateRow(
            **base, programme_name=name, programme_link_title=link, frequency_hz=frequencies[combination["frequency"]],
            pi=token.value if token and token.kind == "exact" else None,
            pi_pattern=token.value if token and token.kind == "pattern" else None,
            pi_role=(role or "unknown") if token else None, rds_ps=ps, pairing=pairing, flags=candidate_flags))
    return result


def extract_dab_row(table, row, verdict, language, as_of, page, counters):
    notes = []
    evidence, planned = row_evidence(row, verdict.column_map, language, as_of, notes)
    if planned:
        counters["planned"] += 1
        return []
    status = combine_status(verdict.status, evidence, notes)
    reader = RowReader(table, row, verdict.column_map, language)
    programmes, programme_cell, programme_problem = reader.programmes()
    _, sid_cell = reader.cell("sid")
    sids = []
    if reader.present(sid_cell):
        for line in (sid_cell.lines or [sid_cell.text]):
            sid, kind, problem = parse_sid(line)
            if problem:
                reader.problems.append(problem)
            else:
                sids.append((sid, kind))
    if not sids:
        counters["no_sid"] += 1
        return []
    _, channel_cell = reader.cell("dab_channel")
    channel = dab_channel(channel_cell.text) if channel_cell else None
    _, eid_cell = reader.cell("eid")
    eid, problem = parse_eid(eid_cell.text) if reader.present(eid_cell) else (None, None)
    if problem:
        reader.problems.append(problem)
    _, ensemble_cell = reader.cell("ensemble")
    base = dict(
        page=page, table_index=table.index, row_index=row.source_index, locator=sid_cell.locator, kind="dab",
        status=status, site_name=site_name(page, language), site_lat=page.lat, site_lon=page.lon,
        wikidata_qid=page.wikidata_qid, eid=eid, dab_channel=channel,
        ensemble_name=ensemble_cell.text if reader.present(ensemble_cell) else None,
        erp_w=reader.erp("erp_w")[0], polarization=reader.polarization(),
        raw=reader.raw, locators=reader.locators, context=row.context,
    )
    flags = [*notes, *reader.problems]
    distinct = list(dict.fromkeys(programmes))
    pairing, combinations = ("ambiguous", []) if programme_problem else align({
        "sid": (sids, shared(sid_cell)),
        "programme": (distinct, shared(programme_cell)),
    })
    if pairing == "ambiguous":
        counters["quarantined"] += 1
        return [CandidateRow(**base, flags=[*flags, "pairing_ambiguous"], pairing="ambiguous", quarantined=True)]
    result = []
    for combination in combinations:
        sid, kind = sids[combination["sid"]]
        name, link = distinct[combination["programme"]] if combination["programme"] is not None else (None, None)
        result.append(CandidateRow(**base, sid=sid, sid_kind=kind, programme_name=name, programme_link_title=link,
                                   pairing=pairing, flags=list(flags)))
    return result


def extract_page(page, html, language, country=None, as_of=None):
    """Parse one article revision and return its candidate rows and a per-table report."""
    as_of = as_of or date.today()
    overrides = (country.overrides if country else {}).get(f"{page.lang}:{page.title}", {})
    reports, candidates, quarantine = [], [], []
    for table in parse_tables(html, page):
        override = overrides.get(f"table_{table.index + 1}")
        column_map = map_columns(table, language, (override or {}).get("columns"))
        verdict = classify_table(table, column_map, language, override)
        report = TableReport(
            table_index=table.index, heading_path=table.heading_path, headers=table.column_headers, kind=verdict.kind,
            accepted=verdict.accepted, reason=verdict.reason, status=verdict.status, status_basis=verdict.status_basis,
            override=override, unrecognised_columns=[column.header for column in column_map.unrecognised],
            flags=list(column_map.flags), rows=len(table.body_rows),
        )
        reports.append(report)
        if not verdict.accepted:
            continue
        extract = extract_fm_row if verdict.kind == "fm" else extract_dab_row
        for row in table.body_rows:
            for candidate in extract(table, row, verdict, language, as_of, page, report.skipped):
                (quarantine if candidate.quarantined else candidates).append(candidate)
                report.candidates += not candidate.quarantined
                report.quarantined += candidate.quarantined
    return PageResult(page, reports, candidates, quarantine)
