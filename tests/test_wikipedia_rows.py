from datetime import date
from pathlib import Path
import unittest

from station_ingest.wikipedia.config import load_language, parse_country
from station_ingest.wikipedia.rows import align, extract_page
from station_ingest.wikipedia.tables import PageInfo


ROOT = Path(__file__).resolve().parents[1]
DE = load_language(ROOT / "sources/wikipedia/languages/de.json")
FR = load_language(ROOT / "sources/wikipedia/languages/fr.json")
PAGE = PageInfo("de", "Sender Beispiel", pageid=1, revid=99, wikidata_qid="Q42", lat=50.5, lon=6.25)
UKW_HEADER = ["Frequenz<br>(MHz)", "Programm", "RDS PS", "RDS PI", "Regionalisierung", "ERP<br>(kW)", "Antennendiagramm", "Polarisation"]
AS_OF = date(2026, 12, 30)


def table(headers, rows, caption=""):
    head = "".join(f"<th>{header}</th>" for header in headers)
    body = "".join("<tr>" + "".join(cell if cell.startswith("<t") else f"<td>{cell}</td>" for cell in row) + "</tr>"
                   for row in rows)
    return f"<table><caption>{caption}</caption><tr>{head}</tr>{body}</table>"


def page_html(*tables, heading="Frequenzen und Programme", sub="Analoger Hörfunk (UKW)"):
    return f"<h2>{heading}</h2><h3>{sub}</h3>" + "".join(tables)


def run(html, language=DE, country=None, page=PAGE):
    return extract_page(page, html, language, country, AS_OF)


def ukw(*rows, **kwargs):
    return run(page_html(table(UKW_HEADER, [list(row) + [""] * (8 - len(row)) for row in rows]), **kwargs))


class AlignTests(unittest.TestCase):
    def test_pairing_modes(self):
        self.assertEqual(align({"f": ([1], False), "p": ([2], False)}), ("explicit", [{"f": 0, "p": 0}]))
        self.assertEqual(align({"f": ([1], False), "p": ([], False)}), ("explicit", [{"f": 0, "p": None}]))
        self.assertEqual(align({"f": ([1, 2], False), "p": ([3], False)}),
                         ("broadcast", [{"p": 0, "f": 0}, {"p": 0, "f": 1}]))
        self.assertEqual(align({"f": ([1, 2], False), "p": ([3, 4], False), "n": ([5], False)})[0], "zip")
        self.assertEqual(align({"f": ([1, 2], False), "p": ([3, 4, 5], False)}), ("ambiguous", []))

    def test_an_inherited_list_is_never_zipped(self):
        self.assertEqual(align({"f": ([1, 2], False), "p": ([3, 4], True)}), ("ambiguous", []))
        self.assertEqual(align({"f": ([1], False), "p": ([3, 4], True)})[0], "broadcast")


