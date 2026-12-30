"""Import the Yle services documented in Digita's FM PI and PS table."""

from collections import Counter
from datetime import date
import json
import re

from ..matching import import_streams
from ..normalization import frequency_hz, name_key
from ..pdf_tables import read_grid
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources
from ..wikipedia.combine import WikipediaFill


HEADER = [
    "ASEMA", "MHz", "MHz", "MHz", "Alueradiot", "RDS-tunnus PS", "RDS REG PI",
    "MHz", "MHz", "Alueradiot", "RDS-tunnus PS", "RDS REG PI", "MHz", "MHz",
]
NETWORKS = {1: "I", 2: "II", 3: "III", 7: "IV", 8: "V", 12: "VI", 13: "Yle Mondo"}


def register_rows(source):
    grid, text = read_grid(source, expected_columns=len(HEADER))
    if len(grid) < 5 or grid[3] != HEADER or grid[1][0] != "RDS-tunnus PS" or grid[2][0] != "RDS PI koodi":
        raise ValueError("Digita PDF table headings have changed")
    dated = re.search(r"Tilanne\s+(\d{1,2})\.(\d{1,2})\.(\d{4})", text)
    if not dated:
        raise ValueError("Digita PDF table date is missing")
    day, month, year = map(int, dated.groups())
    edition = date(year, month, day).isoformat()
    network_names, network_ps, network_pi = grid[:3]
    stations = grid[4:]
    station_counts = Counter(row[0] for row in stations)
    if "" in station_counts:
        raise ValueError("Digita PDF contains a station row without a name")
    result = []
    for row_number, row in enumerate(stations, 1):
        site = row[0]
        if not any(row[column] for column in NETWORKS):
            raise ValueError(f"Digita PDF row {row_number} has no frequency")
        for column, network in NETWORKS.items():
            if not row[column]:
                continue
            regional = column in (3, 8)
            if regional:
                name, ps, code = row[column + 1:column + 4]
            else:
                name = network_names[column].removeprefix(network + " ").strip()
                ps, code = network_ps[column], network_pi[column]
            if not name or not ps or not re.fullmatch(r"6[0-9A-F]{3}", code):
                raise ValueError(f"Incomplete Digita entry for {site}, network {network}")
            result.append({
                "site": site,
                "site_key": site if station_counts[site] == 1 else f"{site} {next(row[i] for i in NETWORKS if row[i])}",
                "row": row_number,
                "network": network,
                "frequency": row[column],
                "hz": frequency_hz(row[column]),
                "name": name,
                "ps": ps,
                "pi": code,
                "regional": regional,
                "network_pi": network_pi[column],
            })
    return edition, result


def slug(value):
    return name_key(value).replace(" ", "-")


class FinlandImporter:
    country_code = "FI"

    def __init__(self, root):
        self.config = json.loads((root / "sources/fi-digita.json").read_text(encoding="utf-8"))
        self.official_urls = {"digita": self.config["register_url"]}
        self.fill = WikipediaFill(root, self.country_code)
        self.source_urls = {**self.official_urls, **self.fill.source_urls}
        self.snapshot_path = root / ".cache/fi-digita.json"
        self.output_path = root / ".cache/fi-digita.sqlite"

    def fetch_sources(self):
        return self.fill.fetch_sources(self.official_urls)

    def check_sources(self, snapshot):
        register_rows(snapshot["digita"])
        self.fill.check_sources(snapshot)

    def populate(self, db, snapshot):
        source = snapshot["digita"]
        edition, rows = register_rows(source)
        catalogue = snapshot["radio_browser"]
        stations = radio_catalogue(catalogue, self.country_code)
        programmes = {}
        sites = set()
        ecc = self.config["ecc"]

        for row in rows:
            name, site, network = row["name"], row["site"], row["network"]
            locator = f"{edition}, page 1, station row {row['row']}, {site}, network {network}"
            network_header = f"{edition}, page 1, network {network} header"
            rds_locator = locator if row["regional"] else network_header
            programme_id = f"fi-programme-{slug(name)}"
            site_id = f"fi-site-{slug(row['site_key'])}"
            if programme_id not in programmes:
                aliases = self.config["aliases"].get(name, [])
                programmes[programme_id] = {"name": name, "aliases": aliases}
                db.execute("""
                    INSERT INTO programmes (programme_id, name, country_code, aliases)
                    VALUES (?, ?, 'FI', ?)
                """, (programme_id, name, json.dumps(aliases, ensure_ascii=False)))
                add_source(db, "programme", programme_id, "name", name,
                           source, rds_locator, "network_operator")
            if site_id not in sites:
                db.execute("INSERT INTO transmitter_sites (site_id, name, country_code) VALUES (?, ?, 'FI')",
                           (site_id, site))
                add_source(db, "transmitter_site", site_id, "name", site, source, locator, "network_operator")
                sites.add(site_id)

            transmission_id = f"{site_id}-{row['hz']}"
            ecc_value = int(ecc["value"], 16) if row["pi"].upper().startswith(ecc["pi_prefix"]) else None
            db.execute("""
                INSERT INTO fm_transmissions (
                    transmission_id, programme_id, site_id, frequency_hz, pi, ecc,
                    ecc_origin, pi_verification, rds_ps, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'verified', ?, 'active')
            """, (transmission_id, programme_id, site_id, row["hz"], int(row["pi"], 16),
                  ecc_value, "derived" if ecc_value is not None else None, row["ps"]))
            for field, value, field_locator in (
                ("frequency_hz", f"{row['frequency']} MHz", locator),
                ("site_id", site, locator),
                ("programme_id", name, rds_locator),
                ("pi", row["pi"], rds_locator),
                ("rds_ps", row["ps"], rds_locator),
                ("status", f"Listed in the Digita {edition} FM table", locator),
            ):
                add_source(db, "fm_transmission", transmission_id, field, value,
                           source, field_locator, "network_operator")
            if row["regional"] and row["network_pi"] != row["pi"]:
                add_source(db, "fm_transmission", transmission_id, None, row["network_pi"],
                           source, f"{network_header}, network PI", "network_operator")
            if ecc_value is not None:
                add_source(db, "fm_transmission", transmission_id, "ecc", ecc["value"],
                           ecc, ecc["locator"], "standard", "derived")

        validate_fm_sources(db, self.country_code, len(rows),
                            ("frequency_hz", "pi", "rds_ps", "programme_id", "site_id"))
        added = self.fill.apply(db, snapshot, programmes)
        import_streams(db, programmes, catalogue["url"], stations, [], national_ids=programmes)
        if added:
            validate_fm_sources(db, self.country_code, len(rows) + added, ("frequency_hz", "pi", "programme_id"))
        return len(rows) + added
