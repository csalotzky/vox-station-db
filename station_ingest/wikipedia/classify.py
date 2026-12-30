"""Decide what a table is (FM, DAB, TV, ...) and whether its rows are active or former.

Value tests beat words: a table is FM when most cells of its frequency column lie in 87.5-108.0 MHz,
whatever the heading says. Words only decide the status, the "other site" rejection and the label of
rejected tables. An unclear status stays ``unknown``; it is never guessed.
"""

from dataclasses import dataclass, field
from decimal import Decimal
import re

from ..normalization import name_key
from .values import dab_channel, is_no_value, parse_mhz


FM_BAND = (Decimal("87.5"), Decimal("108.0"))
TV_BANDS = ((Decimal("40"), Decimal("87.4")), (Decimal("108.1"), Decimal("900")))
SHARE = 0.6
YEAR = re.compile(r"(?<!\d)(1[89]\d{2}|20\d{2})(?!\d)")


@dataclass
class Verdict:
    table_index: int
    kind: str
    accepted: bool
    reason: str | None
    status: str
    status_basis: str
    fm_share: float
    column_map: object
    notes: list = field(default_factory=list)


def has_word(key, word):
    """Word test on normalized text: short words must be whole tokens, longer ones may be prefixes."""
    word = name_key(word)
    if not word:
        return False
    pattern = rf"(?<![a-z0-9]){re.escape(word)}" + (r"(?![a-z0-9])" if len(word) <= 3 else "")
    return re.search(pattern, key) is not None


def has_any(key, words):
    return any(has_word(key, word) for word in words)


def table_texts(table):
    """Normalized caption, title and headings, deepest first."""
    texts = [table.caption, table.title, *reversed(table.heading_path)]
    return [key for key in (name_key(text) for text in texts) if key]


def table_status(table, language):
    """Status from the table's own words and all parent headings; the deepest hit decides."""
    for text in table_texts(table):
        if has_any(text, language.status_former_words):
            return "former", text
        if has_any(text, language.status_active_words):
            return "active", text
    return "unknown", ""


def column_cells(table, spec):
    return [row.cells[spec.index] for row in table.body_rows
            if spec.index < len(row.cells) and (row.cells[spec.index].text or row.cells[spec.index].sort_value)]


def band_share(cells, unit, bands):
    if not cells:
        return 0.0
    hits = 0
    for cell in cells:
        values = parse_mhz(cell.text, unit or "MHz", cell.sort_value)
        if any(low <= value <= high for value in values for low, high in bands):
            hits += 1
    return hits / len(cells)


def dab_share(cells):
    return sum(1 for cell in cells if dab_channel(cell.text)) / len(cells) if cells else 0.0


def reject(table, kind, reason, status, basis, share, column_map, notes=()):
    return Verdict(table.index, kind, False, reason, status, basis, share, column_map, list(notes))


