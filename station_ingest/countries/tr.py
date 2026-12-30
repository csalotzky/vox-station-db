"""Import a three-area pilot from TRT's published FM frequency tables."""

import json
import re

from ..html_tables import TableReader
from ..matching import import_streams
from ..normalization import frequency_hz, name_key
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources
from ..wikipedia.combine import WikipediaFill


URLS = {
    "istanbul-uskudar": "https://radyo.trt.net.tr/frekanslar",
    "ankara-cankaya": "https://radyo.trt.net.tr/frekanslar/ankara-cankaya",
    "bursa-merkez": "https://radyo.trt.net.tr/frekanslar/bursa-merkez",
}
ALIASES = {"Radyo-1": ["TRT Radyo 1"], "Radyo-3": ["TRT Radyo 3"], "TRT-FM": ["TRT FM"]}


def trt_rows(source):
    section = re.search(r'<div[^>]*\bid="tablefrekans"[^>]*>\s*([^<]+)(<table\b.*?</table>)',
                        source["content"], re.S | re.I)
    if not section:
        raise ValueError(f"No TRT frequency table in {source['url']}")
    area, table = section.groups()
    reader = TableReader()
    reader.feed(table)
    _, (header, *rows) = reader.tables[0]
    if header != ["KANAL", "FREKANS"] or not rows:
        raise ValueError(f"Unexpected TRT frequency table in {source['url']}")
    return area.strip(), [(name, frequency_hz(frequency)) for name, frequency in rows]


class TurkeyImporter:
    country_code = "TR"

    def __init__(self, root):
        self.fill = WikipediaFill(root, self.country_code)
        self.source_urls = {**URLS, **self.fill.source_urls}
        self.snapshot_path = root / ".cache/tr-trt.json"
        self.output_path = root / ".cache/tr-trt.sqlite"

    def fetch_sources(self):
        return self.fill.fetch_sources(URLS)

    def check_sources(self, snapshot):
        for key in URLS:
            trt_rows(snapshot[key])
        self.fill.check_sources(snapshot)

    def populate(self, db, snapshot):
        programmes = {}
        assignments = set()
        for key in URLS:
            source = snapshot[key]
            area, rows = trt_rows(source)
            for name, hz in rows:
                station_slug = name_key(name).replace(" ", "-")
                programme_id = f"tr-trt-{station_slug}"
                locator = f"TRT FM table, {area}, {name}, {hz / 1_000_000:g} MHz"
                if programme_id not in programmes:
                    aliases = ALIASES.get(name, [])
                    programmes[programme_id] = {"name": name, "aliases": aliases}
                    db.execute("""
                        INSERT INTO programmes (programme_id, name, country_code, aliases)
                        VALUES (?, ?, 'TR', ?)
                    """, (programme_id, name, json.dumps(aliases)))
                    add_source(db, "programme", programme_id, "name", name, source, f"{locator}, KANAL")
                transmission_id = f"tr-{key}-{station_slug}-{hz}"
                if transmission_id in assignments:
                    continue
                assignments.add(transmission_id)
                db.execute("""
                    INSERT INTO fm_transmissions (transmission_id, programme_id, frequency_hz, status)
                    VALUES (?, ?, ?, 'active')
                """, (transmission_id, programme_id, hz))
                for field, value in (("programme_id", name), ("frequency_hz", f"{hz / 1_000_000:g} MHz"),
                                     ("coverage_area", area)):
                    add_source(db, "fm_transmission", transmission_id, field, value, source, locator)

        added = self.fill.apply(db, snapshot, programmes)
        catalogue = snapshot["radio_browser"]
        import_streams(db, programmes, catalogue["url"], radio_catalogue(catalogue, self.country_code), [])
        count = len(assignments) + added
        validate_fm_sources(db, self.country_code, count, ("programme_id", "frequency_hz"), require_site=False)
        return count
