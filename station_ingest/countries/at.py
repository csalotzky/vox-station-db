"""Import analogue FM assignments from RTR's MedienFrequenzbuch."""

from collections import defaultdict
from decimal import Decimal
import json
import re

from ..matching import import_streams
from ..normalization import frequency_hz, name_key
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources


FM_TYPE = "Analoger Hörfunk"


def register_rows(source):
    payload = json.loads(source["content"], parse_float=Decimal)
    if not isinstance(payload, dict) or payload.get("status") != 200:
        raise ValueError(f"RTR returned an unsuccessful response from {source['url']}")
    rows = payload.get("data")
    total = (payload.get("version") or {}).get("total_rows")
    if not isinstance(rows, list) or not rows or (total is not None and total != len(rows)):
        raise ValueError(f"Incomplete RTR register from {source['url']}")
    selected = [
        (index, row) for index, row in enumerate(rows)
        if row["programm_typ"] == FM_TYPE and Decimal("87.5") <= row["funkst_frequenz"] <= 108
    ]
    if not selected:
        raise ValueError(f"No analogue FM rows in {source['url']}")
    return selected


def coordinate(value, directions, maximum):
    match = re.fullmatch(r"(\d{1,3})([NSEW])(\d{2})\s+(\d{2})", value)
    if not match:
        raise ValueError(f"Invalid RTR coordinate: {value!r}")
    degrees, direction, minutes, seconds = match.groups()
    minutes, seconds = int(minutes), int(seconds)
    result = int(degrees) + minutes / 60 + seconds / 3600
    if direction not in directions or minutes >= 60 or seconds >= 60 or result > maximum:
        raise ValueError(f"Invalid RTR coordinate: {value!r}")
    return -result if direction in {"S", "W"} else result


def slug(value):
    return name_key(value).replace(" ", "-")


class AustriaImporter:
    country_code = "AT"

    def __init__(self, root):
        self.config = json.loads((root / "sources/at-rtr.json").read_text(encoding="utf-8"))
        self.source_urls = {"rtr": self.config["register_url"]}
        self.snapshot_path = root / ".cache/at-rtr.json"
        self.output_path = root / ".cache/at-rtr.sqlite"

    def check_sources(self, snapshot):
        register_rows(snapshot["rtr"])

    def populate(self, db, snapshot):
        source = snapshot["rtr"]
        rows = register_rows(source)
        catalogue = snapshot["radio_browser"]
        stations = radio_catalogue(catalogue, self.country_code)
        programmes = {}
        coverage = defaultdict(set)
        states = defaultdict(set)
        operators = defaultdict(set)
        for _, row in rows:
            name, operator = row["programm_liste"], row["veranstalter_name"]
            coverage[name, operator].add(row["gebiet_name"])
            states[name, operator].add(name_key(row["funkst_bundesland"]))
            operators[name].add(operator)
        sites = set()
        pi_patterns = set()
        for index, row in rows:
            locator = f"data[{index}], {row['funkst_name']}, {row['funkst_frequenz']} MHz"
            name, operator = row["programm_liste"], row["veranstalter_name"]
            programme_id = f"at-programme-{slug(name)}-{slug(operator)}"
            if programme_id not in programmes:
                areas = coverage[name, operator]
                region = min(areas) if len(areas) == 1 else None
                aliases = self.config["aliases"].get(name, [])
                programmes[programme_id] = {"name": name, "aliases": aliases}
                if len(operators[name]) > 1:
                    programmes[programme_id]["catalogue_states"] = states[name, operator]
                db.execute("""
                    INSERT INTO programmes (programme_id, name, country_code, region, aliases)
                    VALUES (?, ?, 'AT', ?, ?)
                """, (programme_id, name, region, json.dumps(aliases, ensure_ascii=False)))
                add_source(db, "programme", programme_id, "name", name, source, f"{locator}, programm_liste")
                if region:
                    add_source(db, "programme", programme_id, "region", region, source, f"{locator}, gebiet_name")

            site_name, locality = row["funkst_name"], row["funkst_standort"]
            north, east = row["funkst_nord"], row["funkst_ost"]
            site_key = " ".join((row["funkst_bundesland"], site_name, locality or "", north, east))
            site_id = f"at-site-{slug(site_key)}"
            if site_id not in sites:
                latitude, longitude = coordinate(north, "NS", 90), coordinate(east, "EW", 180)
                db.execute("""
                    INSERT INTO transmitter_sites (site_id, name, country_code, locality, latitude_deg, longitude_deg)
                    VALUES (?, ?, 'AT', ?, ?, ?)
                """, (site_id, site_name, locality, latitude, longitude))
                for field, column in (
                    ("name", "funkst_name"), ("locality", "funkst_standort"),
                    ("latitude_deg", "funkst_nord"), ("longitude_deg", "funkst_ost"),
                ):
                    if row[column]:
                        add_source(db, "transmitter_site", site_id, field, row[column], source, f"{locator}, {column}")
                sites.add(site_id)

            hz = frequency_hz(str(row["funkst_frequenz"]))
            transmission_id = f"{site_id}-{hz}"
            raw_pi = row["funkst_rds"]
            pi_text = (raw_pi or "").strip().upper()
            pi = int(pi_text, 16) if re.fullmatch(r"[0-9A-F]{4}", pi_text) and pi_text != "0000" else None
            ecc = self.config["ecc"]
            ecc_value = int(ecc["value"], 16) if pi is not None and pi_text.startswith(ecc["pi_prefix"]) else None
            erp_watts = float(row["funkst_leistung_kw"] * 1000)
            db.execute("""
                INSERT INTO fm_transmissions (
                    transmission_id, programme_id, site_id, frequency_hz, pi, ecc,
                    ecc_origin, pi_verification, erp_max_w, polarization, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
            """, (transmission_id, programme_id, site_id, hz, pi, ecc_value,
                  "derived" if ecc_value is not None else None, "verified" if pi is not None else None,
                  erp_watts, row["funkst_polarisation"]))
            published = (
                ("frequency_hz", f"{row['funkst_frequenz']} MHz", "funkst_frequenz"),
                ("erp_max_w", f"{row['funkst_leistung_kw']} kW", "funkst_leistung_kw"),
                ("polarization", row["funkst_polarisation"], "funkst_polarisation"),
                ("programme_id", name, "programm_liste"),
                ("site_id", site_name, "funkst_name"),
                ("status", "Listed in the RTR frequency register", "programm_typ"),
                ("pi", raw_pi, "funkst_rds"),
            )
            for field, value, column in published:
                add_source(db, "fm_transmission", transmission_id, field, value, source, f"{locator}, {column}")
            if ecc_value is not None:
                add_source(db, "fm_transmission", transmission_id, "ecc", ecc["value"],
                           ecc, ecc["locator"], "standard", "derived")
            elif pi is None and raw_pi and (programme_id, raw_pi) not in pi_patterns:
                range_id = f"{programme_id}-pi-{slug(raw_pi)}"
                db.execute("""
                    INSERT INTO fm_pi_ranges (range_id, country_code, network_name, pi_pattern, programme_id)
                    VALUES (?, 'AT', ?, ?, ?)
                """, (range_id, name, raw_pi, programme_id))
                add_source(db, "fm_pi_range", range_id, "pi_pattern", raw_pi, source, f"{locator}, funkst_rds")
                pi_patterns.add((programme_id, raw_pi))

        import_streams(db, programmes, catalogue["url"], stations, [])
        validate_fm_sources(db, self.country_code, len(rows),
                            ("frequency_hz", "erp_max_w", "pi", "polarization", "programme_id", "site_id"))
        return len(rows)
