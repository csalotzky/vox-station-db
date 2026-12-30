import unittest
from types import SimpleNamespace
from station_ingest.countries.es import FrequencyLists, SpainImporter, list_rows
from station_ingest.wikipedia.tables import PageInfo


class SpanishFrequencyTests(unittest.TestCase):
    def setUp(self):
        title = "Example FM (España)"
        self.record = SimpleNamespace(title=title, info=PageInfo("es", title), permalink="https://example.test/wiki")

    def test_explicit_pi_uses_fm_list_and_keeps_scope(self):
        listing = FrequencyLists()
        listing.feed("""
            <p>Indicativo RDS: Example. Código PI RDS: "E237" (General)</p>
            <h2>Frecuencias</h2><h3>Andalucía</h3>
            <ul><li><a>Granada</a>: 92,8 FM<sup>[1]</sup></li></ul>
            <h3>Canarias</h3><ul><li>Arrecife: 96.1 FM</li></ul>
            <h3>Andorra</h3><ul><li>Andorra la Vella: 88.1 FM</li></ul>
            <h2>Historia</h2><li>Madrid: 100.1 FM</li>
        """)
        rows = list_rows(self.record, listing)
        self.assertEqual([(r.programme_name, r.site_name, r.frequency_hz, r.pi) for r in rows],
                         [("Example FM", "Granada", 92_800_000, "E237")])

    def test_frequency_annex_uses_its_linked_programme(self):
        listing = FrequencyLists()
        listing.feed("<h2>Aragón</h2><li>Zaragoza: 93.5 FM</li>")
        self.assertEqual(list_rows(self.record, listing), [])
        programme = SimpleNamespace(permalink="https://example.test/programme")
        rows = list_rows(self.record, listing, ("Example", "E235", programme))
        self.assertEqual(rows[0].pi, "E235")
        self.assertIs(rows[0].pi_source, programme)

    def test_national_networks_match_the_national_programme(self):
        programmes = {"dial": {"name": "Cadena Dial"}, "los-40": {"name": "Los 40"},
                      "local": {"name": "Los 40 Sevilla"}}
        self.assertEqual(SpainImporter.national_stream_ids(programmes), {"dial", "los-40"})