class FmRowTests(unittest.TestCase):
    def test_plain_row_fields_raw_values_and_locators(self):
        result = ukw(["98,5", '<a href="/wiki/Bayern_1" title="Bayern 1">Bayern 1</a>', "BAYERN_1", "D311", "Franken",
                      "25", "ND", "H/V"])
        self.assertEqual(len(result.candidates), 1)
        row = result.candidates[0]
        self.assertEqual((row.frequency_hz, row.pi, row.pi_role, row.rds_ps, row.programme_name, row.region),
                         (98_500_000, "D311", "unknown", "BAYERN 1", "Bayern 1", "Franken"))
        self.assertEqual((row.erp_w, row.erp_max_w, row.polarization, row.status, row.pairing),
                         (25_000.0, None, "mixed", "active", "explicit"))
        self.assertEqual((row.site_name, row.site_lat, row.site_lon, row.wikidata_qid), ("Beispiel", 50.5, 6.25, "Q42"))
        self.assertEqual(row.programme_link_title, "Bayern 1")
        self.assertEqual(row.raw["pi"], "D311")
        self.assertEqual(row.raw["frequency_hz"], "98,5")
        self.assertEqual(row.locators["pi"],
                         "Frequenzen und Programme > Analoger Hörfunk (UKW) / table 1 / row 2 / column RDS PI")
        self.assertEqual(row.page.permalink, "https://de.wikipedia.org/w/index.php?title=Sender_Beispiel&oldid=99")
        report = result.tables[0]
        self.assertEqual((report.kind, report.accepted, report.rows, report.candidates), ("fm", True, 1, 1))

    def test_row_with_frequency_and_programme_but_no_pi_is_kept(self):
        row = ukw(["96,7", "Joe FM", "", "−", "Flandern", "2", "D", "V"]).candidates[0]
        self.assertEqual((row.pi, row.pi_role, row.rds_ps, row.region, row.polarization), (None, None, None, "Flandern", "vertical"))

    def test_missing_erp_and_unit_variants(self):
        rows = ukw(["96,1", "A", "", "6351", "", "k. A.", "", ""], ["97,3", "B", "", "6352", "", "500 W", "", ""],
                   ["98,5", "C", "", "6353", "", "<0,1", "", "?"]).candidates
        self.assertEqual([row.erp_w for row in rows], [None, 500.0, 100.0])
        self.assertEqual(rows[2].erp_qualifier, "<")
        self.assertIsNone(rows[2].polarization)

    def test_two_pis_with_regional_marker_become_main_and_switched(self):
        rows = ukw(["88,9", "Bayern 1", "B1_Fran_<br>BAYERN_1", "D511 (regional),<br>D311", "Franken", "25", "ND", "H"]).candidates
        self.assertEqual([(row.pi, row.pi_role, row.rds_ps, row.pairing) for row in rows],
                         [("D511", "switched", "B1 Fran", "broadcast"), ("D311", "main", "BAYERN 1", "broadcast")])
        self.assertEqual({row.frequency_hz for row in rows}, {88_900_000})

    def test_two_pis_without_marker_are_unknown_role(self):
        rows = ukw(["88,9", "Bayern 1", "", "D3A1; D3A2", "", "", "", ""]).candidates
        self.assertEqual([(row.pi, row.pi_role) for row in rows], [("D3A1", "unknown"), ("D3A2", "unknown")])

    def test_equal_counts_are_zipped(self):
        rows = ukw(["98,5 / 101,3", "Radio X", "", "D3A1; D3A2", "", "", "", ""]).candidates
        self.assertEqual([(row.frequency_hz, row.pi, row.pairing) for row in rows],
                         [(98_500_000, "D3A1", "zip"), (101_300_000, "D3A2", "zip")])

    def test_one_pi_for_several_frequencies_is_broadcast(self):
        rows = ukw(["98,5 / 101,3", "Radio X", "", "D3A1", "", "", "", ""]).candidates
        self.assertEqual([(row.frequency_hz, row.pi, row.pairing) for row in rows],
                         [(98_500_000, "D3A1", "broadcast"), (101_300_000, "D3A1", "broadcast")])

    def test_unequal_counts_are_quarantined_without_a_pi(self):
        result = ukw(["98,5 / 101,3 / 103,0", "Radio X", "", "D3A1; D3A2", "", "", "", ""])
        self.assertEqual(result.candidates, [])
        (row,) = result.quarantine
        self.assertTrue(row.quarantined)
        self.assertEqual((row.pi, row.frequency_hz, row.pairing), (None, None, "ambiguous"))
        self.assertEqual(row.frequencies_hz, [98_500_000, 101_300_000, 103_000_000])
        self.assertIn("pairing_ambiguous", row.flags)
        self.assertEqual(result.tables[0].quarantined, 1)

    def test_wildcard_pi_is_a_pattern_not_a_code(self):
        rows = ukw(["98,5", "Radio X", "", "A9v3FF", "", "", "", ""], ["99,5", "Radio Y", "", "D3xx", "", "", "", ""]).candidates
        self.assertEqual([(row.pi, row.pi_pattern) for row in rows], [(None, "A9v3FF"), (None, "D3xx")])

    def test_invalid_pi_is_dropped_and_flagged(self):
        row = ukw(["98,5", "Radio X", "", "0000", "", "", "", ""]).candidates[0]
        self.assertIsNone(row.pi)
        self.assertIn("pi_zero", row.flags)

    def test_pi_in_the_programme_name_is_never_used(self):
        row = ukw(["98,5", "Radio D3A1", "", "", "", "", "", ""]).candidates[0]
        self.assertIsNone(row.pi)

    def test_rowspan_pi_is_one_shared_value_for_every_row(self):
        html = page_html("<table><tr><th>Frequenz</th><th>Programm</th><th>RDS PI</th></tr>"
                         '<tr><td>98,5</td><td>Radio X</td><td rowspan="2">D3A1</td></tr>'
                         "<tr><td>99,5</td><td>Radio Y</td></tr></table>")
        rows = run(html).candidates
        self.assertEqual([(row.frequency_hz, row.programme_name, row.pi) for row in rows],
                         [(98_500_000, "Radio X", "D3A1"), (99_500_000, "Radio Y", "D3A1")])

    def test_inherited_cell_with_two_pis_does_not_zip_with_two_frequencies(self):
        html = page_html(table(["Frequenz", "Programm", "RDS PI"], [
            ["98,5 / 99,5", "Radio X", '<td rowspan="2">D3A1; D3A2</td>'],
            ["100,5", "Radio Y"],
        ]))
        result = run(html)
        self.assertEqual([(row.frequency_hz, row.pi) for row in result.candidates],
                         [(100_500_000, "D3A1"), (100_500_000, "D3A2")])
        self.assertEqual([row.frequencies_hz for row in result.quarantine], [[98_500_000, 99_500_000]])

    def test_two_programmes_split_only_when_each_has_a_link(self):
        linked = ('<a href="/wiki/A" title="Prog A">Prog A</a><br><a href="/wiki/B" title="Prog B">Prog B</a>')
        rows = ukw(["98,5", linked, "", "", "", "", "", ""]).candidates
        self.assertEqual([(row.programme_name, row.programme_link_title) for row in rows],
                         [("Prog A", "Prog A"), ("Prog B", "Prog B")])
        result = ukw(["98,5", "Prog A<br>Prog B", "", "", "", "", "", ""])
        self.assertEqual(result.candidates, [])
        self.assertIn("programme_multiline", result.quarantine[0].flags)

    def test_programme_text_is_cleaned(self):
        row = ukw(["98,5", "Radio  X (PS: RX)<sup class=\"reference\">[1]</sup>", "", "", "", "", "", ""]).candidates[0]
        self.assertEqual(row.programme_name, "Radio X")

    def test_unparsable_rows_are_counted_not_imported(self):
        result = ukw(["", "Radio X", "", "D3A1", "", "", "", ""], ["98,5", "", "", "D3A1", "", "", "", ""],
                     ["482,000", "TV", "", "", "", "", "", ""], ["99,5", "Radio Z", "", "", "", "", "", ""],
                     ["100,5", "Radio W", "", "", "", "", "", ""], ["101,5", "Radio V", "", "", "", "", "", ""])
        self.assertEqual([row.programme_name for row in result.candidates], ["Radio Z", "Radio W", "Radio V"])
        self.assertEqual(dict(result.tables[0].skipped), {"no_frequency": 2, "no_programme": 1})
        flagged = ukw(["98,5 / 482,000", "X", "", "", "", "", "", ""]).candidates[0]
        self.assertIn("frequency_out_of_range:482.000", flagged.flags)

    def test_erp_max_comes_only_from_a_max_column(self):
        html = page_html(table(["Frequenz", "Programm", "ERP max (kW)", "ERP (kW)"], [["98,5", "Radio X", "50", "10"]]))
        row = run(html).candidates[0]
        self.assertEqual((row.erp_w, row.erp_max_w), (10_000.0, 50_000.0))

    def test_frequency_unit_in_cell_and_column_order_of_egem(self):
        html = page_html(table(["Frequenz<sup class=\"reference\">[3]</sup><br>(MHz)", "ERP<br>(kW)", "Programm"],
                               [["90,4 MHz", "50", "VRT Klara"], ["94,0 MHz", "6,3", "TOPradio"]]))
        rows = run(html).candidates
        self.assertEqual([(row.frequency_hz, row.erp_w, row.programme_name) for row in rows],
                         [(90_400_000, 50_000.0, "VRT Klara"), (94_000_000, 6_300.0, "TOPradio")])

    def test_french_table(self):
        html = ("<h2>Émetteurs et fréquences</h2><h3>FM</h3>"
                + table(["Fréquence (MHz)", "Station", "RDS PS", "RDS PI", "Programme régional", "PAR (kW)", "Directivité",
                         "Polarisation horizontale (H)/verticale (V)"],
                        [["97,3", "VivaCité", "VivaCité", "6352", "Brabant Wallon", "0,5", "D (60–20°)", "V"]]))
        row = run(html, FR, page=PageInfo("fr", "Émetteur de Wavre", revid=5)).candidates[0]
        self.assertEqual((row.frequency_hz, row.pi, row.erp_w, row.region, row.site_name, row.status),
                         (97_300_000, "6352", 500.0, "Brabant Wallon", "Wavre", "active"))


