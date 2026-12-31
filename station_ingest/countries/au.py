"""Join reported Australian RDS codes to the licensed ACMA FM station book."""

import csv
import re
from base64 import b64decode
from collections import defaultdict
from io import BytesIO
from posixpath import join
from xml.etree import ElementTree
from zipfile import ZipFile

from ..matching import import_streams
from ..normalization import frequency_hz
from ..pdf_tables import read_pages
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources


BOOK_URL = "https://www.acma.gov.au/sites/default/files/2026-07/2%20VHF%20FM%20Radio%20in%20Callsign%20Order.pdf"
EXCEL_URL = "https://www.acma.gov.au/sites/default/files/2026-10/BroadcastTransmitterExcel.zip"
RDS_URL = "https://www.tvchannellists.com/wiki/index.php?title=List_of_RDS-enabled_radio_stations_in_Australia&oldid=206383"
ECC_URL = "https://ecommerce.sist.si/catalog/standards/iec/a9170081-7d7e-4d69-b316-231429d024c0/iec-62106-4-2018"
LINE = re.compile(
    r"(?:(?P<call>[1-8][A-Z][A-Z0-9-]*)\s+)?(?P<area>.+?)\s+(?P<mhz>\d{2,3}\.\d+)\s+"
    r"(?P<purpose>.+?)\s+(?P<pol>[A-Z]+)\s+(?:OD|DA|D|N)\s+(?P<power>[\d.]+k?)\s+"
    r"(?P<lat>-?\d+\s+\d+\s+\d+)\s+(?P<lon>-?\d+\s+\d+\s+\d+)\s+(?P<licence>\d+)"
)
POLARIZATION = {"H": "horizontal", "V": "vertical", "M": "mixed", "C": "circular"}


def decimal_degrees(value):
    value = value.strip()
    hemisphere = value[-1:] in {"N", "S", "E", "W"}
    degrees, minutes, seconds = (value[:-1] if hemisphere else value).split()
    result = abs(int(degrees)) + int(minutes) / 60 + int(seconds) / 3600
    return -result if degrees.startswith("-") or value.endswith(("S", "W")) else result


def station_rows(source):
    if b64decode(source["content"][:8]).startswith(b"PK"):
        yield from excel_station_rows(source)
        return
    seen = set()
    for page, text in enumerate(read_pages(source), 1):
        for line in text.splitlines():
            match = LINE.fullmatch(" ".join(line.split()))
            if not match or not match["call"]:
                continue
            row = match.groupdict()
            key = row["licence"], row["mhz"], row["lat"], row["lon"], row["call"]
            if key not in seen:
                seen.add(key)
                yield row, page


def excel_station_rows(source):
    fields = {"Callsign": "call", "Area Served": "area", "Frequency(MHz)": "mhz", "Polarisation": "pol",
              "Maximum ERP (W)": "power", "Latitude": "lat", "Longitude": "lon", "Licence Number": "licence",
              "Site Name": "site", "Site id": "site_code", "Antenna Height (m)": "height", "Status": "licence_status"}
    with ZipFile(BytesIO(b64decode(source["content"], validate=True))) as bundle:
        workbooks = [name for name in bundle.namelist() if name.lower().endswith(".xlsx")]
        if len(workbooks) != 1:
            raise ValueError("Expected one ACMA workbook in the Excel archive")
        with ZipFile(BytesIO(bundle.read(workbooks[0]))) as workbook:
            sheets = ElementTree.fromstring(workbook.read("xl/workbook.xml"))
            fm = next(sheet for sheet in sheets.findall(".//{*}sheet") if sheet.get("name") == "FM")
            relationship_id = next(value for name, value in fm.attrib.items() if name.endswith("}id"))
            relationships = ElementTree.fromstring(workbook.read("xl/_rels/workbook.xml.rels"))
            target = next(item.get("Target") for item in relationships if item.get("Id") == relationship_id)
            path = target[1:] if target.startswith("/") else join("xl", target)
            shared = ElementTree.fromstring(workbook.read("xl/sharedStrings.xml"))
            strings = ["".join(node.text or "" for node in item.findall(".//{*}t")) for item in shared]
            rows = ElementTree.fromstring(workbook.read(path)).findall(".//{*}row")

    def values(row):
        result = {}
        for cell in row.findall("{*}c"):
            value = cell.findtext("{*}v")
            if value is not None:
                address = cell.get("r").rstrip("0123456789")
                result[address] = strings[int(value)].strip() if cell.get("t") == "s" else value
        return result

    columns = {key: fields[value] for key, value in values(rows[0]).items() if value in fields}
    if set(columns.values()) != set(fields.values()):
        raise ValueError("Unexpected columns in the ACMA FM worksheet")
    seen = set()
    for row in rows[1:]:
        cells = values(row)
        entry = {field: cells.get(key, "") for key, field in columns.items()}
        key = tuple(entry[field] for field in ("call", "mhz", "licence", "site_code", "lat", "lon"))
        if not entry["call"] or not entry["mhz"] or entry["licence_status"] != "Issued" or key in seen:
            continue
        seen.add(key)
        yield entry, f"FM worksheet row {row.get('r')}"


