import json
import unittest

from station_ingest.cli import IMPORTERS, ROOT
from station_ingest.wikipedia.config import load_country, parse_country
from station_ingest.wikipedia.importer import Build, WikipediaImporter
from station_ingest.wikipedia.report import Report


class WikipediaRegistrationTests(unittest.TestCase):
    def test_belgium_uses_the_wikipedia_importer_and_the_other_countries_stay(self):
        self.assertEqual(set(IMPORTERS), {"HU", "AT", "AU", "CA", "TH", "CZ", "LT", "FI", "IE", "CH", "US", "FR", "DE", "EE", "DK", "GB", "TR", "ES", "RU", "BE", "IT", "LU", "LV", "NL", "PL", "RS", "SI"})
        importer = IMPORTERS["BE"](ROOT)
        self.assertIsInstance(importer, WikipediaImporter)
        self.assertEqual(importer.country_code, "BE")
        self.assertEqual(importer.country.role, "primary")
        self.assertEqual(importer.snapshot_path.name, "wikipedia-be.json")
        self.assertNotIsInstance(IMPORTERS["AT"](ROOT), WikipediaImporter)

    def test_stream_matching_is_a_country_option(self):
        self.assertTrue(IMPORTERS["BE"](ROOT).uses_radio_browser)
        self.assertTrue(IMPORTERS["SI"](ROOT).uses_radio_browser)
        self.assertIsNone(parse_country({"country_code": "SI", "role": "primary", "categories": []}).streams)
        relaxed = load_country(ROOT / "sources/wikipedia/countries/BE.json").streams["relaxed_name"]
        self.assertEqual(set(relaxed), {"generic_words", "state_names"})
        value = {"country_code": "BE", "role": "primary", "categories": [], "streams": {"relaxed_name": {}}}
        with self.assertRaises(ValueError):
            parse_country(value)
        value["streams"] = {"alias": {}}
        with self.assertRaises(ValueError):
            parse_country(value)


    def test_a_row_takes_the_ecc_of_its_pi_country_from_the_site_country_or_a_listed_neighbour(self):
        country = load_country(ROOT / "sources/wikipedia/countries/IT.json")
        build = Build(None, country, Report("IT"))
        self.assertEqual(build.ecc_for(0x5201), 0xE0)  # Italian PI on an Italian site
        self.assertEqual(build.ecc_for(0xA203), 0xE0)  # Austrian PI on an Italian site (Gossensass)
        self.assertEqual(build.ecc_for(0x4001), 0xE1)  # Swiss
        self.assertEqual(build.ecc_for(0x9201), 0xE4)  # Slovenian
        self.assertIsNone(build.ecc_for(0x8201))       # not a neighbour: no guess
        self.assertEqual(build.ecc_entry(0xA203)["country"], "Austria")

    def test_a_neighbour_cannot_use_a_digit_of_the_countrys_own_ecc(self):
        value = json.loads((ROOT / "sources/wikipedia/countries/IT.json").read_text(encoding="utf-8"))
        value["neighbours"][0]["pi_prefix"] = "5"
        with self.assertRaisesRegex(ValueError, "own ecc"):
            parse_country(value)
        value = json.loads((ROOT / "sources/wikipedia/countries/IT.json").read_text(encoding="utf-8"))
        del value["ecc"]
        with self.assertRaisesRegex(ValueError, "neighbours"):
            parse_country(value)


if __name__ == "__main__":
    unittest.main()
