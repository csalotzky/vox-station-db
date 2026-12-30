"""Import RTÉ Band II transmitters from ComReg's technical parameters workbook."""

from base64 import b64decode
from decimal import Decimal
from io import BytesIO
import json
import re
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from ..matching import import_streams
from ..normalization import frequency_hz, name_key
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources


NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
SHEET = "Broadcast Technical Parameters"
COLUMNS = {
    "site": "Station Name",
    "network": "Network Type",
    "programme": "Service Name",
    "frequency": "Freq. (MHz)",
    "longitude_deg": "X_Long",
    "latitude_deg": "Y_Lat",
    "elevation_m": "St. Ht.(m)",
    "antenna_height_agl_m": "Ant. Ht.(m)",
    "polarization": "Pol.",
    "erp_w": "E.R.P. (Watts)",
    "pi": "RDS Hex:Title",
}


def register_rows(source):
    if source.get("encoding") != "base64":
        raise ValueError("Expected a binary ComReg workbook snapshot")
    try:
        with ZipFile(BytesIO(b64decode(source["content"], validate=True))) as workbook:
            sheets = ElementTree.fromstring(workbook.read("xl/workbook.xml"))
            if [sheet.get("name") for sheet in sheets.findall(".//s:sheet", NS)] != [SHEET]:
                raise ValueError(f"Expected the ComReg worksheet {SHEET}")
            shared = []
            if "xl/sharedStrings.xml" in workbook.namelist():
                strings = ElementTree.fromstring(workbook.read("xl/sharedStrings.xml"))
                shared = ["".join(node.text or "" for node in item.findall(".//s:t", NS)) for item in strings]
            grid = ElementTree.fromstring(workbook.read("xl/worksheets/sheet1.xml"))
        raw_rows = []
        for row in grid.findall("s:sheetData/s:row", NS):
            cells = {}
            for cell in row.findall("s:c", NS):
                column = cell.attrib["r"].rstrip("0123456789")
                value = cell.findtext("s:v", default="", namespaces=NS)
                if cell.get("t") == "s":
                    value = shared[int(value)]
                elif cell.get("t") == "inlineStr":
                    value = "".join(node.text or "" for node in cell.findall("s:is//s:t", NS))
                cells[column] = value.strip()
            raw_rows.append((row.attrib["r"], cells))
    except (BadZipFile, ElementTree.ParseError, IndexError, KeyError) as error:
        raise ValueError(f"Invalid ComReg workbook at {source['url']}") from error

    if not raw_rows:
        raise ValueError("Empty ComReg worksheet")
    header = raw_rows[0][1]
    columns = {}
    for field, label in COLUMNS.items():
        found = [column for column, text in header.items() if text == label]
        if len(found) != 1:
            raise ValueError(f"Expected one ComReg column for {label}")
        columns[field] = found[0]
    result = []
    for number, cells in raw_rows[1:]:
        row = {field: cells.get(column, "") for field, column in columns.items()}
        if row["network"] != "RTÉ Band II":
            continue
        if not row["site"] or not row["programme"] or not re.fullmatch(r"[0-9A-Fa-f]{4}", row["pi"]) or row["pi"] == "0000":
            raise ValueError(f"Incomplete ComReg FM entry in worksheet row {number}")
        result.append((number, row))
    if not result:
        raise ValueError("No RTÉ Band II rows in the ComReg worksheet")
    return result


def slug(value):
    return name_key(value).replace(" ", "-")


class IrelandImporter:
    country_code = "IE"

    def __init__(self, root):
        self.config = json.loads((root / "sources/ie-comreg.json").read_text(encoding="utf-8"))
        self.source_urls = {"comreg": self.config["register_url"]}
        self.snapshot_path = root / ".cache/ie-comreg.json"
        self.output_path = root / ".cache/ie-comreg.sqlite"

    def check_sources(self, snapshot):
        register_rows(snapshot["comreg"])

    def populate(self, db, snapshot):
        source = snapshot["comreg"]
        rows = register_rows(source)
        catalogue = snapshot["radio_browser"]
        stations = radio_catalogue(catalogue, self.country_code)
        programmes = {}
        ecc = self.config["ecc"]

        for number, row in rows:
            name, site = row["programme"], row["site"]
            locator = f"{SHEET}, row {number}"
            programme_id = f"ie-programme-{slug(name)}"
            hz = frequency_hz(row["frequency"])
            site_id = f"ie-site-{slug(site)}-{hz}"
            transmission_id = f"ie-fm-{slug(site)}-{hz}"
            if programme_id not in programmes:
                aliases = self.config["aliases"].get(name, [])
                programmes[programme_id] = {"name": name, "aliases": aliases}
                db.execute("""
                    INSERT INTO programmes (programme_id, name, country_code, aliases)
                    VALUES (?, ?, 'IE', ?)
                """, (programme_id, name, json.dumps(aliases, ensure_ascii=False)))
                add_source(db, "programme", programme_id, "name", name, source, f"{locator}, Service Name")

            # ComReg publishes coordinates and site height per licensed frequency.
            site_fields = ("latitude_deg", "longitude_deg", "elevation_m")
            db.execute("""
                INSERT INTO transmitter_sites (site_id, name, country_code, latitude_deg, longitude_deg, elevation_m)
                VALUES (?, ?, 'IE', ?, ?, ?)
            """, (site_id, site, *(float(Decimal(row[field])) for field in site_fields)))
            add_source(db, "transmitter_site", site_id, "name", site, source, f"{locator}, Station Name")
            for field in site_fields:
                add_source(db, "transmitter_site", site_id, field, row[field], source, f"{locator}, {COLUMNS[field]}")

            ecc_value = int(ecc["value"], 16) if row["pi"].startswith(ecc["pi_prefix"]) else None
            db.execute("""
                INSERT INTO fm_transmissions (
                    transmission_id, programme_id, site_id, frequency_hz, pi, ecc, ecc_origin,
                    pi_verification, erp_w, polarization, antenna_height_agl_m, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'verified', ?, ?, ?, 'active')
            """, (transmission_id, programme_id, site_id, hz, int(row["pi"], 16), ecc_value,
                  "derived" if ecc_value is not None else None, float(Decimal(row["erp_w"])),
                  row["polarization"], float(Decimal(row["antenna_height_agl_m"]))))
            fields = (
                ("frequency_hz", f"{row['frequency']} MHz", "frequency"),
                ("programme_id", name, "programme"),
                ("site_id", site, "site"),
                ("status", row["network"], "network"),
                ("pi", row["pi"], "pi"),
                ("erp_w", f"{row['erp_w']} W", "erp_w"),
                ("polarization", row["polarization"], "polarization"),
                ("antenna_height_agl_m", f"{row['antenna_height_agl_m']} m", "antenna_height_agl_m"),
            )
            for field, value, column in fields:
                add_source(db, "fm_transmission", transmission_id, field, value, source, f"{locator}, {COLUMNS[column]}")
            if ecc_value is not None:
                add_source(db, "fm_transmission", transmission_id, "ecc", ecc["value"],
                           ecc, ecc["locator"], "standard", "derived")

        import_streams(db, programmes, catalogue["url"], stations, [], national_ids=programmes)
        validate_fm_sources(db, self.country_code, len(rows), tuple(field for field, _, _ in fields))
        return len(rows)
