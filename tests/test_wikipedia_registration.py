import unittest

from station_ingest.cli import IMPORTERS, ROOT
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


if __name__ == "__main__":
    unittest.main()
