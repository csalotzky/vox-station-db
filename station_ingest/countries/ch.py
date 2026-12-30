"""Join BAKOM's Sunshine FM licence annex to its transmitter register."""

from base64 import b64decode
from contextlib import closing
import json
from math import dist
import re

from ..matching import import_streams
from ..normalization import frequency_hz, name_key
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources


SITE_LINE = re.compile(r"(.+) ([A-Z0-9]{4}) ([\d.]+) MHz \d{2}\.\d{2}\.\d{4}")
COORDINATES = re.compile(r"""(\d+)° (\d+)' (\d+)" E / (\d+)° (\d+)' (\d+)" N""")
POLARIZATION = {"Horizontal": "H", "Vertikal": "V"}


def parse_annex(source, programme):
    try:
        import pypdfium2 as pdfium
    except ModuleNotFoundError as error:
        raise ValueError("Install the PDF dependency with python -m pip install -r requirements-pdf.txt") from error
    if source.get("encoding") != "base64":
        raise ValueError("Expected a PDF snapshot for the Sunshine licence")
    try:
        with closing(pdfium.PdfDocument(b64decode(source["content"], validate=True))) as doc:
            pages = [page.get_textpage().get_text_range() for page in doc]
    except pdfium.PdfiumError as error:
        raise ValueError(f"Could not read the Sunshine licence: {error}") from error
    listings = [page for page in pages if "\nUKW-Sender" in page and "UKW-Notfallsender" in page]
    if len(listings) != 1:
        raise ValueError("Expected one regular transmitter list in the Sunshine licence")
    listed = [
        match.groups()
        for line in listings[0].partition("UKW-Sender")[2].partition("UKW-Notfallsender")[0].splitlines()
        if (match := SITE_LINE.fullmatch(line.strip()))
    ]
    if not listed:
        raise ValueError("No regular FM transmitters in the Sunshine licence")

    sheets = [(i, page) for i, page in enumerate(pages, 1) if "Datenblatt zur technischen Verbreitung" in page]
    rows = []
    for site, code, mhz in listed:
        # The regular data sheets precede the emergency and tunnel sheets.
        try:
            page_number, page = next((i, text) for i, text in sheets if re.search(
                rf"(?m)^Code des Sendestandortes {code}\s*$", text
            ))
        except StopIteration as error:
            raise ValueError(f"No BAKOM data sheet for {code}") from error

        def field(label, pattern):
            match = re.search(rf"(?m)^{re.escape(label)} ({pattern})[ \t\r]*$", page)
            if not match:
                raise ValueError(f"Missing {label} on Sunshine licence page {page_number}")
            return match[1]

        raw_mhz = field("Zugeteilte Frequenz", r"[\d.]+ MHz")
        if raw_mhz != f"{mhz} MHz" or field("Name des verbreiteten Programms", re.escape(programme)) != programme:
            raise ValueError(f"BAKOM data sheet does not match the licence index for {code}")
        position = field("Geographische Koordinaten", COORDINATES.pattern)
        lon_d, lon_m, lon_s, lat_d, lat_m, lat_s = map(int, COORDINATES.fullmatch(position).groups())
        grid = field("Geographische Koordinaten (Schweiz)", r"\d+ / \d+")
        rows.append({
            "site": site, "code": code, "page": page_number, "mhz": raw_mhz,
            "hz": frequency_hz(mhz), "position": position, "grid": tuple(map(int, grid.split(" / "))),
            "longitude": lon_d + lon_m / 60 + lon_s / 3600, "latitude": lat_d + lat_m / 60 + lat_s / 3600,
            "pi": field("RDS PI-Codes / - Regionalisierung", r"4[0-9A-F]{3} /"),
            "erp": field("Maximale äquivalente Strahlungsleistung (ERP)", r"[\d.]+ Watt"),
            "elevation": field("Standorthöhe über Meer", r"[\d.]+ m"),
            "height": field("Antennenhöhe über Boden", r"[\d.]+ m"),
            "polarization": field("Polarisation", r"Horizontal|Vertikal"),
        })
    return rows


def register_rows(snapshot, programme):
    annex = parse_annex(snapshot["licence"], programme)
    register = json.loads(snapshot["register"]["content"])
    matches = {}
    for feature in register["features"]:
        props = feature["properties"]
        if programme not in props["program"].split(","):
            continue
        columns = (props[key].split(",") for key in ("program", "service", "freqchan"))
        for name, service, frequency in zip(*columns, strict=True):
            if name == programme and service == "RADIO" and frequency.endswith(" MHz"):
                key = name_key(props["name"]), frequency_hz(frequency.removesuffix(" MHz"))
                if key in matches:
                    raise ValueError(f"Duplicate BAKOM register FM entry for {key}")
                matches[key] = (props, feature["geometry"]["coordinates"])
    result = []
    for row in annex:
        matched = matches.get((name_key(row["site"]), row["hz"]))
        if matched and dist(row["grid"], matched[1]) <= 100:
            result.append((row, matched[0]))
    if not result:
        raise ValueError("No regular Sunshine transmitters match the BAKOM register")
    return result


