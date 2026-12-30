import csv
from contextlib import closing
from io import StringIO
from pathlib import Path
import sqlite3
import unittest

from station_ingest.countries.dk import COLUMNS, DenmarkImporter, series_for
from tests.test_wikipedia_importer import Wiki, ukw_page


class DenmarkTests(unittest.TestCase):
    def test_build_only_links_exact_reviewed_assignments(self):
        root = Path(__file__).resolve().parents[1]
        adapter = DenmarkImporter(root)
        row = dict.fromkeys(COLUMNS, "")
        row.update(KalCase="H101190 - 2", Navn="Bauer Media ApS", Tilladelsestype="Lokale FM-sendere",
                   Adresse="Test site", Bynavn="Rønne", SenderFreqStart="94,3", SenderFreqEnd="94,3",
                   AntennaLocation="POINT (14.7 55.1)", Sendeeffekt="160 W")
        out = StringIO()
        writer = csv.DictWriter(out, sorted(COLUMNS), delimiter=";")
        writer.writeheader()
        writer.writerows([row, row, {**row, "KalCase": "H101190 - 3", "Navn": "Other Holder"},
                          {**row, "SenderFreqEnd": "95,3"},
                          {**row, "Tilladelsestype": "Retransmission af radio og tv"}])
        snapshot = {"register": {"content": out.getvalue(), "retrieved_on": "2026-12-30",
                                 "url": "https://example.test/registry"}}
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript((root / "schema.sql").read_text(encoding="utf-8"))
            self.assertEqual(adapter.populate(db, snapshot), 2)
            self.assertEqual(db.execute("SELECT network_name, pi_pattern FROM fm_pi_ranges").fetchall(),
                             [("Bornholm 2", "9v55")])
            self.assertEqual(db.execute("SELECT COUNT(pi), COUNT(ecc) FROM fm_transmissions").fetchone(), (0, 0))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM record_sources WHERE record_type='fm_pi_range'").fetchone(), (3,))

    def register(self, *rows):
        out = StringIO()
        writer = csv.DictWriter(out, sorted(COLUMNS), delimiter=";")
        writer.writeheader()
        for number, (case, holder, frequency, place) in enumerate(rows):
            row = dict.fromkeys(COLUMNS, "")
            row.update(KalCase=case, Navn=holder, Tilladelsestype="Lokale FM-sendere", Adresse=f"Road {number}",
                       Bynavn="Town", SenderFreqStart=frequency, SenderFreqEnd=frequency,
                       AntennaLocation=place, Sendeeffekt="160 W", Antennehojde="50")
            writer.writerow(row)
        return {"url": "https://example.test/registry", "retrieved_on": "2026-12-30", "content": out.getvalue()}

    def test_wikipedia_fills_pi_values_and_names_of_exact_matches_only(self):
        root = Path(__file__).resolve().parents[1]
        adapter = DenmarkImporter(root)
        wiki = Wiki(self, "DK")
        wiki.add("Sender Test", ukw_page(["94,3", "The Voice", "", "9619", "", "20", "V"],
                                         ["95,3", "Other Radio", "", "9620", "", "20", "V"],
                                         ["96,3", "Far Radio", "", "9621", "", "20", "V"]),
                 qid="Q1", lat=55.1, lon=14.7)
        adapter.wikipedia = wiki.importer
        snapshot = {"register": self.register(("H1 - 1", "Holder One ApS", "94,3", "POINT (14.7 55.1)"),
                                              ("H2 - 1", "Holder Two ApS", "95,3", "POINT (15.7 55.1)"),
                                              ("H3 - 1", "Holder Three ApS", "96,3", "POINT (14.71 55.1)"),
                                              ("H4 - 1", "Holder Four ApS", "96,3", "POINT (14.72 55.1)")),
                    **wiki.snapshot()}
        adapter.check_sources(snapshot)
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript((root / "schema.sql").read_text(encoding="utf-8"))
            self.assertEqual(adapter.populate(db, snapshot), 4)
            rows = db.execute("""
                SELECT frequency_hz, pi, ecc, pi_verification, erp_w, polarization, programme.name
                FROM fm_transmissions JOIN programmes AS programme USING (programme_id) ORDER BY transmission_id
            """).fetchall()
            self.assertEqual(rows[0], (94_300_000, 0x9619, 0xE1, "unverified", 20_000.0, "vertical", "The Voice"))
            self.assertEqual(rows[1][1:], (None, None, None, None, None, "Holder Two ApS (H2 - 1)"))
            self.assertEqual([row[1] for row in rows[2:]], [None, None])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM fm_transmissions").fetchone(), (4,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM programmes").fetchone(), (4,))
            sources = db.execute("SELECT source_url, source_type FROM record_sources WHERE field_name = 'pi'").fetchall()
            self.assertEqual(len(sources), 1)
            self.assertIn("oldid=", sources[0][0])
        notes = adapter.wikipedia.report_path.read_text(encoding="utf-8")
        self.assertIn("Sender Test", notes)

    def test_only_programmes_named_from_wikipedia_get_stream_candidates(self):
        root = Path(__file__).resolve().parents[1]
        adapter = DenmarkImporter(root)
        wiki = Wiki(self, "DK")
        wiki.add("Sender Test", ukw_page(["94,3", "Qmusic", "", "9619", "", "20", "V"]), qid="Q1", lat=55.1, lon=14.7)
        adapter.wikipedia = wiki.importer
        snapshot = {"register": self.register(("H1 - 1", "Qmusic", "94,3", "POINT (14.7 55.1)"),
                                              ("H2 - 1", "Qmusic", "95,3", "POINT (15.7 55.1)")), **wiki.snapshot()}
        self.assertTrue(adapter.uses_radio_browser)
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript((root / "schema.sql").read_text(encoding="utf-8"))
            adapter.populate(db, snapshot)
            matched = db.execute("""
                SELECT programme.name, match.radio_browser_uuid FROM stream_matches AS match
                JOIN programmes AS programme USING (programme_id)
            """).fetchall()
        self.assertEqual(matched, [("Qmusic", "00000000-0000-0000-0000-000000000001")])

    def test_register_alone_still_builds_without_wikipedia(self):
        root = Path(__file__).resolve().parents[1]
        adapter = DenmarkImporter(root)
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript((root / "schema.sql").read_text(encoding="utf-8"))
            self.assertEqual(adapter.populate(db, {"register": self.register(("H1 - 1", "Holder", "94,3", "POINT (1 2)"))}), 1)
            self.assertEqual(db.execute("SELECT COUNT(pi) FROM fm_transmissions").fetchone(), (0,))

    def test_series_need_the_digit_range_four_to_f(self):
        series = {"9vE6": ["Bornholm 3"]}
        self.assertEqual(series_for(0x94E6, series), ["Bornholm 3"])
        self.assertEqual(series_for(0x9FE6, series), ["Bornholm 3"])
        self.assertEqual(series_for(0x93E6, series), [])
        self.assertEqual(series_for(0x84E6, series), [])

