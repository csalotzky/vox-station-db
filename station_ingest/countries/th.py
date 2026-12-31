"""Import the Thai NBTC FM frequency plan and independently sourced programme identities."""

import csv
from datetime import date
from decimal import Decimal
from io import StringIO
import json
import re

from ..matching import import_streams, station_frequencies
from ..normalization import frequency_hz, name_key
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources


PLAN_URL = "https://image.makewebeasy.net/makeweb/0/nhdwvndC0/Document/%E0%B9%80%E0%B8%A3%E0%B8%B7%E0%B9%88%E0%B8%AD%E0%B8%87_%E0%B9%81%E0%B8%9C%E0%B8%99%E0%B8%84%E0%B8%A7%E0%B8%B2%E0%B8%A1%E0%B8%96%E0%B8%B5%E0%B9%88%E0%B8%A7%E0%B8%B4%E0%B8%97%E0%B8%A2%E0%B8%B8%E0%B8%81%E0%B8%B4%E0%B8%88%E0%B8%81%E0%B8%B2%E0%B8%A3%E0%B8%81%E0%B8%A3%E0%B8%B0%E0%B8%88%E0%B8%B2%E0%B8%A2%E0%B9%80%E0%B8%AA%E0%B8%B5%E0%B8%A2%E0%B8%87%E0%B8%A3%E0%B8%B0%E0%B8%9A%E0%B8%9A%E0%B9%80%E0%B8%AD%E0%B8%9F%E0%B9%80%E0%B8%AD%E0%B9%87%E0%B8%A1.pdf"
ECC_URL = "https://standards.theiteh.com/catalog/standards/iec/a9170081-7d7e-4d69-b316-231429d024c0/iec-62106-4-2018"


class ThailandImporter:
    country_code = "TH"

    def __init__(self, root):
        self.plan = root / "sources/th-nbtc-fm.csv"
        self.programmes = json.loads((root / "sources/th-nbtc-programmes.json").read_text(encoding="utf-8"))
        self.source_urls = {"nbtc": PLAN_URL}
        self.snapshot_path = root / ".cache/th-nbtc.json"
        self.output_path = root / ".cache/th-nbtc.sqlite"

    def fetch_sources(self):
        return {"nbtc": {"url": PLAN_URL, "retrieved_on": date.today().isoformat(),
                         "content": self.plan.read_text(encoding="utf-8")}}

    def check_sources(self, snapshot):
        rows = list(csv.DictReader(StringIO(snapshot["nbtc"]["content"])))
        if len(rows) != 313 or len({row.get("callsign") for row in rows}) != 313 or any(
            not re.fullmatch(r"0010[01]{12}", row.get("pi_bits", "")) for row in rows
        ):
            raise ValueError("Invalid NBTC 2021 frequency-plan table")
        return rows

    def populate(self, db, snapshot):
        source = snapshot["nbtc"]
        rows = self.check_sources(snapshot)
        programmes = {}
        assignments = {}
        for row in rows:
            key = f"th-{row['callsign'].lower()}"
            pi = int(row["pi_bits"], 2)
            hz = frequency_hz(row["frequency_mhz"])
            if hz is None:
                raise ValueError(f"Invalid FM frequency for {row['callsign']}")
            region = row["station"].rpartition("-")[0].strip()
            identity = self.programmes.get(f"{pi:04X}")
            name = identity["name"] if identity else row["station"]
            locator = f"Table 5, PDF page {row['page']}, row {row['row']}, {row['callsign']}"
            page = {**source, "url": f"{source['url']}#page={row['page']}"}
            db.execute("INSERT INTO programmes (programme_id,name,country_code,region,aliases) VALUES (?,?,'TH',?,?)",
                       (key, name, region, json.dumps([row["callsign"]])))
            db.execute("""INSERT INTO transmitter_sites (site_id,name,locality,country_code,latitude_deg,longitude_deg)
                          VALUES (?,?,?,'TH',?,?)""",
                       (key, row["station"], region, float(row["latitude"]), float(row["longitude"])))
            db.execute("""INSERT INTO fm_transmissions (
                          transmission_id,programme_id,site_id,frequency_hz,pi,ecc,ecc_origin,pi_role,
                          pi_verification,erp_max_w,antenna_height_agl_m,status)
                          VALUES (?,?,?,?,?,243,'derived','unknown','verified',?,?,'unknown')""",
                       (key, key, key, hz, pi, float(Decimal(row["max_erp_kw"]) * 1000), float(row["height_m"])))
            add_source(db, "programme", key, "name", row["station"], page, locator)
            add_source(db, "programme", key, "aliases", row["callsign"], page, locator)
            for column, field in (("station", "name"), ("latitude", "latitude_deg"), ("longitude", "longitude_deg")):
                add_source(db, "transmitter_site", key, field, row[column], page, locator)
            for column, field in (("frequency_mhz", "frequency_hz"), ("pi_bits", "pi"),
                                  ("max_erp_kw", "erp_max_w"), ("height_m", "antenna_height_agl_m")):
                add_source(db, "fm_transmission", key, field, row[column], page, locator)
            add_source(db, "fm_transmission", key, "ecc", "F3", {**source, "url": ECC_URL},
                       "IEC 62106-4 Table 3, Thailand", "standard", "derived")
            if identity:
                add_source(db, "programme", key, "name", name, {**source, "url": identity["source_url"]},
                           f"{region}, {row['frequency_mhz']} MHz", identity.get("source_type", "broadcaster"), "reported")
                assignments[key] = (hz, identity)
                programmes[key] = {"name": name, "aliases": identity["catalogue_names"]}

        def candidates(key, programme, stations):
            hz, identity = assignments[key]
            aliases = {name_key(label) for label in identity["catalogue_names"]}
            result = {}
            for station in stations:
                stated_frequencies = station_frequencies(station)
                if name_key(station["name"]) in aliases and (not stated_frequencies or hz in stated_frequencies):
                    result[station["stationuuid"]] = (station, "Published programme identity and FM assignment", None)
            return result

        catalogue = snapshot["radio_browser"]
        import_streams(db, programmes, catalogue["url"], radio_catalogue(catalogue, "TH"), [],
                       country_candidates=candidates)
        validate_fm_sources(db, "TH", len(rows), ("frequency_hz", "pi", "ecc"))
        return len(rows)
