import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch



class RtrPiPatternBuildTests(unittest.TestCase):
    def test_build_creates_one_row_per_pi_with_stable_ids_and_derived_source(self):
        import json
        from station_ingest.countries.at import AustriaImporter
        root = Path(".")
        importer = AustriaImporter(root)
        source = {"url": "https://rtr.example/register", "retrieved_on": "2026-12-30", "content": json.dumps({
            "status": 200, "version": {"total_rows": 2}, "data": [
                {"programm_typ": "Analoger Hörfunk", "programm_liste": "Kronehit", "veranstalter_name": "K GmbH",
                 "funkst_name": "MATTERSBURG", "funkst_standort": "Hartl", "funkst_bundesland": "Burgenland",
                 "funkst_ost": "016E24 00", "funkst_nord": "47N44 00", "funkst_polarisation": "V",
                 "funkst_frequenz": 103.4, "funkst_channel": None, "funkst_leistung_kw": 1.0,
                 "funkst_rds": "A4v3FF", "gebiet_code": "1", "gebiet_name": "x"},
                {"programm_typ": "Analoger Hörfunk", "programm_liste": "Ö3", "veranstalter_name": "ORF",
                 "funkst_name": "MATTERSBURG", "funkst_standort": "Hartl", "funkst_bundesland": "Burgenland",
                 "funkst_ost": "016E24 00", "funkst_nord": "47N44 00", "funkst_polarisation": "V",
                 "funkst_frequenz": 99.9, "funkst_channel": None, "funkst_leistung_kw": 1.0,
                 "funkst_rds": "A203", "gebiet_code": "1", "gebiet_name": "x"},
            ]}, ensure_ascii=False)}
        catalogue = {"url": "https://rb.example/json/stations", "retrieved_on": "2026-12-30",
                     "content": json.dumps([{"stationuuid": "00000000-0000-0000-0000-000000000001", "name": "Other",
                                             "countrycode": "AT", "url": "https://s.example/1", "url_resolved": ""}])}
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(Path("schema.sql").read_text(encoding="utf-8"))
            with patch("station_ingest.countries.at.at_dab.populate"):
                count = importer.populate(db, {"rtr": source, "radio_browser": catalogue})
            self.assertEqual(count, 3)
            rows = db.execute("SELECT transmission_id, pi, ecc, pi_verification FROM fm_transmissions ORDER BY transmission_id").fetchall()
            ids = [row[0] for row in rows]
            self.assertEqual(len(ids), 3)
            self.assertTrue(any(i.endswith("-103400000-a4ff") for i in ids))
            self.assertTrue(any(i.endswith("-103400000-a3ff") for i in ids))
            self.assertTrue(any(i.endswith("-99900000") for i in ids))
            by_id = {row[0].rsplit("-", 1)[-1]: row for row in rows}
            self.assertEqual(by_id["a4ff"][1:], (0xA4FF, 0xE0, "unverified"))
            self.assertEqual(by_id["a3ff"][1:], (0xA3FF, 0xE0, "unverified"))
            self.assertEqual(by_id["99900000"][1:], (0xA203, 0xE0, "verified"))
            derived = db.execute("""SELECT source_value, evidence_type, locator FROM record_sources
                WHERE field_name = 'pi' AND record_id LIKE '%-a4ff'""").fetchall()
            self.assertEqual(len(derived), 1)
            self.assertEqual(derived[0][:2], ("A4v3FF", "derived"))
            self.assertIn("not documented by RTR", derived[0][2])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM fm_pi_ranges").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
