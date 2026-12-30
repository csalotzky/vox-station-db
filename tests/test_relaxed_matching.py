import sqlite3
import unittest
from contextlib import closing
from io import StringIO
from contextlib import redirect_stdout
from pathlib import Path
from uuid import UUID

from station_ingest.matching import RELAXED_REASON, import_streams

CATALOGUE = "https://example.test/json/stations"
RELAXED = {"generic_words": ["radio", "das", "international", "on"], "state_names": ["Wien", "Tirol", "Kärnten"]}


def station(number, name, **metadata):
    return {"stationuuid": str(UUID(int=number)), "name": name, "votes": 0, "lastcheckok": 1,
            "url": f"https://stream.example/{number}", "url_resolved": "", **metadata}


class RelaxedNameTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(closing(sqlite3.connect(":memory:")))
        self.db.executescript(Path("schema.sql").read_text(encoding="utf-8"))
        self.db.execute("INSERT INTO programmes (programme_id, name, country_code) VALUES ('p', 'x', 'AT')")

    def match(self, name, stations, relaxed=RELAXED, **programme):
        self.db.execute("DELETE FROM stream_matches")
        programmes = {"p": {"name": name, "aliases": [], **programme}}
        with redirect_stdout(StringIO()) as output:
            ambiguous = import_streams(self.db, programmes, CATALOGUE, stations, [], relaxed_names=relaxed)
        rows = list(self.db.execute("SELECT radio_browser_uuid, status, rank, notes FROM stream_matches ORDER BY rank"))
        return rows, ambiguous, output.getvalue()

    def test_unique_hit_is_a_candidate_with_the_relaxed_note(self):
        rows, ambiguous, output = self.match("Pirate Radio", [station(1, "Pirate Radio Austria")])
        self.assertEqual([row[:3] for row in rows], [(str(UUID(int=1)), "candidate", 1)])
        self.assertTrue(rows[0][3].startswith(RELAXED_REASON))
        self.assertEqual(ambiguous, [])
        self.assertIn("1 candidates added, 0 ambiguous", output)

    def test_tier_is_off_without_configuration(self):
        rows, _, output = self.match("Pirate Radio", [station(1, "Pirate Radio Austria")], relaxed=None)
        self.assertEqual(rows, [])
        self.assertEqual(output, "")

    def test_exact_candidate_blocks_the_tier(self):
        stations = [station(1, "Pirate Radio"), station(2, "Pirate Radio Austria")]
        rows, _, _ = self.match("Pirate Radio", stations)
        self.assertEqual([row[0] for row in rows], [str(UUID(int=1))])
        self.assertNotIn(RELAXED_REASON, rows[0][3])

    def test_several_hits_add_nothing_and_are_returned(self):
        stations = [station(1, "Technikum ONE"), station(2, "Technikum ONE HQ plus")]
        rows, ambiguous, output = self.match("ONE Technikum", stations)
        self.assertEqual(rows, [])
        self.assertEqual(ambiguous, [("p", [str(UUID(int=1)), str(UUID(int=2))])])
        self.assertIn("0 candidates added, 1 ambiguous", output)

    def test_subset_goes_from_programme_to_station_only(self):
        # The station has fewer distinctive words than the programme: no match.
        rows, ambiguous, _ = self.match("Austrian International Radio AIR", [station(1, "AIR-Radio")])
        self.assertEqual((rows, ambiguous), ([], []))
        # The programme has fewer words than the station: match.
        rows, _, _ = self.match("Antenne Mix", [station(2, "Antenne Mix Plus")])
        self.assertEqual(len(rows), 1)

    def test_shared_word_needs_four_letters(self):
        rows, ambiguous, _ = self.match("vida on air", [station(1, "AIR-Radio"), station(2, "vida on air live air")])
        self.assertEqual([row[0] for row in rows], [str(UUID(int=2))])
        rows, ambiguous, _ = self.match("Air", [station(3, "AIR-Radio")])
        self.assertEqual((rows, ambiguous), ([], []))

    def test_number_only_words_never_match(self):
        rows, ambiguous, _ = self.match("Radio 88.6", [station(1, "Rock 88.6 Extra"), station(2, "88.6 Hits")])
        self.assertEqual((rows, ambiguous), ([], []))

    def test_station_state_must_not_contradict_known_programme_state(self):
        stations = [station(1, "Welle 1 Wien", state="Wien")]
        rows, _, _ = self.match("Welle 1 Kärnten", stations, states={"karnten"})
        self.assertEqual(rows, [])
        rows, _, _ = self.match("Welle 1 Kärnten", stations, states={"wien"})
        self.assertEqual(len(rows), 1)
        # Unknown state on either side does not block.
        rows, _, _ = self.match("Welle 1 Kärnten", [station(2, "Welle 1 Wien")], states={"karnten"})
        self.assertEqual(len(rows), 1)
        rows, _, _ = self.match("Welle 1 Kärnten", stations)
        self.assertEqual(len(rows), 1)

    def test_state_and_generic_words_are_data_not_code(self):
        stations = [station(1, "Kanal Tirol")]
        rows, _, _ = self.match("Kanal", stations, relaxed={"generic_words": [], "state_names": []})
        self.assertEqual(len(rows), 1)


if __name__ == "__main__":
    unittest.main()
