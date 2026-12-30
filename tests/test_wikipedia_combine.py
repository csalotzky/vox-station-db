from contextlib import closing
from pathlib import Path
import sqlite3
import unittest

from station_ingest.wikipedia.combine import WikipediaFill, apply_fill
from station_ingest.wikipedia.config import Country
from station_ingest.wikipedia.importer import Build
from tests.test_wikipedia_importer import Wiki, ukw_page


ROOT = Path(__file__).resolve().parents[1]
ECC = {"pi_prefix": "6", "value": "E0", "url": "https://example.test/etsi", "locator": "Table 3", "retrieved_on": "2026-12-30"}


class FillRowsTests(unittest.TestCase):
    def build(self, rows):
        wiki = Wiki(self, "BE")
        wiki.add("Sender Test", ukw_page(*rows), qid="Q1", lat=50.5, lon=6.25)
        parsed, report = wiki.importer.parse(wiki.snapshot())
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
        db.execute("INSERT INTO programmes (programme_id, name, country_code) VALUES ('p1', 'Official One', 'XX')")
        db.execute("INSERT INTO programmes (programme_id, name, country_code) VALUES ('p2', 'Official Two', 'XX')")
        for number, (frequency, pi) in enumerate([(100_500_000, 0x6369), (101_500_000, 0x6370)], 1):
            db.execute("""INSERT INTO fm_transmissions (transmission_id, programme_id, frequency_hz, pi, ecc, status)
                          VALUES (?, ?, ?, ?, 224, 'active')""", (f"x{number}", f"p{number}", frequency, pi))
        country = Country("XX", "fill_rows", [], ECC)
        build = Build(db, country, parsed and wiki.importer.parse(wiki.snapshot())[1])
        return db, build, parsed

    def test_matches_enrich_other_pi_and_new_rows_are_added_and_rows_without_pi_are_ignored(self):
        db, build, parsed = self.build([
            ["100,5", "Wiki One", "", "6369", "", "20", "V"],      # matches x1 by frequency and PI
            ["101,5", "Wiki Two", "", "6399", "", "20", "V"],      # same frequency as x2, other PI: added and listed
            ["102,5", "Wiki Three", "", "6371", "", "20", "V"],    # not in the official list: added
            ["103,5", "Wiki Four", "", "", "", "20", "V"],         # no PI: ignored
        ])
        result = apply_fill(db, build, parsed)
        self.assertEqual(result.added, 2)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM fm_transmissions").fetchone(), (4,))
        enriched = db.execute("SELECT erp_w, polarization, pi, programme_id FROM fm_transmissions WHERE transmission_id = 'x1'").fetchone()
        self.assertEqual(enriched, (20_000.0, "vertical", 0x6369, "p1"))
        added = db.execute("""
            SELECT fm.frequency_hz, fm.pi, fm.pi_verification, programme.name FROM fm_transmissions AS fm
            JOIN programmes AS programme USING (programme_id) WHERE fm.transmission_id NOT IN ('x1', 'x2')
            ORDER BY fm.frequency_hz""").fetchall()
        self.assertEqual(added, [(101_500_000, 0x6399, "unverified", "Wiki Two"),
                                 (102_500_000, 0x6371, "unverified", "Wiki Three")])
        self.assertTrue(all(row[0].startswith("xxw-") for row in db.execute(
            "SELECT transmission_id FROM fm_transmissions WHERE transmission_id NOT IN ('x1', 'x2')")))
        self.assertEqual(db.execute("SELECT COUNT(*) FROM programmes").fetchone(), (4,))
        self.assertEqual(len(build.report.conflicts), 1)
        self.assertIn("another PI", build.report.conflicts[0])
        self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_official_values_and_names_are_kept(self):
        db, build, parsed = self.build([["100,5", "Wiki One", "", "6369", "", "20", "V"]])
        db.execute("UPDATE fm_transmissions SET erp_w = 5 WHERE transmission_id = 'x1'")
        apply_fill(db, build, parsed)
        self.assertEqual(db.execute("SELECT erp_w, programme_id FROM fm_transmissions WHERE transmission_id = 'x1'").fetchone(),
                         (5.0, "p1"))
        self.assertEqual(db.execute("SELECT name FROM programmes WHERE programme_id = 'p1'").fetchone(), ("Official One",))
        self.assertEqual(build.report.disagreements and len(build.report.disagreements), 1)

    def test_an_official_transmission_without_a_site_gets_the_article_site(self):
        db, build, parsed = self.build([["100,5", "Wiki One", "", "6369", "", "20", "V"]])
        apply_fill(db, build, parsed)
        site = db.execute("""SELECT site.name, site.latitude_deg FROM fm_transmissions AS fm
                             JOIN transmitter_sites AS site USING (site_id) WHERE fm.transmission_id = 'x1'""").fetchone()
        self.assertEqual(site, ("Test", 50.5))
        self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        fields = {row[0] for row in db.execute("SELECT field_name FROM record_sources WHERE record_type = 'transmitter_site'")}
        self.assertEqual(fields, {"name", "latitude_deg", "longitude_deg"})


class WikipediaFillTests(unittest.TestCase):
    def test_a_country_importer_gets_added_programmes_and_the_added_count(self):
        wiki = Wiki(self, "DE")
        wiki.add("Sender Test", ukw_page(["100,5", "Wiki One", "", "D369", "", "20", "V"]), qid="Q1", lat=50.5, lon=6.25)
        fill = WikipediaFill(ROOT, "DE")
        fill.importer = wiki.importer
        self.assertEqual(sorted(fill.source_urls), ["wikipedia"])
        snapshot = wiki.snapshot()
        fill.check_sources(snapshot)
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
            programmes = {}
            self.assertEqual(fill.apply(db, snapshot, programmes), 1)
            self.assertEqual([entry["name"] for entry in programmes.values()], ["Wiki One"])
            self.assertEqual(db.execute("SELECT pi, ecc, pi_verification FROM fm_transmissions").fetchone(), (0xD369, 0xE0, "unverified"))
            self.assertEqual(WikipediaFill(ROOT, "DE").apply(db, {}, {}), 0)  # an old snapshot builds the official data only


if __name__ == "__main__":
    unittest.main()
