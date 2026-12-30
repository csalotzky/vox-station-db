import unittest

from station_ingest.wikipedia.fill import Official, decide, distance_km, match_by_frequency_and_pi, match_official
from station_ingest.wikipedia.rows import CandidateRow
from station_ingest.wikipedia.tables import PageInfo


PAGE = PageInfo("de", "Sender Test", 1, 2, None, 50.0, 6.0)


def candidate(**kwargs):
    values = dict(page=PAGE, table_index=0, row_index=0, locator="x", kind="fm", status="active", site_name="Test",
                  site_lat=50.0, site_lon=6.0, programme_name="Radio A", frequency_hz=98_500_000)
    values.update(kwargs)
    return CandidateRow(**values)


def official(identifier="o1", **kwargs):
    values = dict(transmission_id=identifier, frequency_hz=98_500_000, latitude_deg=50.01, longitude_deg=6.01)
    values.update(kwargs)
    return Official(**values)


class MatchTests(unittest.TestCase):
    def test_distance_is_about_right(self):
        self.assertAlmostEqual(distance_km(50.0, 6.0, 50.0, 7.0), 71.5, delta=1)

    def test_same_frequency_and_site_within_two_kilometres_match(self):
        found, reason = match_official(candidate(), [official()])
        self.assertEqual((found.transmission_id, reason), ("o1", "matched"))

    def test_far_away_or_other_frequency_does_not_match(self):
        self.assertEqual(match_official(candidate(), [official(latitude_deg=50.1)])[1], "no_match")
        self.assertEqual(match_official(candidate(), [official(frequency_hz=99_500_000)])[1], "no_match")

    def test_pi_must_agree_when_both_have_one(self):
        self.assertEqual(match_official(candidate(pi="6311"), [official(pi=0x6312)])[1], "no_match")
        self.assertEqual(match_official(candidate(pi="6311"), [official(pi=0x6311)])[1], "matched")
        self.assertEqual(match_official(candidate(pi="6311"), [official(pi=None)])[1], "matched")

    def test_names_are_used_only_without_coordinates(self):
        plain = candidate(site_lat=None, site_lon=None, site_name="Wavre")
        self.assertEqual(match_official(plain, [official(latitude_deg=None, longitude_deg=None, site_name="WAVRE")])[1],
                         "matched")
        self.assertEqual(match_official(plain, [official(latitude_deg=None, longitude_deg=None, site_name="Liège")])[1],
                         "no_match")

    def test_programme_names_are_not_part_of_the_match(self):
        self.assertEqual(match_official(candidate(programme_name="Totally Different"), [official()])[1], "matched")

    def test_several_matches_are_not_merged(self):
        self.assertEqual(match_official(candidate(), [official("o1"), official("o2")]), (None, "several_matches"))


class DecisionTests(unittest.TestCase):
    def test_fill_rows_matches_by_frequency_and_pi_and_adds_what_is_missing(self):
        row = candidate(pi="6311")
        at_site = official(pi=0x6311, latitude_deg=None, longitude_deg=None)  # no site coordinates needed
        self.assertEqual(match_by_frequency_and_pi(row, [at_site])[1], "matched")
        enriched = decide("fill_rows", candidate(pi="6311", erp_w=900.0), [at_site])
        self.assertEqual((enriched.action, enriched.official.transmission_id), ("add_fields", "o1"))
        self.assertEqual(enriched.fields, {"erp_w": 900.0, "latitude_deg": 50.0, "longitude_deg": 6.0})
        self.assertEqual(decide("fill_rows", row, []).action, "add_row")
        self.assertEqual(decide("fill_rows", row, []).reason, "no_match")
        other = decide("fill_rows", row, [official(pi=0x6312)])
        self.assertEqual((other.action, other.reason), ("add_row", "other_pi"))
        without_pi = decide("fill_rows", row, [official(pi=None)])
        self.assertEqual((without_pi.action, without_pi.reason), ("add_row", "other_pi"))
        several = decide("fill_rows", row, [official("a", pi=0x6311), official("b", pi=0x6311)])
        self.assertEqual((several.action, several.reason), ("unmatched", "several_matches"))

    def test_fill_rows_never_uses_a_row_without_pi(self):
        decision = decide("fill_rows", candidate(), [official(pi=0x6311)])
        self.assertEqual((decision.action, decision.reason), ("unmatched", "no_pi"))
        self.assertEqual(decide("fill_rows", candidate(), []).action, "unmatched")

    def test_fill_fields_never_adds_a_transmission(self):
        self.assertEqual(decide("fill_fields", candidate(erp_w=1000.0), []).action, "unmatched")

    def test_fill_fields_supplies_only_missing_fields_and_reports_disagreements(self):
        decision = decide("fill_fields", candidate(erp_w=1000.0, polarization="vertical", antenna_height_agl_m=40.0),
                          [official(erp_w=900.0, antenna_height_agl_m=None)])
        self.assertEqual(decision.action, "add_fields")
        self.assertEqual(decision.fields["polarization"], "vertical")
        self.assertEqual(decision.fields["antenna_height_agl_m"], 40.0)
        self.assertNotIn("erp_w", decision.fields)
        self.assertEqual(decision.disagreements, {"erp_w": (900.0, 1000.0)})

    def test_an_official_value_is_never_replaced(self):
        decision = decide("fill_fields", candidate(erp_w=1000.0), [official(erp_w=900.0)])
        self.assertEqual((decision.action, decision.fields), ("nothing", {}))

    def test_pi_is_filled_only_on_request_and_never_from_a_pattern(self):
        fill = decide("fill_fields", candidate(pi="9619"), [official()], fill_pi=True)
        self.assertEqual((fill.action, fill.fields), ("add_fields", {"pi": 0x9619}))
        self.assertEqual(decide("fill_fields", candidate(pi="9619"), [official()]).action, "nothing")
        self.assertEqual(decide("fill_fields", candidate(pi=None, pi_pattern="9v19"), [official()], fill_pi=True).action,
                         "nothing")
        kept = decide("fill_fields", candidate(pi="9619"), [official(pi=0x9619)], fill_pi=True)
        self.assertEqual(kept.action, "nothing")

    def test_other_roles_are_rejected(self):
        with self.assertRaises(ValueError):
            decide("primary", candidate(), [])


if __name__ == "__main__":
    unittest.main()
