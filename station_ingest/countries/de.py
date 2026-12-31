"""Import unambiguous FM and DAB assignments from the German Public Value workbook."""

from collections import defaultdict
from decimal import InvalidOperation
import json
import re

from ..dab_register import DabAssignment, populate_sid_register
from ..matching import import_streams
from ..normalization import frequency_hz
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources
from ..wikipedia.combine import WikipediaFill
from ..xlsx import worksheet_rows


ECC = {
    "value": "E0",
    "pi_prefix": ("1", "D"),
    "locator": "Page 10, Table 3, Germany, DAB country nibble 1 or D",
    "url": "https://www.etsi.org/deliver/etsi_TS/101700_101799/101756/02.01.01_60/ts_101756v020101p.pdf#page=10",
    "retrieved_on": "2026-12-30",
}


def exact_assignments(pi_cell, frequency_cell):
    codes = {part.strip().upper() for part in pi_cell.split(";")}
    if len(codes) != 1:
        return []
    code = codes.pop()
    if not re.fullmatch(r"[0-9A-F]{4}", code) or code == "0000":
        return []
    try:
        frequencies = {frequency_hz(part.strip()) for part in frequency_cell.split(";")}
    except (ValueError, InvalidOperation):
        return []
    return [(code, hz) for hz in sorted(frequencies)]


def fm_rows(source, sheet):
    headers = ("Gebiet", "Enthaltene Programme", "UKW", "piCode (RDS)", "Frequenz UKW")
    grid = worksheet_rows(source, sheet)
    if not grid:
        raise ValueError(f"Empty Public Value sheet {sheet}")
    columns = {" ".join(label.split()).removesuffix(" [MHz]"): column for column, label in grid[0][1].items()}
    if not set(headers) <= columns.keys():
        raise ValueError(f"Unexpected Public Value headers in {sheet}")
    for number, row in grid[1:]:
        area, name, fm, pi, frequency = (row.get(columns[label], "") for label in headers)
        if fm == "1" and area and name:
            yield area, name, (sheet, number, area, pi, frequency)


def register_rows(source, sheet):
    areas = dict.fromkeys(area for area, _, _ in fm_rows(source, sheet))
    result = defaultdict(list)
    for area in areas:
        regional_sheet = area.replace("/", "-")
        for _, name, ref in fm_rows(source, regional_sheet):
            for code, hz in exact_assignments(ref[3], ref[4]):
                result[name, code, hz].append(ref)
    if not result:
        raise ValueError(f"No unambiguous FM assignments in {sheet}")
    return result


def dab_tokens(raw):
    return {value.strip().upper().removeprefix("0X") for value in raw.split(";") if value.strip()}


def dab_sheet(source, sheet):
    grid = worksheet_rows(source, sheet)
    if not grid:
        raise ValueError(f"Empty Public Value sheet {sheet}")
    columns = {re.sub(r"\s+", "", value).removesuffix("[MHz]").removesuffix("+"): col
               for col, value in grid[0][1].items()}
    headers = ("Gebiet", "EnthalteneProgramme", "DAB", "SID(DAB)", "Ensemble-ID", "Ensemble-Block")
    if not set(headers) <= columns.keys():
        raise ValueError(f"Missing Public Value DAB columns in {sheet}")
    for number, cells in grid[1:]:
        area, name, dab, sid, eid, block = (cells.get(columns[label], "") for label in headers)
        if dab == "1" and area and name:
            yield number, area, name, sid, eid, block


def dab_assignments(source, summary_sheet, edition):
    areas = dict.fromkeys(area for _, area, *_ in dab_sheet(source, summary_sheet))
    for area in areas:
        sheet = area.replace("/", "-")
        for number, _, name, raw_sid, raw_eid, block in dab_sheet(source, sheet):
            sids = dab_tokens(raw_sid)
            if len(sids) != 1 or not re.fullmatch(r"[1D][0-9A-F]{3}", sid := next(iter(sids))):
                continue
            eids = sorted(eid for eid in dab_tokens(raw_eid) if re.fullmatch(r"[1D][0-9A-F]{3}", eid))
            locator = f"{edition}, {sheet}, row {number}"
            for eid in eids or [None]:
                descriptor = f"Ensemble {eid}" if eid else f"{area} {block or 'ensemble unspecified'}"
                # Preserve the block list without assuming that it aligns by index with the EIDs.
                yield DabAssignment(sid, name, source, locator, eid, descriptor, block or None)


class GermanyImporter:
    country_code = "DE"

    def __init__(self, root):
        self.config = json.loads((root / "sources/de-public-value.json").read_text(encoding="utf-8"))
        self.official_urls = {"public_value": self.config["url"]}
        self.fill = WikipediaFill(root, self.country_code)
        self.source_urls = self.official_urls
        self.snapshot_path = root / ".cache/de-public-value.json"
        self.output_path = root / ".cache/de-public-value.sqlite"

    def fetch_sources(self):
        return self.fill.fetch_sources(self.official_urls)

    def check_sources(self, snapshot):
        register_rows(snapshot["public_value"], self.config["sheet"])
        self.fill.check_sources(snapshot)

    def populate(self, db, snapshot):
        source = snapshot["public_value"]
        rows = register_rows(source, self.config["sheet"])
        catalogue = snapshot["radio_browser"]
        programmes = {}
        for (name, code, hz), references in rows.items():
            # Preserve the exact service label, including regional qualifiers and punctuation.
            programme_id = "de-programme-" + name.encode().hex()
            transmission_id = f"{programme_id}-{code.lower()}-{hz}"
            if programme_id not in programmes:
                programmes[programme_id] = {"name": name, "aliases": []}
                db.execute("INSERT INTO programmes (programme_id, name, country_code) VALUES (?, ?, 'DE')",
                           (programme_id, name))
                add_source(db, "programme", programme_id, "name", name, source,
                           f"{self.config['edition']}, {references[0][0]}, row {references[0][1]}")
            ecc = int(ECC["value"], 16) if code[0] in "1D" else None
            db.execute("""
                INSERT INTO fm_transmissions (
                    transmission_id, programme_id, frequency_hz, pi, ecc, ecc_origin, pi_verification, status
                ) VALUES (?, ?, ?, ?, ?, ?, 'unverified', 'unknown')
            """, (transmission_id, programme_id, hz, int(code, 16), ecc, "derived" if ecc is not None else None))
            for sheet, number, area, pi, frequency in references:
                locator = f"{self.config['edition']}, {sheet}, row {number}, {area}"
                for field, raw in (("pi", pi), ("frequency_hz", frequency), ("programme_id", name)):
                    add_source(db, "fm_transmission", transmission_id, field, raw, source, locator)
            if ecc is not None:
                add_source(db, "fm_transmission", transmission_id, "ecc", ECC["value"], ECC,
                           f"Page 10, Table 3, Germany, PI nibble {code[0]}", "standard", "derived")
        fields = ("pi", "frequency_hz", "programme_id")
        validate_fm_sources(db, self.country_code, len(rows), fields, require_site=False)
        added = self.fill.apply(db, snapshot, programmes)
        populate_sid_register(db, "DE", programmes, dab_assignments(source, self.config["sheet"],
                                                                  self.config["edition"]), ECC)
        import_streams(db, programmes, catalogue["url"], radio_catalogue(catalogue, self.country_code), [])
        if added:
            validate_fm_sources(db, self.country_code, len(rows) + added, fields, require_site=False)
        return len(rows) + added
