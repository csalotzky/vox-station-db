"""Import the Czech regulator's licensed FM transmitters."""

import csv
from io import StringIO
import json
import re

from ..dab_register import populate_sid_register
from ..matching import import_streams
from ..normalization import frequency_hz, name_key
from ..pdf_tables import read_pages
from ..radio_browser import radio_catalogue
from ..snapshots import download
from ..storage import add_source, validate_fm_sources


DAB_URL = "https://ctu.gov.cz/sites/default/files/obsah/identifikatory_dab_08_06_2026.pdf"


def dab_rows(source):
    records = [(match[1].upper(), match[2].strip(), source, f"PDF page {page}, {match[1]}")
               for page, text in enumerate(read_pages(source), 1)
               for line in text.splitlines()
               if (match := re.fullmatch(r"([0-9A-F]{4})\s+(.+)", line.strip(), re.I))]
    if not records:
        raise ValueError("No audio service identifiers in the ČTÚ PDF")
    return records


REGISTRY_FIELDS = {
    "ANT_ID", "Vysílač", "Program", "Typ", "Kmitočet MHz", "PI KÓD RDS", "Polarizace",
    "ERP W", "Zeměpisná délka", "Zeměpisná šířka", "Výška nad mořem",
}


def register_rows(source):
    reader = csv.DictReader(StringIO(source["content"], newline=""))
    reader.fieldnames = [" ".join(field.split()) for field in (reader.fieldnames or [])]
    missing = REGISTRY_FIELDS.difference(reader.fieldnames)
    if missing:
        raise ValueError(f"Missing ČTÚ CSV columns: {', '.join(sorted(missing))}")
    rows = []
    for row in reader:
        if None in row or any(row[field] is None for field in REGISTRY_FIELDS):
            raise ValueError(f"Incomplete ČTÚ CSV record at line {reader.line_num}")
        if row["Typ"] == "FM Final Lic":
            rows.append((reader.line_num, row))
    if not rows:
        raise ValueError(f"No FM licences in {source['url']}")
    return rows


def pi_codes(raw):
    if not raw.strip():
        return (None,)
    codes = tuple(dict.fromkeys(part.strip().upper() for part in raw.split("/")))
    if any(not re.fullmatch(r"[0-9A-F]{4}", code) or code == "0000" for code in codes):
        return (None,)
    return codes


def number(raw):
    return float(raw.replace(",", ".")) if raw else None


def slug(value):
    return name_key(value).replace(" ", "-")