class StatusTests(unittest.TestCase):
    def status(self, *rows, **kwargs):
        return [row.status for row in ukw(*rows, **kwargs).candidates]

    def test_table_level_status_from_headings(self):
        row = ["98,5", "Radio X", "", "D3A1", "", "", "", ""]
        self.assertEqual(self.status(row), ["active"])
        self.assertEqual(self.status(row, heading="Ehemalige Frequenzen"), ["former"])
        self.assertEqual(self.status(row, heading="Frequenzen und Programme", sub="Ehemaliger Hörfunk (UKW)"), ["former"])
        self.assertEqual(self.status(row, heading="Beschreibung", sub="Analoger Hörfunk (UKW)"), ["unknown"])
        self.assertEqual(self.status(row, heading="Ehemalige Frequenzen", sub="Frequenzen und Programme"), ["active"])

    def test_caption_and_override_decide_the_table_status(self):
        html = "<h2>Beschreibung</h2>" + table(UKW_HEADER, [["98,5", "Radio X", "", "D3A1", "", "", "", ""]], caption="Ehemalige Frequenzen")
        self.assertEqual([row.status for row in run(html).candidates], ["former"])
        country = parse_country({"country_code": "BE", "role": "primary", "categories": [],
                                 "overrides": {"de:Sender Beispiel": {"table_1": {"status": "former"}}}})
        html = page_html(table(UKW_HEADER, [["98,5", "Radio X", "", "D3A1", "", "", "", ""]]))
        result = run(html, country=country)
        self.assertEqual([row.status for row in result.candidates], ["former"])
        self.assertEqual(result.tables[0].override, {"status": "former"})
        self.assertEqual(result.tables[0].status_basis, "override")

    def test_row_level_evidence(self):
        rows = [
            ["98,5", "Radio A (bis 2019)", "", "D3A1", "", "", "", ""],
            ["99,5", "<s>Radio B</s>", "", "D3A2", "", "", "", ""],
            ["100,5", "Radio C", "", "D3A3", "", "", "", ""],
            ["101,5", "Radio D (ehemals)", "", "D3A4", "", "", "", ""],
        ]
        result = ukw(*rows)
        self.assertEqual([(row.programme_name, row.status) for row in result.candidates],
                         [("Radio A", "former"), ("Radio B", "former"), ("Radio C", "active"), ("Radio D", "former")])

    def test_grey_and_struck_rows(self):
        html = page_html("<table><tr><th>Frequenz</th><th>Programm</th></tr>"
                         '<tr style="color:#999"><td>98,5</td><td>Radio A</td></tr>'
                         "<tr><td><s>99,5</s></td><td>Radio B</td></tr></table>")
        self.assertEqual([row.status for row in run(html).candidates], ["former", "former"])

    def test_status_and_end_date_columns(self):
        html = page_html(table(["Frequenz", "Programm", "Status", "Abschaltung"], [
            ["98,5", "Radio A", "abgeschaltet", ""], ["99,5", "Radio B", "in Betrieb", ""],
            ["100,5", "Radio C", "", "31.12.2019"], ["101,5", "Radio D", "", "2031"], ["102,5", "Radio E", "", "−"]]))
        self.assertEqual([row.status for row in run(html).candidates],
                         ["former", "active", "former", "active", "active"])

    def test_status_conflict_in_a_former_table_is_unknown(self):
        html = page_html(table(["Frequenz", "Programm", "Status"], [["98,5", "Radio A", "in Betrieb"]]),
                         heading="Ehemalige Frequenzen", sub="UKW")
        row = run(html).candidates[0]
        self.assertEqual(row.status, "unknown")
        self.assertIn("status_conflict", row.flags)

    def test_band_row_context_sets_the_status(self):
        html = page_html("<table><tr><th>Frequenz</th><th>Programm</th></tr>"
                         '<tr><td colspan="2">Ehemalige Sender</td></tr><tr><td>98,5</td><td>Radio A</td></tr>'
                         '<tr><td colspan="2">Aktuelle Sender</td></tr><tr><td>99,5</td><td>Radio B</td></tr></table>')
        self.assertEqual([row.status for row in run(html).candidates], ["former", "active"])

    def test_planned_rows_are_dropped_and_counted(self):
        result = ukw(["98,5", "Radio A (geplant)", "", "D3A1", "", "", "", ""], ["99,5", "Radio B", "", "D3A2", "", "", "", ""])
        self.assertEqual([row.programme_name for row in result.candidates], ["Radio B"])
        self.assertEqual(result.tables[0].skipped["planned"], 1)


