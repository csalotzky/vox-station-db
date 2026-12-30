"""Join reviewed TTJA PI readings to the official FM transmitter list."""

import csv
import json
import re

from ..matching import import_streams
from ..normalization import frequency_hz, name_key
from ..pdf_tables import read_pages
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources


REGISTER_ROW = re.compile(r"(.+?)\s+([^\s]+ maakond)\s+(\d{2,3},\d)\s+([HVM])")
ECC_PI_PREFIX = "2"
ECC_SOURCE = {
    "url": "https://www.etsi.org/deliver/etsi_TS/101700_101799/101756/02.01.01_60/ts_101756v020101p.pdf#page=10",
    "retrieved_on": "2026-12-30",
}


def match_observation(pages, programme, hz):
    matches = set()
    for number, page in enumerate(pages, 1):
        lines = [" ".join(line.split()) for line in page.splitlines() if line.strip()]
        if len(lines) < 3 or name_key(lines[1]) != name_key(programme) or lines[2] != "Asukoht Maakond MHz Pol":
            continue
        for line in lines[3:]:
            match = REGISTER_ROW.fullmatch(line)
            if match and frequency_hz(match[3]) == hz:
                matches.add((number, match[1], match[2], match[3], match[4]))
    identities = {match[1:] for match in matches}
    if len(identities) != 1:
        raise ValueError(f"Expected one TTJA transmitter for {programme} at {hz} Hz, found {len(identities)}")
    return sorted(matches)


class EstoniaImporter:
    country_code = "EE"

    def __init__(self, root):
        self.config = json.loads((root / "sources/ee-ttja.json").read_text(encoding="utf-8"))
        self.source_urls = {"ttja": self.config["register_url"]}
        self.snapshot_path = root / ".cache/ee-ttja.json"
        self.output_path = root / ".cache/ee-ttja.sqlite"
        with (root / "sources/ee-ttja-measurements.csv").open(newline="", encoding="utf-8") as file:
            self.observations = list(csv.DictReader(file))

    def rows(self, snapshot):
        pages = read_pages(snapshot["ttja"])
        selected = {}
        for row in self.observations:
            name, code, page = row["programme"], row["pi"], int(row["pdf_page"])
            hz = frequency_hz(row["frequency_mhz"])
            if not re.fullmatch(r"2[0-9A-F]{3}", code) or page < 1:
                raise ValueError(f"Invalid TTJA observation for {name}")
            key = name, hz
            if key in selected and selected[key][0] != code:
                raise ValueError(f"Conflicting TTJA observations for {name} at {hz} Hz")
            if key not in selected:
                selected[key] = (code, set(), match_observation(pages, name, hz))
            selected[key][1].add(page)
        return selected

    def check_sources(self, snapshot):
        self.rows(snapshot)

    def populate(self, db, snapshot):
        rows = self.rows(snapshot)
        source = snapshot["ttja"]
        catalogue = snapshot["radio_browser"]
        programmes, sites = {}, set()
        for (name, hz), (code, observed_pages, matches) in rows.items():
            _, site, county, freq, polarization = matches[0]
            programme_id = "ee-programme-" + name_key(name).replace(" ", "-")
            site_id = "ee-site-" + name_key(site).replace(" ", "-")
            transmission_id = f"{programme_id}-{hz}"
            locator = f"FMraadio {self.config['register_edition']}, page {matches[0][0]}, {name}, {site}"
            if programme_id not in programmes:
                programmes[programme_id] = {"name": name, "aliases": []}
                db.execute("INSERT INTO programmes (programme_id, name, country_code) VALUES (?, ?, 'EE')",
                           (programme_id, name))
                add_source(db, "programme", programme_id, "name", name, source, locator)
            if site_id not in sites:
                db.execute("INSERT INTO transmitter_sites (site_id, name, country_code) VALUES (?, ?, 'EE')",
                           (site_id, site))
                add_source(db, "transmitter_site", site_id, "name", site, source, locator)
                sites.add(site_id)
            ecc_value = 0xE4 if code.upper().startswith(ECC_PI_PREFIX) else None
            db.execute("""
                INSERT INTO fm_transmissions (
                    transmission_id, programme_id, site_id, frequency_hz, pi, ecc, ecc_origin,
                    pi_verification, polarization, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'verified', ?, 'active')
            """, (transmission_id, programme_id, site_id, hz, int(code, 16), ecc_value,
                  "derived" if ecc_value is not None else None, polarization))
            for field, value in (("frequency_hz", f"{freq} MHz"), ("programme_id", name),
                                 ("site_id", f"{site}, {county}"), ("polarization", polarization)):
                add_source(db, "fm_transmission", transmission_id, field, value, source, locator)
            for page in sorted(observed_pages):
                measurement = {"url": f"{self.config['measurement_url']}#page={page}",
                               "retrieved_on": self.config["measurement_retrieved_on"]}
                add_source(db, "fm_transmission", transmission_id, "pi", code, measurement,
                           f"TTJA measurement {self.config['measurement_edition']}, PDF page {page}, RDS display",
                           evidence_type="observation")
            if ecc_value is not None:
                add_source(db, "fm_transmission", transmission_id, "ecc", "E4", ECC_SOURCE,
                           "Page 10, Table 3, Estonia, PI country nibble 2", "standard", "derived")
        import_streams(db, programmes, catalogue["url"], radio_catalogue(catalogue, self.country_code), [])
        validate_fm_sources(db, self.country_code, len(rows), ("pi", "frequency_hz", "programme_id", "site_id"))
        return len(rows)