class CzechiaImporter:
    country_code = "CZ"

    def __init__(self, root):
        self.config = json.loads((root / "sources/cz-ctu.json").read_text(encoding="utf-8"))
        self.source_urls = {"ctu": self.config["register_url"]}
        self.snapshot_path = root / ".cache/cz-ctu.json"
        self.output_path = root / ".cache/cz-ctu.sqlite"

    def fetch_sources(self):
        return {"ctu": download(self.source_urls["ctu"]), "ctu_dab": download(DAB_URL)}

    def check_sources(self, snapshot):
        register_rows(snapshot["ctu"])
        if "ctu_dab" in snapshot:
            dab_rows(snapshot["ctu_dab"])

    def populate(self, db, snapshot):
        source = snapshot["ctu"]
        rows = register_rows(source)
        catalogue = snapshot["radio_browser"]
        stations = radio_catalogue(catalogue, self.country_code)
        aliases_by_name = {name_key(name): aliases for name, aliases in self.config["aliases"].items()}
        programmes = {}
        sites = set()
        count = 0
        ecc = self.config["ecc"]

        for line, row in rows:
            antenna, name, site_name = row["ANT_ID"], row["Program"].strip(), row["Vysílač"].strip()
            if not (antenna.isdecimal() and name and site_name):
                raise ValueError(f"Incomplete licence identity at ČTÚ CSV line {line}")
            locator = f"CSV line {line}, ANT_ID {antenna}"
            programme_id = f"cz-programme-{slug(name)}"
            if programme_id not in programmes:
                aliases = aliases_by_name.get(name_key(name), [])
                programmes[programme_id] = {"name": name, "aliases": aliases}
                db.execute("""
                    INSERT INTO programmes (programme_id, name, country_code, aliases)
                    VALUES (?, ?, 'CZ', ?)
                """, (programme_id, name, json.dumps(aliases, ensure_ascii=False)))
                add_source(db, "programme", programme_id, "name", row["Program"], source, f"{locator}, Program")

            site_fields = (
                ("name", "Vysílač"), ("latitude_deg", "Zeměpisná šířka"),
                ("longitude_deg", "Zeměpisná délka"), ("elevation_m", "Výška nad mořem"),
            )
            site_id = "cz-site-" + slug(" ".join(row[column] for _, column in site_fields))
            if site_id not in sites:
                latitude, longitude = number(row["Zeměpisná šířka"]), number(row["Zeměpisná délka"])
                if (latitude is None) != (longitude is None) or (
                    latitude is not None and not (-90 <= latitude <= 90 and -180 <= longitude <= 180)
                ):
                    raise ValueError(f"Invalid coordinates at {locator}")
                db.execute("""
                    INSERT INTO transmitter_sites (site_id, name, country_code, latitude_deg, longitude_deg, elevation_m)
                    VALUES (?, ?, 'CZ', ?, ?, ?)
                """, (site_id, site_name, latitude, longitude, number(row["Výška nad mořem"])))
                for field, column in site_fields:
                    if row[column]:
                        add_source(db, "transmitter_site", site_id, field, row[column], source, f"{locator}, {column}")
                sites.add(site_id)

            hz = frequency_hz(row["Kmitočet MHz"])
            raw_pi = row["PI KÓD RDS"]
            published = (
                ("frequency_hz", f"{row['Kmitočet MHz']} MHz", "Kmitočet MHz"),
                ("erp_w", f"{row['ERP W']} W" if row["ERP W"] else None, "ERP W"),
                ("polarization", row["Polarizace"] or None, "Polarizace"),
                ("programme_id", row["Program"], "Program"),
                ("site_id", row["Vysílač"], "Vysílač"),
                ("status", row["Typ"], "Typ"),
                ("pi", raw_pi or None, "PI KÓD RDS"),
            )
            for code in pi_codes(raw_pi):
                transmission_id = f"cz-fm-{antenna}-{code.lower()}" if code else f"cz-fm-{antenna}"
                pi = int(code, 16) if code else None
                ecc_value = int(ecc["value"], 16) if code and code.startswith(ecc["pi_prefix"]) else None
                db.execute("""
                    INSERT INTO fm_transmissions (
                        transmission_id, programme_id, site_id, frequency_hz, pi, ecc,
                        ecc_origin, pi_role, pi_verification, erp_w, polarization, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
                """, (transmission_id, programme_id, site_id, hz, pi, ecc_value,
                      "derived" if ecc_value is not None else None, "unknown" if code else None,
                      "verified" if code else None, number(row["ERP W"]), row["Polarizace"] or None))
                for field, value, column in published:
                    add_source(db, "fm_transmission", transmission_id, field, value, source, f"{locator}, {column}")
                if ecc_value is not None:
                    add_source(db, "fm_transmission", transmission_id, "ecc", ecc["value"],
                               ecc, ecc["locator"], "standard", "derived")
                count += 1

        if "ctu_dab" in snapshot:
            populate_sid_register(db, "CZ", programmes, dab_rows(snapshot["ctu_dab"]), ecc)
        import_streams(db, programmes, catalogue["url"], stations, [], shared_pi=self.config.get("shared_pi"))
        validate_fm_sources(db, self.country_code, count,
                            ("frequency_hz", "erp_w", "pi", "polarization", "programme_id", "site_id"))
        return count
