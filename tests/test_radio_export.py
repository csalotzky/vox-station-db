import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from uuid import UUID

from scripts import export_radio


class RadioExportTests(unittest.TestCase):
    def test_exact_russian_pi_exports_without_a_transmitter(self):
        candidate, approved, rejected = (UUID(int=i) for i in range(1, 4))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "radio.sqlite"
            with closing(sqlite3.connect(path)) as db, db:
                db.executescript(Path("schema.sql").read_text(encoding="utf-8"))
                db.execute("INSERT INTO programmes (programme_id, name, country_code) VALUES ('ru', 'Demo', 'RU')")
                db.executemany("INSERT INTO fm_pi_ranges VALUES (?, ?, 'Demo', ?, 'ru')", (
                    ("exact", "RU", "71a2"), ("range", "RU", "7x12"),
                    ("wrong-prefix", "RU", "8123"), ("foreign", "DK", "7123"),
                ))
                db.executemany("""
                    INSERT INTO stream_matches (programme_id, radio_browser_uuid, status, rank)
                    VALUES ('ru', ?, ?, ?)
                """, ((str(candidate), "candidate", 1), (str(approved), "approved", 2),
                      (str(rejected), "rejected", 3)))
            self.assertEqual(export_radio.read_rows(path), [
                (0xE0, export_radio.SOURCE_FM, 0x71A2, approved.bytes),
                (0xE0, export_radio.SOURCE_FM, 0x71A2, candidate.bytes),
            ])