class AustraliaImporter:
    country_code = "AU"

    def __init__(self, root):
        self.source_urls = {"acma": EXCEL_URL}
        self.snapshot_path = root / ".cache/au-acma.json"
        self.output_path = root / ".cache/au-acma.sqlite"
        with (root / "sources/au-tvcl-pi.csv").open(encoding="utf-8", newline="") as file:
            self.rds = {(row["callsign"], frequency_hz(row["mhz"])): row for row in csv.DictReader(file)}

    def check_sources(self, snapshot):
        if not any(station_rows(snapshot["acma"])):
            raise ValueError("No FM rows in the ACMA station book")

    def populate(self, db, snapshot):
        source = snapshot["acma"]
        rows = list(station_rows(source))
        station_keys = defaultdict(set)
        for row, _ in rows:
            station_keys[row["call"], frequency_hz(row["mhz"])].add((row["licence"], row["area"]))
        programmes = {}
        national_ids = set()
        for index, (row, page) in enumerate(rows, 1):
            call, area, hz = row["call"], row["area"], frequency_hz(row["mhz"])
            site_id, transmission_id = f"au-site-{index}", f"au-fm-{index}"
            location = f"FM station book page {page}" if isinstance(page, int) else page
            locator = f"ACMA {location}, licence {row['licence']}, {call}"
            key = call, hz
            rds = self.rds.get(key) if len(station_keys[key]) == 1 else None
            # A call sign can serve different local streams. Keep reported PI rows
            # separate from other frequencies carrying the same call sign.
            programme_id = f"au-programme-{call.lower()}"
            if rds:
                programme_id += f"-{rds['pi'].lower()}"
            if programme_id not in programmes:
                programmes[programme_id] = {"name": call, "aliases": []}
                db.execute("INSERT INTO programmes (programme_id, name, country_code) VALUES (?, ?, 'AU')",
                           (programme_id, call))
                add_source(db, "programme", programme_id, "name", call, source, locator)
            if rds and rds["alias"]:
                programmes[programme_id]["aliases"].append(rds["alias"])
                if rds["alias"] in {"Triple J", "ABC Classic"}:
                    national_ids.add(programme_id)
            site_name = row.get("site") or area
            db.execute("""
                INSERT INTO transmitter_sites (site_id, name, country_code, latitude_deg, longitude_deg, locality)
                VALUES (?, ?, 'AU', ?, ?, ?)
            """, (site_id, site_name, decimal_degrees(row["lat"]) if row["lat"] else None,
                  decimal_degrees(row["lon"]) if row["lon"] else None, area))
            for field, raw in (("name", site_name), ("latitude_deg", row["lat"]), ("longitude_deg", row["lon"])):
                if raw:
                    add_source(db, "transmitter_site", site_id, field, raw, source, locator)
            power = row["power"]
            erp = float(power.removesuffix("k")) * (1000 if power.endswith("k") else 1) if power else None
            height = row.get("height") or None
            pi = int(rds["pi"], 16) if rds else None
            # Only Australian country identifiers can inherit the Australian ECC.
            ecc = 0xF0 if pi is not None and 1 <= pi >> 12 <= 8 else None
            ps = (rds["ps"] or None) if rds else None
            db.execute("""
                INSERT INTO fm_transmissions (transmission_id, programme_id, site_id, frequency_hz, pi, ecc,
                    ecc_origin, pi_verification, rds_ps, erp_w, erp_max_w, polarization, antenna_height_agl_m, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'unknown')
            """, (transmission_id, programme_id, site_id, hz, pi, ecc, "derived" if ecc else None,
                  "unverified" if pi else None, ps, erp if isinstance(page, int) else None,
                  erp if isinstance(page, str) else None, POLARIZATION.get(row["pol"]), height))
            for field, value in (("programme_id", call), ("site_id", site_name), ("frequency_hz", row["mhz"]),
                                 ("erp_w" if isinstance(page, int) else "erp_max_w", power),
                                 ("antenna_height_agl_m", height), ("polarization", row["pol"]),
                                 ("status", row.get("licence_status", "licensed"))):
                if value:
                    add_source(db, "fm_transmission", transmission_id, field, value, source, locator)
            if rds:
                ref = f"{call}, {rds['mhz']} MHz"
                for field, value in (("pi", rds["pi"]), ("rds_ps", ps)):
                    if value:
                        add_source(db, "fm_transmission", transmission_id, field, value,
                                   {**source, "url": RDS_URL}, ref, "third-party", "reported")
            if ecc:
                add_source(db, "fm_transmission", transmission_id, "ecc", "F0",
                           {**source, "url": ECC_URL}, "IEC 62106-4 Table 3, Australia", "standard", "derived")
        catalogue = snapshot["radio_browser"]
        import_streams(db, programmes, catalogue["url"], radio_catalogue(catalogue, "AU"), [],
                       national_ids=national_ids)
        validate_fm_sources(db, "AU", len(rows), ("frequency_hz", "programme_id", "site_id", "status"))
        return len(rows)