def classify_table(table, column_map, language, override=None):
    """Return the ``Verdict`` for a table; ``override`` is the per-page data override, if any."""
    override = override or {}
    status, basis = table_status(table, language)
    if "status" in override:
        status, basis = override["status"], "override"
    if override.get("skip"):
        return reject(table, "other", "override_skip", status, basis, 0.0, column_map)
    if not table.header_rows or not table.body_rows or len({label for label in table.column_headers if label}) < 2:
        return reject(table, "other", "not_a_data_table", status, basis, 0.0, column_map)
    texts = table_texts(table)
    freq = column_map.get("frequency_hz")
    cells = column_cells(table, freq) if freq else []
    share = band_share(cells, freq.unit if freq else None, (FM_BAND,)) if freq else 0.0
    block = column_map.get("dab_channel")
    dab_signal = bool(column_map.get("sid") or column_map.get("eid")
                      or (block and dab_share(column_cells(table, block)) >= SHARE))
    kind = "other"
    if freq and freq.unit and freq.unit.lower() == "khz":
        kind = "am"
    elif freq and share >= SHARE:
        kind = "fm"
    elif dab_signal:
        kind = "dab"
    elif any(has_any(text, language.table_words.get("am", ())) for text in texts):
        kind = "am"
    elif freq and (any(has_any(text, language.table_words.get("tv", ())) for text in texts)
                   or band_share(cells, freq.unit, TV_BANDS) >= SHARE):
        kind = "tv"
    elif any(has_any(text, language.table_words.get("dab", ())) for text in texts):
        kind = "dab"
    if kind in {"fm", "dab"} and (column_map.get("elsewhere") or any(
            has_any(text, language.table_words.get("other_site", ())) for text in texts)):
        return reject(table, kind, "other_site", status, basis, share, column_map)
    if kind == "fm":
        if not column_map.get("programme"):
            return reject(table, kind, "no_programme_column", status, basis, share, column_map)
        return Verdict(table.index, kind, True, None, status, basis, share, column_map)
    if kind == "dab":
        if not column_map.get("sid"):
            return reject(table, kind, "dab_no_sid", status, basis, share, column_map)
        return Verdict(table.index, kind, True, None, status, basis, share, column_map)
    if kind in {"tv", "am"}:
        return reject(table, kind, kind, status, basis, share, column_map)
    if not freq:
        for column in column_map.columns:
            if column.field is None and band_share(column_cells(table, column), column.unit, (FM_BAND,)) >= SHARE:
                return reject(table, "fm", "unrecognised_columns", status, basis, share, column_map)
    recognised = column_map.fields - {"ignore"}
    return reject(table, "other", "no_frequency_column" if recognised else "unrecognised", status, basis, share, column_map)


def cell_at(row, spec):
    return row.cells[spec.index] if spec and spec.index < len(row.cells) else None


def row_evidence(row, column_map, language, as_of, notes=None):
    """Return ``(evidence, planned)``: ``former``, ``active`` or ``None`` from the row itself."""
    notes = [] if notes is None else notes
    key_specs = [column_map.get(name) for name in ("frequency_hz", "programme", "pi", "pi_switched", "status", "end_date")]
    key_cells = [cell for cell in (cell_at(row, spec) for spec in key_specs) if cell is not None]
    scanned = " ".join(cell.text for cell in key_cells)
    if any(pattern.search(scanned) for pattern in language.row_planned_patterns):
        return None, True
    evidence = None
    if row.struck or row.greyed or any(cell.struck for cell in key_cells if cell.text):
        evidence = "former"
    if any(pattern.search(scanned) for pattern in language.row_former_patterns):
        evidence = "former"
    for text in (name_key(" ".join(row.context)),) if row.context else ():
        if has_any(text, language.status_former_words):
            evidence = "former"
        elif evidence is None and has_any(text, language.status_active_words):
            evidence = "active"
    status_cell = cell_at(row, column_map.get("status"))
    if status_cell and status_cell.text and not is_no_value(status_cell.text, language.no_value):
        key = name_key(status_cell.text)
        if has_any(key, language.status_former_words):
            evidence = "former"
        elif has_any(key, language.status_active_words):
            evidence = evidence or "active"
        else:
            notes.append(f"status_text_unrecognised:{status_cell.text}")
    end_cell = cell_at(row, column_map.get("end_date"))
    if end_cell and end_cell.text and not is_no_value(end_cell.text, language.no_value):
        years = [int(year) for year in YEAR.findall(end_cell.text)]
        if years and max(years) <= as_of.year:
            evidence = "former"
        elif not years:
            notes.append(f"end_date_unparsed:{end_cell.text}")
    return evidence, False


def combine_status(table_status_value, evidence, notes):
    """Row status from the table status and the row's own evidence."""
    if evidence == "former":
        return "former"
    if table_status_value == "former":
        if evidence == "active":
            notes.append("status_conflict")
            return "unknown"
        return "former"
    return evidence or table_status_value
