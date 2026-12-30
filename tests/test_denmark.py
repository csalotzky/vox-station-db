import csv
from contextlib import closing
from io import StringIO
from pathlib import Path
import sqlite3
import unittest

from station_ingest.countries.dk import COLUMNS, DenmarkImporter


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
