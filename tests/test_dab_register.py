import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from station_ingest.countries.cz import dab_rows
from station_ingest.countries.de import dab_assignments
from station_ingest.countries.fr_dab import INDEX, StationPage, station_sid
from station_ingest.dab_register import populate_sid_register


SOURCE = {"url": "https://example.test/record", "retrieved_on": "2026-12-31"}
ECC = {**SOURCE, "value": "E2", "pi_prefix": "2", "locator": "Table 3"}


class DabRegisterTests(unittest.TestCase):
    def test_ctu_preserves_exact_audio_sid_and_name(self):
        with patch("station_ingest.countries.cz.read_pages",
                   return_value=["Service id Program\n2F27 ČRo Jazz\n2F31 Radio Beat\n2F312345 Data"]):
            self.assertEqual([(sid, name) for sid, name, *_ in dab_rows(SOURCE)],
                             [("2F27", "ČRo Jazz"), ("2F31", "Radio Beat")])

    def test_german_dab_uses_regional_ids_without_pairing_ambiguous_values(self):
        headers = ("1", {"A": "Gebiet", "B": "Enthaltene Programme", "C": "DAB+",
                         "D": "SID (DAB)", "E": "Ensemble-ID", "F": "Ensemble- Block"})
        summary = [headers, ("2", {"A": "Berlin", "B": "Example", "C": "1", "D": "1112"})]
        regional = [headers,
                    ("8", {"A": "Berlin", "B": "Example", "C": "1", "D": "0xD123",
                           "E": "10BC;10BC;10EB", "F": "5C;8D"}),
                    ("9", {"A": "Berlin", "B": "Variants", "C": "1", "D": "DABC;DABD"}),
                    ("10", {"A": "Berlin", "B": "Data only", "C": "1", "D": "DABC1234"})]
        sheets = {"Summary": summary, "Berlin": regional}
        with patch("station_ingest.countries.de.worksheet_rows", side_effect=lambda _, sheet: sheets[sheet]):
            rows = list(dab_assignments(SOURCE, "Summary", "V3"))
        self.assertEqual([(row.sid, row.eid, row.block) for row in rows],
                         [("D123", "10BC", "5C;8D"), ("D123", "10EB", "5C;8D")])

    def test_arcom_extracts_only_dab_sid_and_requires_one_distinct_code(self):
        html = ("<h1>O2 Radio</h1><ul><li>FM - locale - PI=FDA1</li>"
                "<li>DAB+ - locale - <strong>SID=FDA2</strong></li></ul>")
        self.assertEqual(station_sid({**SOURCE, "content": html})["sid"], "FDA2")
        self.assertIsNone(station_sid({**SOURCE, "content": html + "<li>DAB+ - locale - SID=FAB0</li>"}))
        self.assertIsNone(station_sid({**SOURCE, "content": "<h1>Example</h1><li>FM - locale - PI=FDA1</li>"}))

    def test_arcom_catalogue_deduplicates_station_links_and_stays_on_site(self):
        page = StationPage()
        page.feed(f'<a href="{INDEX}/sud-radio?ref=one">Sud</a><a href="{INDEX}/sud-radio">Sud</a>'
                  f'<a href="{INDEX}/sud-radio/transmitters">Transmitters</a>'
                  f'<a href="{INDEX.replace("www.arcom.fr", "example.test")}/other">Other</a>')
        self.assertEqual(page.links, {INDEX + "/sud-radio"})

    def test_sid_register_reuses_fm_programme_and_excludes_conflicting_codes_from_lookup(self):
        with sqlite3.connect(":memory:") as db:
            db.executescript(Path("schema.sql").read_text(encoding="utf-8"))
            db.execute("INSERT INTO programmes (programme_id,name,country_code) VALUES ('cz-beat','Radio Beat','CZ')")
            programmes = {"cz-beat": {"name": "Radio Beat", "aliases": []}}
            records = [("2F31", "Radio Beat", SOURCE, "line 1"), ("2F31", "Radio Beat", SOURCE, "line 1"),
                       ("2F27", "ČRo Jazz", SOURCE, "line 2"), ("2F27", "Other programme", SOURCE, "line 3")]
            populate_sid_register(db, "CZ", programmes, records, ECC)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM dab_services").fetchone()[0], 3)
            self.assertEqual(db.execute("SELECT programme_id,ecc FROM dab_services WHERE sid=0x2F31").fetchone(),
                             ("cz-beat", 0xE2))
            self.assertEqual(db.execute("SELECT DISTINCT ecc FROM dab_services WHERE sid=0x2F27").fetchall(),
                             [(None,)])
            self.assertEqual(db.execute("SELECT eid FROM dab_ensembles").fetchone(), (None,))
