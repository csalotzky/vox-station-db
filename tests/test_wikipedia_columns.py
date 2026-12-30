import copy
import json
from pathlib import Path
import re
import unittest

from station_ingest.wikipedia.columns import duplicate_keys, map_columns, normalize_header
from station_ingest.wikipedia.config import load_language, parse_country, parse_language
from station_ingest.wikipedia.tables import PageInfo, parse_tables


ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ROOT / "sources/wikipedia/languages"
PAGE = PageInfo("de", "Sender Beispiel", revid=1)


def mapping(language, *headers):
    cells = "".join(f"<th>{header}</th>" for header in headers)
    table = parse_tables(f"<table><tr>{cells}</tr><tr>{'<td>x</td>' * len(headers)}</tr></table>", PAGE)[0]
    return map_columns(table, language)


class DictionaryTests(unittest.TestCase):
    def test_no_normalized_key_appears_under_two_fields(self):
        for path in sorted(LANGUAGES.glob("*.json")):
            with self.subTest(language=path.stem):
                self.assertEqual(duplicate_keys(load_language(path)), {})

    def test_every_language_file_loads_and_names_its_own_code(self):
        for path in sorted(LANGUAGES.glob("*.json")):
            self.assertEqual(load_language(path).language, path.stem)

    def test_normalize_header_takes_the_unit_out_of_brackets(self):
        self.assertEqual(normalize_header("Frequenz (MHz)"), ("frequenz", "MHz"))
        self.assertEqual(normalize_header("ERP [kW]"), ("erp", "kW"))
        self.assertEqual(normalize_header("ERP (in kW)"), ("erp", "kW"))
        self.assertEqual(normalize_header("RDS-PI"), ("rds pi", None))
        self.assertEqual(normalize_header("Polarisation horizontal (H)/vertikal (V)"), ("polarisation horizontal vertikal", None))
        self.assertEqual(normalize_header("ERP > kW"), ("erp kw", None))
        self.assertEqual(normalize_header("Antennen- diagramm"), ("antennen diagramm", None))