class SwitzerlandImporter:
    country_code = "CH"

    def __init__(self, root):
        self.config = json.loads((root / "sources/ch-bakom.json").read_text(encoding="utf-8"))
        self.source_urls = {"licence": self.config["licence_url"], "register": self.config["register_url"]}
        self.snapshot_path = root / ".cache/ch-bakom.json"
        self.output_path = root / ".cache/ch-bakom.sqlite"

    def check_sources(self, snapshot):
        register_rows(snapshot, self.config["programme"])

    def populate(self, db, snapshot):
        name, aliases = self.config["programme"], self.config["aliases"]
        rows = register_rows(snapshot, name)
        catalogue = snapshot["radio_browser"]
        stations = radio_catalogue(catalogue, self.country_code)
        programme_id = "ch-programme-sunshine-radio"
        ecc = self.config["ecc"]
        db.execute("INSERT INTO programmes (programme_id, name, country_code, aliases) VALUES (?, ?, 'CH', ?)",
                   (programme_id, name, json.dumps(aliases)))
        add_source(db, "programme", programme_id, "name", name, snapshot["licence"],
                   f"Technical sheet, page {rows[0][0]['page']}, programme")

        for row, registered in rows:
            licence = {**snapshot["licence"], "url": f"{snapshot['licence']['url']}#page={row['page']}"}
            page = f"Technical sheet, page {row['page']}, {row['code']}"
            site_id = f"ch-site-{row['code'].lower()}"
            transmission_id = f"ch-fm-{row['code'].lower()}-{row['hz']}"
            db.execute("""
                INSERT INTO transmitter_sites (site_id, name, country_code, latitude_deg, longitude_deg, elevation_m)
                VALUES (?, ?, 'CH', ?, ?, ?)
            """, (site_id, row["site"], row["latitude"], row["longitude"], float(row["elevation"].split()[0])))
            for field, raw, label in (
                ("name", row["site"], "site"), ("latitude_deg", row["position"], "geographical coordinates"),
                ("longitude_deg", row["position"], "geographical coordinates"),
                ("elevation_m", row["elevation"], "site elevation"),
            ):
                add_source(db, "transmitter_site", site_id, field, raw, licence, f"{page}, {label}")

            code = row["pi"].split()[0]
            ecc_value = int(ecc["value"], 16) if code.startswith(ecc["pi_prefix"]) else None
            db.execute("""
                INSERT INTO fm_transmissions (
                    transmission_id, programme_id, site_id, frequency_hz, pi, ecc, ecc_origin,
                    pi_verification, erp_max_w, polarization, antenna_height_agl_m, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'unverified', ?, ?, ?, 'active')
            """, (transmission_id, programme_id, site_id, row["hz"], int(code, 16), ecc_value,
                  "derived" if ecc_value is not None else None, float(row["erp"].split()[0]),
                  POLARIZATION[row["polarization"]], float(row["height"].split()[0])))
            for field, value, label in (
                ("frequency_hz", row["mhz"], "assigned frequency"), ("pi", row["pi"], "RDS PI"),
                ("programme_id", name, "programme"), ("site_id", row["site"], "site"),
                ("erp_max_w", row["erp"], "licensed maximum ERP"), ("polarization", row["polarization"], "polarization"),
                ("antenna_height_agl_m", row["height"], "antenna height"),
            ):
                add_source(db, "fm_transmission", transmission_id, field, value, licence, f"{page}, {label}")
            if ecc_value is not None:
                add_source(db, "fm_transmission", transmission_id, "ecc", ecc["value"],
                           ecc, ecc["locator"], "standard", "derived")
            add_source(db, "fm_transmission", transmission_id, "status", f"{name}, {row['mhz']}",
                       snapshot["register"], f"BAKOM feature {registered['id']}, {registered['name']}",
                       evidence_type="reported")
        programmes = {programme_id: {"name": name, "aliases": aliases}}
        import_streams(db, programmes, catalogue["url"], stations, [], national_ids=programmes)
        validate_fm_sources(db, self.country_code, len(rows), ("frequency_hz", "pi", "erp_max_w", "status"))
        return len(rows)
