import unittest
from unittest.mock import patch

from station_ingest.countries.au import station_rows
from station_ingest.countries.ca import callsign_pi, labelled_fm_candidates


class OceaniaAndCanadaImportTests(unittest.TestCase):
    def test_acma_fm_book_deduplicates_licence_rows(self):
        named = "2MMM Sydney 104.9 Commercial M OD 150k -33 48 20 151 10 51 1153400"
        anonymous = "Narooma 106.9 HPON M OD 100 -36 11 44 150 11 11 1170206"
        with patch("station_ingest.countries.au.read_pages", return_value=[f"{named}\n{named}\n{anonymous}"]):
            [(row, page)] = station_rows({"content": "JVBERg=="})
        self.assertEqual((row["call"], row["mhz"], row["power"], page), ("2MMM", "104.9", "150k", 1))

    def test_ised_workbook_examples_and_exclusions(self):
        for call, pi in (("CJZZ-FM", 0xCC03), ("CKA-FM", 0xCC04), ("CKZZ-FM", 0xCEC3),
                         ("VOAR-FM", 0xCEC4), ("VOCM-FM", 0xCEC5)):
            self.assertEqual(callsign_pi(call), pi)
        for call in ("CBLA-FM", "VF584", "CJZZ-FM-1", "CJZZ-AM"):
            self.assertIsNone(callsign_pi(call))

    def test_canadian_match_rejects_am_hd2_and_wrong_frequency(self):
        programme = "ca-programme-ckto-fm"
        stations = [
            {"stationuuid": str(index), "name": label}
            for index, label in enumerate(("100.9 The Wave CKTO-FM", "CKTO-AM", "CKTO-FM HD2",
                                           "101.9 CKTO-FM"))
        ]
        matches = labelled_fm_candidates(stations, {programme: {100_900_000}})
        self.assertEqual(set(matches[programme]), {"0"})
