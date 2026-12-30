from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from uuid import UUID

from scripts import export_radio
from station_ingest.countries.at_dab import parse_bitrate, parse_sid, service_rows


class AustrianDabTests(unittest.TestCase):
    def test_rtr_programme_table_preserves_data_sid_and_bitrate_footnote(self):
        rows = [
            ("Example FM", "Example GmbH", "HF", "54", "X", "X", "", "", "AD22"),
            ("ASA Info", "Example GmbH", "ZD", "18(**)", "", "", "", "X", "0xE0A0AD21"),
        ]
        markup = "<table>" + "".join(
            "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows
        ) + "</table>"
        audio, data = service_rows({"content": markup, "url": "https://example.test"}, "MUX II", True)
        self.assertEqual(parse_sid(audio[5], audio[2]), 0xAD22)
        self.assertEqual(parse_sid(data[5], data[2]), 0xE0A0AD21)
        self.assertEqual(parse_bitrate(data[3]), 18)
        self.assertIsNone(parse_sid(None, True))
        with self.assertRaises(ValueError):
            parse_sid(data[5], True)

    def test_export_merges_fm_and_dab_and_skips_data_and_missing_sid(self):
        station = UUID(int=1)
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "radio.sqlite"
            with closing(sqlite3.connect(database)) as db, db:
                db.executescript(Path("schema.sql").read_text(encoding="utf-8"))
                db.execute("INSERT INTO programmes (programme_id, name, country_code) VALUES ('p', 'Demo', 'AT')")
                db.execute("INSERT INTO dab_ensembles (ensemble_id, country_code, name) VALUES ('e', 'AT', 'MUX I')")
                db.execute("""
                    INSERT INTO fm_transmissions (transmission_id, programme_id, frequency_hz, pi, ecc, status)
                    VALUES ('t', 'p', 96000000, 0xAD22, 0xE0, 'active')
                """)
                db.execute("""
                    INSERT INTO dab_services
                    (service_id, ensemble_id, programme_id, name, service_type, sid, ecc) VALUES
                    ('a', 'e', 'p', 'Audio', 'audio', 0xAD22, 0xE0),
                    ('b', 'e', 'p', 'Audio', 'audio', 0xAD23, 0xE0),
                    ('c', 'e', NULL, 'Data', 'data', 0xE0A0AD21, 0xE0),
                    ('d', 'e', 'p', 'Unknown SId', 'audio', NULL, 0xE0)
                """)
                db.execute("INSERT INTO stream_matches (programme_id, radio_browser_uuid, status) VALUES ('p', ?, 'candidate')",
                           (str(station),))
                db.commit()
                self.assertEqual(export_radio.read_rows(database),
                                 [(0xE0, 3, 0xAD22, station.bytes), (0xE0, 2, 0xAD23, station.bytes)])
                db.execute("DROP TABLE dab_services")
            self.assertEqual(export_radio.read_rows(database), [(0xE0, 1, 0xAD22, station.bytes)])
