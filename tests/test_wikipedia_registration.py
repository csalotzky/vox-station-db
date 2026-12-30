import unittest

from station_ingest.cli import IMPORTERS, ROOT
from station_ingest.wikipedia.config import load_country, parse_country
from station_ingest.wikipedia.importer import WikipediaImporter


class WikipediaRegistrationTests(unittest.TestCase):
    def test_belgium_uses_the_wikipedia_importer_and_the_other_countries_stay(self):
        self.assertEqual(set(IMPORTERS), {"HU", "AT", "CZ", "LT", "FI", "IE", "CH", "US", "FR", "DE", "EE", "DK", "BE"})
        importer = IMPORTERS["BE"](ROOT)
        self.assertIsInstance(importer, WikipediaImporter)
        self.assertEqual(importer.country_code, "BE")
        self.assertEqual(importer.country.role, "primary")
        self.assertEqual(importer.snapshot_path.name, "wikipedia-be.json")
        self.assertNotIsInstance(IMPORTERS["AT"](ROOT), WikipediaImporter)

    def test_stream_matching_is_a_country_option(self):
        self.assertTrue(IMPORTERS["BE"](ROOT).uses_radio_browser)
        self.assertFalse(WikipediaImporter(ROOT, "SI").uses_radio_browser)
        relaxed = load_country(ROOT / "sources/wikipedia/countries/BE.json").streams["relaxed_name"]
        self.assertEqual(set(relaxed), {"generic_words", "state_names"})
        value = {"country_code": "BE", "role": "primary", "categories": [], "streams": {"relaxed_name": {}}}
        with self.assertRaises(ValueError):
            parse_country(value)
        value["streams"] = {"alias": {}}
        with self.assertRaises(ValueError):
            parse_country(value)


if __name__ == "__main__":
    unittest.main()