class RealHeaderTests(unittest.TestCase):
    """Header rows copied from the real articles sampled on 2026-12-30."""

    def fields(self, language, *headers):
        return [column.field for column in mapping(load_language(LANGUAGES / f"{language}.json"), *headers).columns]

    def test_german_ukw_table_of_belgian_and_slovenian_transmitters(self):
        self.assertEqual(
            self.fields("de", "Frequenz<br>(MHz)", "Programm", "RDS PS", "RDS PI", "Regionalisierung", "ERP<br>(kW)",
                        "Antennendiagramm<br>rund (ND)/gerichtet (D)", "Polarisation<br>horizontal (H)/vertikal (V)"),
            ["frequency_hz", "programme", "rds_ps", "pi", "region", "erp_w", "ignore", "polarization"])

    def test_german_variants(self):
        self.assertEqual(self.fields("de", "Frequenz (in MHz)", "RDS-PS", "RDS-PI", "ERP (in kW)", "Programm"),
                         ["frequency_hz", "rds_ps", "pi", "erp_w", "programme"])
        self.assertEqual(self.fields("de", "Frequenz", "ERP", "Programm"), ["frequency_hz", "erp_w", "programme"])

    def test_monte_serra_table_needs_the_italian_override(self):
        headers = ("Kanal (MHz)", "RDS <(PS)", "RDS (PI)", "Programm", "ERP (kW)")
        self.assertEqual(self.fields("de", *headers)[0], "ignore")  # the unit is dropped, so it is the word Kanal
        country = parse_country(json.loads((ROOT / "sources/wikipedia/countries/IT.json").read_text(encoding="utf-8")))
        override = country.overrides["de:Sendeanlage Monte Serra"]["table_5"]["columns"]
        cells = "".join(f"<th>{header}</th>" for header in headers)
        table = parse_tables(f"<table><tr>{cells}</tr><tr>{'<td>x</td>' * len(headers)}</tr></table>", PAGE)[0]
        result = map_columns(table, load_language(LANGUAGES / "de.json"), override)
        self.assertEqual([column.field for column in result.columns], ["frequency_hz", "rds_ps", "pi", "programme", "erp_w"])

    def test_polish_transmitter_tables(self):
        """Header rows copied from the real pl articles RTCN Chwaszczyno, Łosice, Krynice and Chełmiec (2026-12-30)."""
        self.assertEqual(
            self.fields("pl", "LP", "Program", "Właściciel", "Częstotliwość", "Kanał", "Moc nadajnika", "Polaryzacja"),
            ["ignore", "programme", "ignore", "frequency_hz", "ignore", "erp_w", "polarization"])
        self.assertEqual(
            self.fields("pl", "Lp.", "Program", "Właściciel", "Częstotliwość", "Kanał", "Moc transmisji ERP", "Okres nadawania"),
            ["ignore", "programme", "ignore", "frequency_hz", "ignore", "erp_w", "ignore"])
        self.assertEqual(
            self.fields("pl", "Nazwa multipleksu", "Częstotliwość (MHz)", "Kanał", "Moc (kW)", "Polaryzacja", "Data wyłączenia nadajnika"),
            ["ensemble", "frequency_hz", "ignore", "erp_w", "polarization", "end_date"])

    def test_polish_polarization_words(self):
        mapping = load_language(LANGUAGES / "pl.json").polarization
        for text, expected in (("pozioma", "horizontal"), ("Pozioma (H)", "horizontal"), ("pionowa", "vertical"), ("pionowa (V)", "vertical")):
            with self.subTest(text=text):
                self.assertEqual(mapping.get(re.sub(r"[\s.]", "", text.casefold())), expected)

    def test_german_dab_and_tv_headers(self):
        self.assertEqual(self.fields("de", "Block", "Programme / (Datendienste)", "ERP (kW)", "Gleichwellennetz (SFN)"),
                         ["dab_channel", "programme", "erp_w", "ignore"])
        self.assertEqual(self.fields("de", "Kanal", "Frequenz (MHz)", "Programm", "Sendediagramm"),
                         ["ignore", "frequency_hz", "programme", "ignore"])

    def test_french_ukw_table_of_wavre(self):
        self.assertEqual(
            self.fields("fr", "Fréquence (MHz)", "Station", "RDS PS", "RDS PI", "Programme régional", "PAR (kW)",
                        "Directivité", "Polarisation horizontale (H)/verticale (V)"),
            ["frequency_hz", "programme", "rds_ps", "pi", "region", "erp_w", "ignore", "polarization"])

    def test_english_uk_layout(self):
        self.assertEqual(self.fields("en", "Frequency", "kW", "Service"), ["frequency_hz", "erp_w", "programme"])
        self.assertEqual(self.fields("en", "frequency", "block", "kW", "operator"),
                         ["frequency_hz", "dab_channel", "erp_w", "ensemble"])

    def test_extra_columns_stay_unrecognised_not_guessed(self):
        result = mapping(load_language(LANGUAGES / "de.json"), "Frequenz", "Bemerkung zum Lied", "Lieblingsfarbe")
        self.assertEqual([column.field for column in result.columns], ["frequency_hz", "ignore", None])
        self.assertEqual([column.header for column in result.unrecognised], ["Lieblingsfarbe"])


