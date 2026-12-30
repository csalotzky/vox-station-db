import unittest

from station_ingest.countries.gb import csv_rows, ecc_for, erp_watts, hex_code


class OfcomTests(unittest.TestCase):
    def test_erp_uses_kilowatts_and_preserves_fractional_watts(self):
        self.assertEqual(erp_watts("0.025,000"), 25)
        self.assertEqual(erp_watts("124.999,996"), 124999.996)
        self.assertIsNone(erp_watts(""))

    def test_csv_ignores_repeated_azimuth_headers(self):
        source = {"content": "Site,Lat,0,0,Long,\nSite A,52.1,,,0.2,\n", "url": "https://example.test"}
        self.assertEqual(csv_rows(source, {"Site", "Lat", "Long"}),
                         [(2, {"Site": "Site A", "Lat": "52.1", "Long": "0.2"})])

    def test_service_id_width_and_country_digit(self):
        self.assertEqual(ecc_for(hex_code("C221", 4)), 0xE1)
        self.assertIsNone(ecc_for(hex_code("A221", 4)))
        self.assertIsNone(hex_code("E1C79E5E", 4))
        self.assertEqual(hex_code("E1C79E5E", 8), 0xE1C79E5E)
