from contextlib import closing, redirect_stdout
from io import StringIO
from pathlib import Path
import sqlite3
import unittest
from uuid import UUID

from station_ingest.matching import SHARED_PI_REASON, import_streams

CATALOGUE = "https://example.test/json/stations"
SHARED = {"generic_words": ["radio", "region", "plus"]}


def station(number, name):
    return {"stationuuid": str(UUID(int=number)), "name": name, "votes": 0, "lastcheckok": 1,
            "url": f"https://stream.example/{number}", "url_resolved": ""}


class SharedPiCarryTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(closing(sqlite3.connect(":memory:")))
        self.db.executescript(Path("schema.sql").read_text(encoding="utf-8"))

    def match(self, spellings, stations, shared=SHARED):
        """spellings: [(name, pi)]; every spelling gets one transmission with that PI and ECC E2."""
        programmes = {}
        for number, (name, pi) in enumerate(spellings):
            programme_id = f"p{number}"
            programmes[programme_id] = {"name": name, "aliases": []}
            self.db.execute("INSERT INTO programmes (programme_id, name, country_code) VALUES (?, ?, 'CZ')",
                            (programme_id, name))
            self.db.execute("INSERT INTO fm_transmissions (transmission_id, programme_id, frequency_hz, pi, ecc, status)"
                            " VALUES (?, ?, 90000000, ?, 226, 'active')", (f"t{number}", programme_id, pi))
        with redirect_stdout(StringIO()) as output:
            import_streams(self.db, programmes, CATALOGUE, stations, [], shared_pi=shared)
        rows = self.db.execute("SELECT programme_id, radio_browser_uuid, status, rank, notes FROM stream_matches "
                               "ORDER BY programme_id, rank").fetchall()
        return rows, output.getvalue()

    def test_spelling_without_candidate_takes_the_candidate_of_a_spelling_with_the_same_pi(self):
        rows, output = self.match([("Evropa 2", 0x2204), ("Evropa 2 Morava", 0x2204)], [station(1, "Evropa 2")])
        self.assertEqual([(row[0], row[1], row[2], row[3]) for row in rows],
                         [("p0", str(UUID(int=1)), "candidate", 1), ("p1", str(UUID(int=1)), "candidate", 1)])
        self.assertEqual(rows[1][4], f"{SHARED_PI_REASON[0].upper()}{SHARED_PI_REASON[1:]} from Evropa 2. "
                                     "Radio Browser name: Evropa 2")
        self.assertIn("Shared-PI carry: 1 candidates added, 0 groups blocked", output)

    def test_own_candidates_stay_untouched_and_nothing_is_carried_to_them(self):
        stations = [station(1, "Evropa 2"), station(2, "Evropa 2 Morava"), station(3, "Evropa 2 Morava")]
        rows, output = self.match([("Evropa 2", 0x2204), ("Evropa 2 Morava", 0x2204)], stations)
        by_programme = {}
        for programme, uuid, _, rank, notes in rows:
            by_programme.setdefault(programme, []).append((uuid, rank, notes.startswith("Carried")))
        self.assertEqual(by_programme["p0"], [(str(UUID(int=1)), 1, False)])
        self.assertTrue(all(not carried for _, _, carried in by_programme["p1"]))
        self.assertIn("0 candidates added", output)

    def test_guard_a_blocks_groups_without_a_common_brand_word(self):
        rows, output = self.match([("Radio Prostor", 0x210E), ("ZET", 0x210E)], [station(1, "Radio Prostor")])
        self.assertEqual([row[0] for row in rows], ["p0"])
        self.assertIn("0 candidates added, 1 groups blocked", output)

    def test_guard_b_blocks_groups_with_two_candidate_sets(self):
        stations = [station(1, "Signal Brno"), station(2, "Signal")]
        rows, output = self.match([("Signal", 0x2311), ("Signal Brno", 0x2311), ("Signal Praha", 0x2311)], stations)
        self.assertEqual({row[0] for row in rows}, {"p0", "p1"})
        self.assertIn("0 candidates added, 1 groups blocked", output)

    def test_different_pis_share_nothing(self):
        rows, _ = self.match([("Evropa 2", 0x2204), ("Evropa 2 Morava", 0x2B04)], [station(1, "Evropa 2")])
        self.assertEqual([row[0] for row in rows], ["p0"])

    def test_the_carry_is_off_by_default(self):
        rows, output = self.match([("Evropa 2", 0x2204), ("Evropa 2 Morava", 0x2204)], [station(1, "Evropa 2")],
                                  shared=None)
        self.assertEqual([row[0] for row in rows], ["p0"])
        self.assertNotIn("Shared-PI", output)


if __name__ == "__main__":
    unittest.main()