class AmbiguityTests(unittest.TestCase):
    language = load_language(LANGUAGES / "de.json")

    def test_header_with_two_fields_is_flagged_and_mapped_to_nothing(self):
        result = mapping(self.language, "Programme im Multiplex", "Frequenz")
        self.assertEqual([column.field for column in result.columns], [None, "frequency_hz"])
        self.assertEqual(result.flags, ["ambiguous_header:Programme im Multiplex"])
        self.assertEqual(result.columns[0].candidates, ("ensemble", "programme"))

    def test_exact_match_beats_containment(self):
        # "Regional PI" would contain "pi" and "regional" words; the exact entry wins.
        result = mapping(self.language, "Regionales PI", "Frequenz")
        self.assertEqual(result.columns[0].field, "pi_switched")

    def test_two_columns_for_one_field_are_not_used(self):
        result = mapping(self.language, "Frequenz", "Frequenz", "Programm")
        self.assertEqual([column.field for column in result.columns], [None, None, "programme"])
        self.assertEqual(result.flags, ["duplicate_column:frequency_hz"])

    def test_override_assigns_a_column_by_one_based_number(self):
        table = parse_tables("<table><tr><th>Lieblingsfarbe</th><th>X</th></tr><tr><td>1</td><td>2</td></tr></table>", PAGE)[0]
        result = map_columns(table, self.language, {"2": "frequency_hz"})
        self.assertEqual([column.field for column in result.columns], [None, "frequency_hz"])
        self.assertEqual(result.columns[1].method, "override")

    def test_regex_entries_are_used_after_exact_and_before_containment(self):
        language = copy.copy(self.language)
        language.regex_columns = {"frequency_hz": (__import__("re").compile(r"^kanalfrequenz\b"),)}
        self.assertEqual(mapping(language, "Kanalfrequenz in MHz", "Programm").columns[0].field, "frequency_hz")


class ConfigTests(unittest.TestCase):
    def language(self):
        return json.loads((LANGUAGES / "de.json").read_text(encoding="utf-8"))

    def test_unknown_keys_fail(self):
        value = self.language()
        value["colums"] = {}
        with self.assertRaisesRegex(ValueError, "unknown keys"):
            parse_language(value)
        value = self.language()
        value["columns"]["frequenz_hz"] = ["x"]
        with self.assertRaisesRegex(ValueError, "unknown column fields"):
            parse_language(value)

    def test_bad_values_fail(self):
        value = self.language()
        value["polarization"]["x"] = "diagonal"
        with self.assertRaisesRegex(ValueError, "polarization values"):
            parse_language(value)
        value = self.language()
        value["row_former_patterns"] = ["("]
        with self.assertRaisesRegex(ValueError, "invalid regular expression"):
            parse_language(value)
        value = self.language()
        del value["columns"]
        with self.assertRaisesRegex(ValueError, "missing keys"):
            parse_language(value)

    def test_country_config_validation(self):
        good = {"country_code": "BE", "role": "primary", "categories": [
            {"lang": "de", "title": "Kategorie:Sendeanlage in Belgien", "depth": 1}],
            "overrides": {"de:Sender Wavre": {"table_6": {"status": "former", "columns": {"3": "pi"}, "skip": False}}}}
        country = parse_country(good)
        self.assertEqual(country.categories[0].depth, 1)
        for change, message in [
            ({"role": "boss"}, "role"),
            ({"country_code": "Belgium"}, "country_code"),
            ({"extra": 1}, "unknown keys"),
            ({"overrides": {"Sender Wavre": {}}}, "overrides"),
            ({"overrides": {"de:Sender Wavre": {"table_x": {}}}}, "table_3"),
            ({"overrides": {"de:Sender Wavre": {"table_1": {"status": "maybe"}}}}, "status"),
            ({"overrides": {"de:Sender Wavre": {"table_1": {"columns": {"0": "pi"}}}}}, "1-based"),
            ({"categories": [{"lang": "de", "title": "x", "depth": -1}]}, "depth"),
            ({"categories": [{"lang": "de", "title": "x", "exclude_title_patterns": ["("]}]}, "regular expression"),
        ]:
            with self.subTest(change=change):
                with self.assertRaisesRegex(ValueError, message):
                    parse_country({**good, **change})


if __name__ == "__main__":
    unittest.main()
