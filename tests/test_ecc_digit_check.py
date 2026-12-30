from contextlib import closing
import json
from pathlib import Path
import sqlite3
import unittest
from unittest.mock import patch

from station_ingest.countries.ee import EstoniaImporter
from station_ingest.countries.fi import FinlandImporter
from station_ingest.countries.fr import FranceImporter


ROOT = Path(__file__).resolve().parents[1]


def catalogue(country):
    return {"url": "https://rb.example/json/stations", "retrieved_on": "2026-12-30",
            "content": json.dumps([{"stationuuid": "00000000-0000-0000-0000-000000000001", "name": "Other",
                                    "countrycode": country, "url": "https://s.example/1", "url_resolved": ""}])}


def database():
    db = sqlite3.connect(":memory:")
    db.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
    return db


class EccDigitCheckTests(unittest.TestCase):
    def test_france_gives_the_ecc_only_to_pis_with_the_country_digit(self):
        importer = FranceImporter(ROOT)
        self.assertEqual(importer.ecc_for("F201"), 0xE1)
        self.assertEqual(importer.ecc_for("f201"), 0xE1)
        self.assertIsNone(importer.ecc_for("6201"))

    def test_finland_gives_the_ecc_only_to_pis_with_the_country_digit(self):
        def row(number, pi):
            return {"name": f"Fixture {number}", "site": "Site", "network": "N", "row": number, "site_key": "site",
                    "hz": 87_900_000 + number * 100_000, "frequency": f"87,{9 + number}", "ps": "FIXTURE",
                    "pi": pi, "regional": False, "network_pi": pi}
        importer = FinlandImporter(ROOT)
        with closing(database()) as db, patch("station_ingest.countries.fi.register_rows",
                                              return_value=("2025-01-07", [row(1, "6201"), row(2, "F201")])):
            importer.populate(db, {"digita": {"url": "https://example.test/fi.pdf", "retrieved_on": "2026-12-30"},
                                   "radio_browser": catalogue("FI")})
            self.assertEqual(db.execute("SELECT pi, ecc, ecc_origin FROM fm_transmissions ORDER BY pi").fetchall(),
                             [(0x6201, 0xE1, "derived"), (0xF201, None, None)])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM record_sources WHERE field_name = 'ecc'").fetchone()[0], 1)

    def test_estonia_gives_the_ecc_only_to_pis_with_the_country_digit(self):
        selected = {("Fixture A", 90_000_000): ("2201", {1}, [(1, "Site", "Harju maakond", "90,0", "H")]),
                    ("Fixture B", 91_000_000): ("F202", {1}, [(1, "Site", "Harju maakond", "91,0", "H")])}
        importer = EstoniaImporter(ROOT)
        with closing(database()) as db, patch.object(EstoniaImporter, "rows", return_value=selected):
            importer.populate(db, {"ttja": {"url": "https://example.test/ee.pdf", "retrieved_on": "2026-12-30"},
                                   "radio_browser": catalogue("EE")})
            self.assertEqual(db.execute("SELECT pi, ecc, ecc_origin FROM fm_transmissions ORDER BY pi").fetchall(),
                             [(0x2201, 0xE4, "derived"), (0xF202, None, None)])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM record_sources WHERE field_name = 'ecc'").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
