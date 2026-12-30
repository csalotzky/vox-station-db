"""Import assigned FM services from the Lithuanian RRT register."""

from decimal import Decimal
import json
import re

from ..html_tables import TableReader
from ..matching import import_streams
from ..normalization import frequency_hz, name_key
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources


COLUMNS = {
    "mhz": "Radijo dažnis, MHz",
    "site": "Vietovė",
    "operator": "Ryšių reguliavimo tarnybos paskirtojo radijo dažnio naudotojas",
    "programme": "Radijo programos pavadinimas pagal Lietuvos radijo ir televizijos komisijos transliavimo licenciją",
    "pi": "RDS PI kodas",
    "erp": "Efektinė spinduliuotės galia (e. r. p.) didžiausios spinduliuotės kryptimi, dBW",
    "polarization": "Poliarizacija",
    "height": "Antenos centro aukštis virš žemės, m",
}
POLARIZATION = {"Vertikali": "V", "Horizontali": "H", "Mišri": "M"}


def register_rows(source):
    reader = TableReader()
    reader.feed(source["content"])
    fm_tables = [rows for _, rows in reader.tables if rows and COLUMNS["pi"] in rows[0]]
    if len(fm_tables) != 1:
        raise ValueError(f"Expected one RRT frequency table, found {len(fm_tables)}")
    header, *data = fm_tables[0]
    indexes = {}
    for field, column in COLUMNS.items():
        found = [i for i, label in enumerate(header) if label.startswith(column)]
        if len(found) != 1:
            raise ValueError(f"Expected one RRT column for {column}")
        indexes[field] = found[0]
    rows = []
    for index, cells in enumerate(data, 1):
        if len(cells) != len(header):
            raise ValueError(f"Incomplete RRT data row {index}")
        row = {field: cells[i] for field, i in indexes.items()}
        mhz = Decimal(row["mhz"].replace(",", "."))
        if Decimal("87.5") <= mhz <= 108 and row["operator"] and row["programme"]:
            rows.append((index, row))
    if not rows:
        raise ValueError(f"No assigned FM rows in {source['url']}")
    return rows


def erp_watts(value):
    number = value.replace(",", ".")
    return 10 ** (float(number) / 10) if re.fullmatch(r"[+-]?\d+(?:\.\d+)?", number) else None


def slug(value):
    return name_key(value).replace(" ", "-")


class LithuaniaImporter:
    country_code = "LT"

    def __init__(self, root):
        self.config = json.loads((root / "sources/lt-rrt.json").read_text(encoding="utf-8"))
        self.source_urls = {"rrt": self.config["register_url"]}
        self.snapshot_path = root / ".cache/lt-rrt.json"
        self.output_path = root / ".cache/lt-rrt.sqlite"

    def check_sources(self, snapshot):
        register_rows(snapshot["rrt"])

    def populate(self, db, snapshot):
        source = snapshot["rrt"]
        rows = register_rows(source)
        catalogue = snapshot["radio_browser"]
        stations = radio_catalogue(catalogue, self.country_code)
        aliases_by_name = {name_key(name): aliases for name, aliases in self.config["aliases"].items()}
        programmes = {}
        ecc = self.config["ecc"]

        for index, row in rows:
            name, locality = row["programme"], row["site"]
            if not locality:
                raise ValueError(f"Missing locality in RRT data row {index}")
            locator = f"RRT FM data row {index}, {locality}, {row['mhz']} MHz"
            programme_id = f"lt-programme-{slug(name)}"
            if programme_id not in programmes:
                aliases = aliases_by_name.get(name_key(name), [])
                programmes[programme_id] = {"name": name, "aliases": aliases}
                db.execute("""
                    INSERT INTO programmes (programme_id, name, country_code, aliases)
                    VALUES (?, ?, 'LT', ?)
                """, (programme_id, name, json.dumps(aliases, ensure_ascii=False)))
                add_source(db, "programme", programme_id, "name", name, source, f"{locator}, programme")

            hz = frequency_hz(row["mhz"])
            site_id = f"lt-site-{slug(locality)}-{hz}"
            db.execute("""
                INSERT INTO transmitter_sites (site_id, name, locality, country_code)
                VALUES (?, ?, ?, 'LT')
            """, (site_id, locality, locality))
            for field in ("name", "locality"):
                add_source(db, "transmitter_site", site_id, field, locality, source, f"{locator}, Vietovė")
            code = row["pi"].upper()
            pi = int(code, 16) if re.fullmatch(r"[0-9A-F]{4}", code) and code != "0000" else None
            ecc_value = int(ecc["value"], 16) if pi is not None and code.startswith(ecc["pi_prefix"]) else None
            transmission_id = f"lt-fm-{slug(locality)}-{hz}"
            height = float(row["height"].replace(",", ".")) if re.fullmatch(r"\d+(?:,\d+)?", row["height"]) else None
            db.execute("""
                INSERT INTO fm_transmissions (
                    transmission_id, programme_id, site_id, frequency_hz, pi, ecc,
                    ecc_origin, pi_verification, erp_w, polarization, antenna_height_agl_m, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
            """, (transmission_id, programme_id, site_id, hz, pi, ecc_value,
                  "derived" if ecc_value is not None else None, "verified" if pi is not None else None,
                  erp_watts(row["erp"]), POLARIZATION.get(row["polarization"]), height))
            fields = (
                ("frequency_hz", f"{row['mhz']} MHz", "Radijo dažnis"),
                ("programme_id", name, "programme"),
                ("site_id", locality, "Vietovė"),
                ("status", row["operator"], "assigned frequency user"),
                ("pi", row["pi"] or None, "RDS PI kodas"),
                ("erp_w", f"{row['erp']} dBW" if row["erp"] else None, "e. r. p."),
                ("polarization", row["polarization"] or None, "Poliarizacija"),
                ("antenna_height_agl_m", f"{row['height']} m" if row["height"] else None, "antenna height"),
            )
            for field, value, column in fields:
                add_source(db, "fm_transmission", transmission_id, field, value, source, f"{locator}, {column}")
            if ecc_value is not None:
                add_source(db, "fm_transmission", transmission_id, "ecc", ecc["value"],
                           ecc, ecc["locator"], "standard", "derived")

        # RRT lists Kelyje as one programme. Avoid attaching a catalogue entry
        # with a city qualifier to all transmitters that carry this name.
        import_streams(db, programmes, catalogue["url"], stations, [], national_ids={"lt-programme-kelyje"})
        validate_fm_sources(db, self.country_code, len(rows),
                            ("frequency_hz", "erp_w", "pi", "polarization", "programme_id", "site_id"))
        return len(rows)