class TableKindTests(unittest.TestCase):
    def kinds(self, html, language=DE):
        return [(report.kind, report.accepted, report.reason) for report in run(html, language).tables]

    def test_value_test_beats_headings_and_unknown_headers(self):
        html = "<h2>Irgendwas</h2>" + table(["Foo", "Bar"], [["98,5", "A"], ["99,5", "B"], ["100,5", "C"]])
        self.assertEqual(self.kinds(html), [("fm", False, "unrecognised_columns")])
        html = page_html(table(["Frequenz", "Programm"], [["98,5", "A"], ["482,0", "B"], ["99,5", "C"]]))
        self.assertEqual(self.kinds(html), [("fm", True, None)])
        html = page_html(table(["Frequenz", "Programm"], [["98,5", "A"], ["482,0", "B"], ["583,0", "C"]]))
        self.assertEqual(self.kinds(html), [("tv", False, "tv")])

    def test_tv_am_and_other_tables_are_rejected_with_reasons(self):
        tv = table(["Kanal", "Frequenz (MHz)", "Programm"], [["K21", "474,0", "ARD"], ["K22", "482,0", "ZDF"]])
        am = table(["Frequenz [kHz]", "Programm"], [["621", "RTBF International"]])
        other = table(["Turm", "Höhe"], [["Hauptturm", "232 m"]])
        self.assertEqual(self.kinds(page_html(tv, am, other)),
                         [("tv", False, "tv"), ("am", False, "am"), ("other", False, "unrecognised")])

    def test_dab_table_without_sid_is_rejected_and_with_sid_accepted(self):
        no_sid = table(["Block", "Programme", "ERP (kW)"], [["11D", "A B C", "1"], ["12A", "D E", "2"]])
        self.assertEqual(self.kinds(page_html(no_sid, sub="Digitaler Hörfunk (DAB+)")), [("dab", False, "dab_no_sid")])
        with_sid = table(["Block", "Programm", "SId", "ERP (kW)"],
                         [["11D", "Antenne X", "D3A1", "1"], ["11D", "Radio Y", "D3A2", "1"]])
        result = run(page_html(with_sid, sub="Digitaler Hörfunk (DAB+)"))
        self.assertEqual([(row.kind, row.dab_channel, row.sid, row.sid_kind, row.programme_name, row.erp_w)
                          for row in result.candidates],
                         [("dab", "11D", 0xD3A1, "audio", "Antenne X", 1000.0), ("dab", "11D", 0xD3A2, "audio", "Radio Y", 1000.0)])

    def test_dab_sid_is_never_read_from_free_text(self):
        no_sid = table(["Block", "Programme"], [["11D", "Antenne X (D3A1)"]])
        self.assertEqual(self.kinds(page_html(no_sid)), [("dab", False, "dab_no_sid")])

    def test_rows_of_other_sites_are_rejected_by_heading_or_column(self):
        rows = [["98,5", "Radio X"]]
        self.assertEqual(self.kinds(page_html(table(["Frequenz", "Programm"], rows), heading="Andere Sendeanlagen", sub="")),
                         [("fm", False, "other_site")])
        self.assertEqual(self.kinds(page_html(table(["Frequenz", "Programm", "Ausgestrahlt von"], [["98,5", "Radio X", "Maribor 5"]]))),
                         [("fm", False, "other_site")])

    def test_override_can_skip_a_table_or_fix_its_columns(self):
        country = parse_country({"country_code": "BE", "role": "primary", "categories": [], "overrides": {
            "de:Sender Beispiel": {"table_1": {"skip": True}, "table_2": {"columns": {"1": "frequency_hz", "2": "programme"}}}}})
        html = page_html(table(["Frequenz", "Programm"], [["98,5", "A"]]), table(["Foo", "Bar"], [["99,5", "B"]]))
        result = run(html, country=country)
        self.assertEqual([(report.accepted, report.reason) for report in result.tables], [(False, "override_skip"), (True, None)])
        self.assertEqual([row.programme_name for row in result.candidates], ["B"])

    def test_nested_infobox_and_layout_tables_are_not_data_tables(self):
        html = ("<table><tr><th colspan=\"2\">Sender Beispiel</th></tr><tr><td>Höhe</td><td>100 m</td></tr></table>"
                "<table><tr><td>a</td><td>b</td></tr></table>")
        self.assertEqual(self.kinds(html), [("other", False, "not_a_data_table")] * 2)

    def test_unrecognised_columns_of_an_accepted_table_are_reported(self):
        html = page_html(table(["Frequenz", "Programm", "Lieblingsfarbe"], [["98,5", "A", "rot"]]))
        self.assertEqual(run(html).tables[0].unrecognised_columns, ["Lieblingsfarbe"])


if __name__ == "__main__":
    unittest.main()
