"""Import Danish FM frequency licences and reviewed SLKS network allocations."""

import csv
from datetime import datetime, timezone
from decimal import Decimal
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from io import StringIO
import json
import re
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

from ..normalization import frequency_hz, name_key
from ..storage import add_source


REGISTER = "https://frekvensregister.sdfi.dk/Search/ExportOption.aspx"
QUERY = dict.fromkeys("MMSI SFE SFS CuNo FPt FPf Lno1 Lno2 CuAdd CuAdd2 Fadd Type LG FCity CuCity CS CuName CuCVR CPCF CPCt UDF UDT IntHa IntSu UdMet GA PA".split(), "")
QUERY.update(SFE="108", SFS="87,5", LG="6", IntHa="false", IntSu="false")
EXPORT = REGISTER + "?" + urlencode(QUERY)
FM_TYPES = {"Lokale FM-sendere", "Landsdækkende FM-sendenet"}
COLUMNS = {"KalCase", "Navn", "Tilladelsestype", "Adresse", "Bynavn", "Postnummer",
           "SenderFreqStart", "SenderFreqEnd", "AntennaLocation", "Antennehojde", "Kote", "Sendeeffekt"}


class ExportFields(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = {}

    def handle_starttag(self, tag, attrs):
        element = dict(attrs)
        if tag == "input" and element.get("type") == "hidden" and "name" in element:
            self.fields[element["name"]] = element.get("value", "")


def decode_csv(body):
    try:
        return body.decode("utf-8-sig")
    except UnicodeDecodeError:
        return body.decode("cp1252")


def fetch_register():
    opener = build_opener(HTTPCookieProcessor(CookieJar()))
    with opener.open(EXPORT, timeout=30) as reply:
        page = ExportFields()
        page.feed(reply.read().decode(reply.headers.get_content_charset() or "utf-8"))
    if "__VIEWSTATE" not in page.fields:
        raise ValueError("The Danish register did not return its CSV export form")
    page.fields.update(__EVENTTARGET="_lnkOK", __EVENTARGUMENT="", _rbOption="0")
    with opener.open(Request(EXPORT, data=urlencode(page.fields).encode("ascii")), timeout=60) as reply:
        content = decode_csv(reply.read())
    list(fm_rows(content))
    return {"url": EXPORT, "retrieved_on": datetime.now(timezone.utc).date().isoformat(), "content": content}


def fm_rows(content):
    reader = csv.DictReader(StringIO(content), delimiter=";")
    if not COLUMNS.issubset(reader.fieldnames or ()):
        raise ValueError("The Danish export is missing expected frequency licence columns")
    seen = {}
    for number, row in enumerate(reader, 2):
        if row["Tilladelsestype"] not in FM_TYPES:
            continue
        start = Decimal(row["SenderFreqStart"].replace(",", "."))
        stop = Decimal(row["SenderFreqEnd"].replace(",", "."))
        if start != stop or not Decimal("87.5") <= start <= 108:
            continue
        hz = frequency_hz(str(start))
        match = re.fullmatch(r"([A-Z]\d+)\s*-\s*(\d+)", row["KalCase"].strip())
        if not match or not row["Navn"].strip():
            raise ValueError(f"Invalid Danish licence on CSV row {number}")
        licence, position = match.groups()
        key = licence, position, hz
        if key in seen:
            if row != seen[key]:
                raise ValueError(f"Conflicting Danish frequency assignments for {row['KalCase']}, {hz} Hz")
            continue
        seen[key] = row
        yield number, row, licence, position, hz
    if not seen:
        raise ValueError("No single-frequency FM licences in the Danish export")


def watts(value):
    match = re.fullmatch(r"([\d.,]+)\s*(kW|W)", value.strip(), re.I)
    if not match:
        return None
    return float(Decimal(match[1].replace(",", ".")) * (1000 if match[2].lower() == "kw" else 1))


def allocation_key(row, licence, position, hz):
    return licence, position, hz, name_key(row["Navn"]), name_key(row["Bynavn"])


class DenmarkImporter:
    country_code = "DK"
    uses_radio_browser = False
    source_urls = {"register": EXPORT}

    def __init__(self, root):
        self.snapshot_path = root / ".cache/dk-fm.json"
        self.output_path = root / ".cache/dk-fm.sqlite"
        self.allocations = json.loads((root / "sources/dk-slks-links.json").read_text(encoding="utf-8"))

    def fetch_sources(self):
        return {"register": fetch_register()}

    def read_csv(self, path):
        return {"register": {"url": EXPORT, "content": decode_csv(path.read_bytes()),
                             "retrieved_on": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).date().isoformat()}}

    def check_sources(self, snapshot):
        list(fm_rows(snapshot["register"]["content"]))

    def populate(self, db, snapshot):
        source = snapshot["register"]
        allocations = {(entry["licence"], entry["position"], entry["frequency_hz"],
                        name_key(entry["holder"]), name_key(entry["locality"])): entry
                       for entry in self.allocations}
        count = 0
        for number, row, licence, position, hz in fm_rows(source["content"]):
            locator = f"CSV row {number}, {row['KalCase']}"
            transmission_id = f"dk-{licence.lower()}-{position}-{hz}"
            # Each position is an unresolved programme identity until a source names the service.
            programme_id = f"{transmission_id}-programme"
            site_id = f"dk-{licence.lower()}-{position}-site"
            name = row["Navn"].strip()
            db.execute("INSERT INTO programmes (programme_id, country_code, name) VALUES (?, 'DK', ?)",
                       (programme_id, f"{name} ({row['KalCase']})"))
            add_source(db, "programme", programme_id, "name", name, source, f"{locator}, licence holder (Navn)")
            point = re.fullmatch(r"POINT\s*\(\s*([-\d.]+)\s+([-\d.]+)\s*\)", row["AntennaLocation"], re.I)
            longitude, latitude = map(float, point.groups()) if point else (None, None)
            height, elevation = (float(row[column].replace(",", ".")) if row[column] else None
                                 for column in ("Antennehojde", "Kote"))
            site_name = row["Adresse"].strip() or row["Bynavn"].strip() or row["KalCase"]
            db.execute("""
                INSERT OR IGNORE INTO transmitter_sites (site_id, name, locality, country_code, latitude_deg, longitude_deg, elevation_m)
                VALUES (?, ?, ?, 'DK', ?, ?, ?)
            """, (site_id, site_name, row["Bynavn"] or None, latitude, longitude, elevation))
            db.execute("""
                INSERT INTO fm_transmissions (transmission_id, programme_id, site_id, frequency_hz,
                                              erp_max_w, antenna_height_agl_m, status)
                VALUES (?, ?, ?, ?, ?, ?, 'licensed')
            """, (transmission_id, programme_id, site_id, hz, watts(row["Sendeeffekt"]), height))
            for kind, identifier, fields in (
                ("transmitter_site", site_id, {"name": "Adresse" if row["Adresse"].strip() else "Bynavn",
                                              "locality": "Bynavn", "latitude_deg": "AntennaLocation",
                                              "longitude_deg": "AntennaLocation", "elevation_m": "Kote"}),
                ("fm_transmission", transmission_id, {"frequency_hz": "SenderFreqStart",
                                                     "erp_max_w": "Sendeeffekt", "antenna_height_agl_m": "Antennehojde",
                                                     "status": "Tilladelsestype", "site_id": "KalCase", "programme_id": "Navn"}),
            ):
                for field, column in fields.items():
                    add_source(db, kind, identifier, field, row[column], source, f"{locator}, {column}")
            if entry := allocations.get(allocation_key(row, licence, position, hz)):
                range_id = f"{transmission_id}-pi-range"
                db.execute("INSERT INTO fm_pi_ranges VALUES (?, 'DK', ?, ?, ?)",
                           (range_id, entry["network"], entry["pattern"], programme_id))
                for evidence in entry["sources"]:
                    add_source(db, "fm_pi_range", range_id, evidence["field"], entry[evidence["field"]],
                               {"url": evidence["url"], "retrieved_on": entry["reviewed_on"]}, evidence["locator"])
            count += 1
        return count
