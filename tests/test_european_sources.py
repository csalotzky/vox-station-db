import unittest
from unittest.mock import patch

from station_ingest.countries.ch import reconcile
from station_ingest.countries.de import exact_assignments, register_rows
from station_ingest.countries.ee import match_observation


class EuropeanSourceTests(unittest.TestCase):
    def test_public_value_keeps_one_pi_for_distinct_frequencies(self):
        self.assertEqual(exact_assignments("D301;D301", "89,2; 90.5;89.2"),
                         [("D301", 89_200_000), ("D301", 90_500_000)])
        self.assertEqual(exact_assignments("D301;D302", "89,2;90,5"), [])
        self.assertEqual(exact_assignments("D301;D302", "89,2"), [])
        self.assertEqual(exact_assignments("D301", ""), [])

    def test_public_value_deduplicates_output_and_retains_source_rows(self):
        grid = [
            ("1", {"A": "Bundesland", "B": "Gebiet", "E": "Enthaltene Programme",
                   "F": "UKW", "H": "piCode (RDS)", "I": "Frequenz UKW\n[MHz]"}),
            ("3", {"B": "First", "E": "Fixture", "F": "1", "H": "D301", "I": "89,2"}),
            ("4", {"B": "Second", "E": "Fixture", "F": "1", "H": "D301", "I": "89.2"}),
            ("5", {"B": "Second", "E": "Digital", "F": "0", "H": "D302", "I": "89.2"}),
        ]
        sheets = {"Fixture": grid, "First": grid[:2], "Second": [grid[0], *grid[2:]]}
        with patch("station_ingest.countries.de.worksheet_rows", side_effect=lambda _, sheet: sheets[sheet]):
            rows = register_rows({}, "Fixture")
        self.assertEqual(list(rows), [("Fixture", "D301", 89_200_000)])
        self.assertEqual([x[:2] for x in next(iter(rows.values()))], [("First", "3"), ("Second", "4")])

    def test_bakom_requires_a_unique_current_site_and_rejects_conflicting_pis(self):
        row = {"programme": "Demo", "site": "Example", "hz": 99_100_000, "grid": (2_600_000, 1_200_000),
               "pi": "4F10 /"}
        feature = {"properties": {"id": 5, "program": "Demo", "name": "Example", "service": "RADIO",
                                  "freqchan": "99.1 MHz"},
                   "geometry": {"coordinates": [2_600_010, 1_200_000]}}
        register = {"features": [feature, feature]}
        self.assertEqual(len(reconcile([row, row], register)), 1)
        self.assertEqual(reconcile([row, {**row, "pi": "4F11 /"}], register), [])
        self.assertEqual(reconcile([{**row, "grid": (2_600_200, 1_200_000)}], register), [])
        self.assertEqual(reconcile([{**row, "hz": 99_200_000}], register), [])
        self.assertEqual(reconcile([row], {"features": []}), [])

    def test_ttja_observation_requires_an_unambiguous_transmitter(self):
        page = "4\nVikerraadio\nAsukoht Maakond MHz Pol\nTALLINN KLOOSTRIMETSA Harju maakond 104,1 V\n"
        self.assertEqual(match_observation([page], "Vikerraadio", 104_100_000)[0][1], "TALLINN KLOOSTRIMETSA")
        with self.assertRaisesRegex(ValueError, "found 2"):
            match_observation([page + "SECOND Harju maakond 104,1 H\n"], "Vikerraadio", 104_100_000)
