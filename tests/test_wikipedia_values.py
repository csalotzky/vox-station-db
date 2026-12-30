import unittest

from station_ingest.wikipedia.values import (
    Erp, clean_name, clean_ps, dab_channel, header_unit, is_no_value, parse_eid, parse_erp, parse_frequencies,
    parse_mhz, parse_number, parse_pi, parse_polarization, parse_sid,
)


NO_VALUE = ("k. A.", "n/a", "unbekannt")
POLARIZATION = {"h": "horizontal", "v": "vertical", "h/v": "mixed", "horizontal": "horizontal"}


class FrequencyTests(unittest.TestCase):
    def test_cells(self):
        cases = [
            ("98,5", [98_500_000]),
            ("98.5 MHz", [98_500_000]),
            ("98,5 MHz", [98_500_000]),
            ("98,5 / 101,3", [98_500_000, 101_300_000]),
            ("98,5; 101,3", [98_500_000, 101_300_000]),
            ("98,5\n101,3", [98_500_000, 101_300_000]),
            ("98,5 und 101,3 MHz", [98_500_000, 101_300_000]),
            ("98,5, 101,3", [98_500_000, 101_300_000]),
            ("98,5 98,5", [98_500_000]),
            ("107,95", [107_950_000]),
            ("87,5", [87_500_000]),
            ("100 MHz", [100_000_000]),
            ("98500 kHz", [98_500_000]),
            ("", []),
            ("−", []),
            ("ca. 99,0 MHz (neu)", [99_000_000]),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(parse_frequencies(text), (expected, []))

    def test_out_of_band_and_off_grid_values_are_reported_and_left_out(self):
        values, problems = parse_frequencies("96,1 / 482,000 MHz")
        self.assertEqual(values, [96_100_000])
        self.assertEqual(problems, ["frequency_out_of_range:482.000"])
        self.assertEqual(parse_frequencies("98,55"), ([98_550_000], []))
        self.assertEqual(parse_frequencies("100000 kHz"), ([100_000_000], []))
        self.assertEqual(parse_frequencies("1000 kHz"), ([], ["frequency_out_of_range:1"]))

    def test_sort_value_wins_over_text(self):
        self.assertEqual(parse_frequencies("irgendein Text", sort_value="088.9"), ([88_900_000], []))
        self.assertEqual(parse_frequencies("96,1", sort_value="not a number"), ([96_100_000], []))

    def test_parse_mhz_keeps_other_bands_for_the_classifier(self):
        self.assertEqual([str(value) for value in parse_mhz("482,000 MHz")], ["482.000"])
        self.assertEqual([str(value) for value in parse_mhz("9500 kHz")], ["9.5"])
        # Three-digit kHz values are medium-wave channels; the classifier recognises them by the kHz header unit.
        self.assertEqual(parse_mhz("558 kHz"), [])

    def test_header_unit(self):
        for header, unit in [("Frequenz (MHz)", "MHz"), ("Frequenz [kHz]", "kHz"), ("ERP (in kW)", "kW"), ("ERP in W", "W"),
                             ("ERP", None), ("Polarisation horizontal (H)/vertikal (V)", None), ("Antennendiagramm (ND)", None)]:
            with self.subTest(header=header):
                self.assertEqual(header_unit(header), unit)


class PiTests(unittest.TestCase):
    def pi(self, text):
        tokens, problems = parse_pi(text, ("regional", "switched"))
        return [(token.value, token.kind, token.role) for token in tokens], problems

    def test_cells(self):
        cases = [
            ("D3A1", [("D3A1", "exact", None)], []),
            ("d3a1", [("D3A1", "exact", None)], []),
            ("D3A1; D3A2", [("D3A1", "exact", None), ("D3A2", "exact", None)], []),
            ("D3A1 / D3A2", [("D3A1", "exact", None), ("D3A2", "exact", None)], []),
            ("D511 (regional), D311", [("D511", "exact", "switched"), ("D311", "exact", None)], []),
            ("D3xx", [("D3xx", "pattern", None)], []),
            ("A9v3FF", [("A9v3FF", "pattern", None)], []),
            ("9V75", [("9v75", "pattern", None)], []),
            ("0000", [], ["pi_zero"]),
            ("dead", [], ["pi_not_a_code:dead"]),
            ("−", [], []),
            ("", [], []),
            ("12345", [], []),
            ("[a]", [], []),
        ]
        for text, tokens, problems in cases:
            with self.subTest(text=text):
                self.assertEqual(self.pi(text), (tokens, problems))

    def test_pi_is_never_taken_from_a_word_inside_text(self):
        self.assertEqual(self.pi("siehe Seite")[0], [])


class ErpTests(unittest.TestCase):
    def test_cells(self):
        cases = [
            ("0,5", "kW", 500.0, None),
            ("0,5 kW", "kW", 500.0, None),
            ("500 W", "kW", 500.0, None),
            ("500", "W", 500.0, None),
            ("25", "kW", 25000.0, None),
            ("30 dBW", "kW", 1000.0, None),
            ("1,5 MW", "kW", 1_500_000.0, None),
            ("5 mW", "kW", 0.005, None),
            ("<0,1", "kW", 100.0, "<"),
            ("< 0,1 kW", "kW", 100.0, "<"),
            ("~5", "kW", 5000.0, "~"),
            ("ca. 5", "kW", 5000.0, "~"),
            ("4†", "kW", 4000.0, None),
            ("k. A.", "kW", None, None),
            ("?", "kW", None, None),
            ("-", "kW", None, None),
            ("", "kW", None, None),
        ]
        for text, unit, watts, qualifier in cases:
            with self.subTest(text=text, unit=unit):
                self.assertEqual(parse_erp(text, unit, NO_VALUE), (Erp(watts, qualifier), None))

    def test_two_numbers_are_ambiguous(self):
        self.assertEqual(parse_erp("5 / 10 kW"), (Erp(None), "erp_ambiguous"))
        self.assertEqual(parse_erp("viel"), (Erp(None), "erp_unparsed"))


class SmallValueTests(unittest.TestCase):
    def test_no_value_tokens(self):
        for text in ["", " ", "-", "–", "—", "−", "?", "k. A.", "k.A.", "K.A.", "n/a", "—N/a", "unbekannt"]:
            with self.subTest(text=text):
                self.assertTrue(is_no_value(text, NO_VALUE))
        for text in ["0", "H", "bis 2019", "kA2"]:
            with self.subTest(text=text):
                self.assertFalse(is_no_value(text, NO_VALUE))

    def test_polarization(self):
        for text, expected in [("H", "horizontal"), ("v", "vertical"), ("H/V", "mixed"), ("h / v", "mixed"), ("−", None)]:
            with self.subTest(text=text):
                self.assertEqual(parse_polarization(text, POLARIZATION, NO_VALUE), (expected, None))
        self.assertEqual(parse_polarization("schräg", POLARIZATION), (None, "polarization_unknown:schräg"))

    def test_numbers(self):
        self.assertEqual(parse_number("45,5 m"), (45.5, None))
        self.assertEqual(parse_number("k. A.", NO_VALUE), (None, None))
        self.assertEqual(parse_number("45 / 60"), (None, "number_ambiguous"))

    def test_names_and_ps(self):
        self.assertEqual(clean_name("Radio 1 (PS: R1)"), "Radio 1")
        self.assertEqual(clean_name("Radio  1"), "Radio 1")
        self.assertEqual(clean_ps("__BRF1__"), "BRF1")
        self.assertEqual(clean_ps("La_1ere_"), "La 1ere")

    def test_sid_accepts_only_hex_in_a_sid_cell(self):
        self.assertEqual(parse_sid("D3A1"), (0xD3A1, "audio", None))
        self.assertEqual(parse_sid("0xD3A1"), (0xD3A1, "audio", None))
        self.assertEqual(parse_sid("00010001"), (0x10001, "data", None))
        self.assertEqual(parse_sid("0000"), (None, None, "sid_zero"))
        self.assertEqual(parse_sid("D3A1 D3A2"), (None, None, "sid_ambiguous"))
        self.assertEqual(parse_sid("Antenne"), (None, None, "sid_unparsed"))
        self.assertEqual(parse_sid("0000ABCD"), (None, None, "sid_data_too_small"))

    def test_eid_and_dab_channel(self):
        self.assertEqual(parse_eid("C1A5"), (0xC1A5, None))
        self.assertEqual(parse_eid("BEL20001"), (None, "eid_unparsed"))
        for text, channel in [("11D", "11D"), ("6D Bxl-BW 2 (BELCF002)", "6D"), ("Ostbelgien 8A", "8A"), ("D3", "D3"),
                              ("14A", None), ("Kanal 21", None), ("5C / DR Deutschland", "5C")]:
            with self.subTest(text=text):
                self.assertEqual(dab_channel(text), channel)


if __name__ == "__main__":
    unittest.main()
