import unittest

from station_ingest.pi_patterns import pi_alternatives


class PiPatternTests(unittest.TestCase):
    def test_pattern_gives_two_pis_for_the_cross_checked_transmitters(self):
        self.assertEqual(pi_alternatives("A4v3FF"), (("A4FF", False), ("A3FF", False)))
        self.assertEqual(pi_alternatives("A7v3FF"), (("A7FF", False), ("A3FF", False)))
        self.assertEqual(pi_alternatives("A4vC47"), (("A447", False), ("AC47", False)))
        self.assertEqual(pi_alternatives("AAv3E0"), (("AAE0", False), ("A3E0", False)))

    def test_equal_alternatives_give_one_code(self):
        self.assertEqual(pi_alternatives("A3v3FF"), (("A3FF", False),))

    def test_exact_zero_and_empty_values_are_unchanged(self):
        self.assertEqual(pi_alternatives("a203"), (("A203", True),))
        self.assertEqual(pi_alternatives("0000"), ())
        self.assertEqual(pi_alternatives(""), ())
        self.assertEqual(pi_alternatives(None), ())

    def test_other_shapes_stay_without_a_code(self):
        for text in ("A9v3F", "A9vv3FF", "A9x3FF", "A9v3FFF", "A9V3GG", "A9*3FF", "A9", "2A3C/ 233C"):
            self.assertEqual(pi_alternatives(text), (), text)
        self.assertEqual(pi_alternatives("29v3FF", "A"), ())

    def test_prefix_restricts_the_first_digit_and_none_allows_any(self):
        self.assertEqual(pi_alternatives("D3v2AB", "D"), (("D3AB", False), ("D2AB", False)))
        self.assertEqual(pi_alternatives("D3v2AB", "A"), ())
        self.assertEqual(pi_alternatives("D3v2AB"), (("D3AB", False), ("D2AB", False)))


if __name__ == "__main__":
    unittest.main()
