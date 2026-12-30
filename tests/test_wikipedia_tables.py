import unittest

from station_ingest.wikipedia.tables import PageInfo, parse_tables


PAGE = PageInfo("de", "Sender Beispiel", pageid=12, revid=345, wikidata_qid="Q1", lat=50.5, lon=6.25)


def tables(html):
    return parse_tables(html, PAGE)


def table(html):
    result = tables(html)
    assert len(result) == 1, len(result)
    return result[0]


def texts(rows):
    return [[cell.text for cell in row.cells] for row in rows]


class PageInfoTests(unittest.TestCase):
    def test_permalink_names_the_revision(self):
        self.assertEqual(PAGE.permalink, "https://de.wikipedia.org/w/index.php?title=Sender_Beispiel&oldid=345")
        page = PageInfo("fr", "Émetteur de Wavre", revid=7)
        self.assertEqual(page.permalink,
                         "https://fr.wikipedia.org/w/index.php?title=%C3%89metteur_de_Wavre&oldid=7")
        self.assertEqual(PageInfo("en", "A B").permalink, "https://en.wikipedia.org/wiki/A_B")


class GridTests(unittest.TestCase):
    def test_rowspan_in_the_site_column_is_copied_and_marked(self):
        grid = table("""<table>
          <tr><th>Site</th><th>MHz</th></tr>
          <tr><td rowspan="2">Wavre</td><td>96,1</td></tr>
          <tr><td>97,3</td></tr>
          <tr><td>Egem</td><td>90,4</td></tr></table>""")
        self.assertEqual(texts(grid.body_rows), [["Wavre", "96,1"], ["Wavre", "97,3"], ["Egem", "90,4"]])
        origin, copy, other = (row.cells[0] for row in grid.body_rows)
        self.assertIsNone(origin.inherited_from)
        self.assertEqual(copy.inherited_from, (1, 0))
        self.assertIsNone(other.inherited_from)
        self.assertEqual(grid.width, 2)

    def test_colspan_copies_are_marked_and_widths_are_equal(self):
        grid = table("""<table>
          <tr><th>A</th><th>B</th><th>C</th></tr>
          <tr><td colspan="2">x</td><td>y</td></tr></table>""")
        row = grid.body_rows[0]
        self.assertEqual([cell.text for cell in row.cells], ["x", "x", "y"])
        self.assertEqual([cell.inherited_from for cell in row.cells], [None, (1, 0), None])

    def test_rowspan_and_colspan_combine(self):
        grid = table("""<table>
          <tr><th>A</th><th>B</th><th>C</th></tr>
          <tr><td rowspan="2" colspan="2">big</td><td>1</td></tr>
          <tr><td>2</td></tr></table>""")
        self.assertEqual(texts(grid.body_rows), [["big", "big", "1"], ["big", "big", "2"]])
        self.assertEqual(grid.body_rows[1].cells[1].inherited_from, (1, 0))

    def test_band_row_becomes_context_and_is_not_a_data_row(self):
        grid = table("""<table>
          <tr><th>Frequenz</th><th>Programm</th></tr>
          <tr><td colspan="2">Ehemalige Sender</td></tr>
          <tr><td>96,1</td><td>A</td></tr>
          <tr><td colspan="2">Aktuelle Sender</td></tr>
          <tr><td>97,3</td><td>B</td></tr><tr><td>98,5</td><td>C</td></tr></table>""")
        self.assertEqual(texts(grid.body_rows), [["96,1", "A"], ["97,3", "B"], ["98,5", "C"]])
        self.assertEqual([row.context for row in grid.body_rows],
                         [("Ehemalige Sender",), ("Aktuelle Sender",), ("Aktuelle Sender",)])
        self.assertEqual([row.source_index for row in grid.body_rows], [2, 4, 5])

    def test_title_row_is_not_part_of_the_column_headers(self):
        grid = table("""<table>
          <tr><th colspan="2">UKW-Frequenzen</th></tr>
          <tr><th>Frequenz</th><th>Programm</th></tr>
          <tr><td>96,1</td><td>A</td></tr></table>""")
        self.assertEqual(grid.title, "UKW-Frequenzen")
        self.assertEqual(grid.column_headers, ["Frequenz", "Programm"])
        self.assertEqual(len(grid.header_rows), 1)

    def test_two_row_header_is_joined_and_spanning_cells_are_not_repeated(self):
        grid = table("""<table>
          <tr><th rowspan="2">Block</th><th colspan="2">ERP</th></tr>
          <tr><th>kW</th><th>max</th></tr>
          <tr><td>11D</td><td>1</td><td>2</td></tr></table>""")
        self.assertEqual(grid.column_headers, ["Block", "ERP > kW", "ERP > max"])
        self.assertEqual(len(grid.header_rows), 2)
        self.assertEqual(texts(grid.body_rows), [["11D", "1", "2"]])

    def test_row_header_th_in_the_body(self):
        grid = table("""<table>
          <tr><th>Name</th><th>MHz</th></tr>
          <tr><th>Wavre</th><td>96,1</td></tr></table>""")
        self.assertEqual(grid.body_rows[0].row_header.text, "Wavre")
        self.assertEqual(len(grid.header_rows), 1)

    def test_table_without_header_has_only_body_rows_and_numbered_columns(self):
        grid = table("<table><tr><td>a</td><td>b</td></tr></table>")
        self.assertEqual(grid.header_rows, [])
        self.assertEqual(texts(grid.body_rows), [["a", "b"]])
        self.assertTrue(grid.body_rows[0].cells[1].locator.endswith("/ table 1 / row 1 / column 2"))

    def test_empty_cells_and_ragged_rows_are_padded(self):
        grid = table("""<table><tr><th>A</th><th>B</th><th>C</th></tr>
          <tr><td></td><td>x</td></tr><tr></tr><tr><td>1</td><td>2</td><td>3</td></tr></table>""")
        self.assertEqual(texts(grid.body_rows), [["", "x", ""], ["1", "2", "3"]])

    def test_missing_closing_tags_are_tolerated(self):
        grid = table("<table><tr><th>A<th>B<tr><td>1<td>2<tr><td>3<td>4</table>")
        self.assertEqual(grid.column_headers, ["A", "B"])
        self.assertEqual(texts(grid.body_rows), [["1", "2"], ["3", "4"]])


class NestedTableTests(unittest.TestCase):
    def test_nested_table_is_separate_and_not_part_of_the_outer_cell(self):
        found = tables("""<table><tr><th>Outer</th></tr>
          <tr><td>before<table><tr><th>In</th></tr><tr><td>inner value</td></tr></table>after</td></tr></table>
          <table><tr><th>Next</th></tr><tr><td>n</td></tr></table>""")
        self.assertEqual([item.index for item in found], [0, 1, 2])
        self.assertEqual([item.parent for item in found], [None, 0, None])
        self.assertEqual(found[0].body_rows[0].cells[0].text, "before after")
        self.assertEqual(found[1].body_rows[0].cells[0].text, "inner value")
        self.assertEqual(found[2].column_headers, ["Next"])


class CellCleaningTests(unittest.TestCase):
    def cell(self, inner, tag="td", attributes=""):
        grid = table(f"<table><tr><th>H</th></tr><tr><{tag} {attributes}>{inner}</{tag}></tr></table>")
        return grid.body_rows[0].cells[0]

    def test_br_creates_lines(self):
        cell = self.cell("D511 (regional),<br>D311")
        self.assertEqual(cell.lines, ["D511 (regional),", "D311"])
        self.assertEqual(cell.text, "D511 (regional), D311")
        self.assertEqual(self.cell("<ul><li>a</li><li>b</li></ul>").lines, ["a", "b"])

    def test_reference_marks_are_dropped_and_kept_as_notes(self):
        cell = self.cell('90,4<sup class="reference"><a href="#cite_note-3">[3]</a></sup> MHz[1]')
        self.assertEqual(cell.text, "90,4 MHz")
        self.assertEqual(cell.notes, ["[3]"])
        header = table('<table><tr><th>Frequenz<sup id="a" class="reference">[3]</sup><br>(MHz)</th></tr></table>')
        self.assertEqual(header.column_headers, ["Frequenz (MHz)"])

    def test_hidden_spans_edit_links_and_style_blocks_are_not_text(self):
        cell = self.cell('<span style="display: none">0098.5</span>98,5'
                         '<span class="mw-editsection">[Bearbeiten]</span><style>.x{color:red}</style><script>x()</script>')
        self.assertEqual(cell.text, "98,5")
        hidden = self.cell("secret", attributes='style="display:none"')
        self.assertTrue(hidden.hidden)
        self.assertEqual(hidden.text, "")

    def test_data_sort_value_links_and_invisible_characters(self):
        cell = self.cell('<a href="/wiki/Bayern_1" title="Bayern 1">Bay\u00adern&nbsp;1</a>',
                         attributes='data-sort-value="088.9"')
        self.assertEqual(cell.sort_value, "088.9")
        self.assertEqual(cell.text, "Bayern 1")
        self.assertEqual(cell.links, [{"title": "Bayern 1", "href": "/wiki/Bayern_1"}])

    def test_internal_anchor_links_are_not_recorded(self):
        self.assertEqual(self.cell('<a href="#cite_note-1">x</a>').links, [])

    def test_strike_through_variants(self):
        self.assertTrue(self.cell("<s>old</s>").struck)
        self.assertTrue(self.cell("<del>old</del>").struck)
        self.assertTrue(self.cell('<span style="text-decoration: line-through">old</span>').struck)
        partial = self.cell("98,5 <s>99,0</s>")
        self.assertFalse(partial.struck)
        self.assertEqual(partial.struck_parts, ["99,0"])
        self.assertEqual(partial.text, "98,5 99,0")
        self.assertFalse(self.cell("plain").struck)

    def test_grey_text_and_rows(self):
        self.assertTrue(self.cell("x", attributes='style="color:#888"').greyed)
        self.assertTrue(self.cell("x", attributes='style="color: gray;"').greyed)
        self.assertFalse(self.cell("x", attributes='style="color:red"').greyed)
        grid = table("""<table><tr><th>H</th></tr>
          <tr style="color:#999"><td>old</td></tr><tr><td>new</td></tr></table>""")
        self.assertEqual([row.greyed for row in grid.body_rows], [True, False])
        grid = table("""<table><tr><th>H</th><th>I</th></tr>
          <tr><td><s>a</s></td><td><s>b</s></td></tr><tr><td><s>a</s></td><td>b</td></tr></table>""")
        self.assertEqual([row.struck for row in grid.body_rows], [True, False])

    def test_hidden_row(self):
        grid = table('<table><tr><th>H</th></tr><tr style="display:none"><td>x</td></tr><tr><td>y</td></tr></table>')
        self.assertEqual([row.hidden for row in grid.body_rows], [True, False])


class PageStructureTests(unittest.TestCase):
    def test_heading_path_caption_classes_and_locators(self):
        found = tables("""
          <div class="mw-heading mw-heading2"><h2 id="a">Frequenzen und Programme</h2>
            <span class="mw-editsection">[Bearbeiten]</span></div>
          <div class="mw-heading mw-heading3"><h3 id="b">Analoger Hörfunk (UKW)</h3></div>
          <table class="wikitable sortable"><caption>Liste</caption>
            <tr><th>Frequenz<br>(MHz)</th><th>RDS PI</th></tr><tr><td>96,1</td><td>6351</td></tr></table>
          <h3>Ehemalige</h3>
          <table><tr><th>X</th></tr><tr><td>1</td></tr></table>
          <h2>Weblinks</h2>
          <table><tr><th>Y</th></tr><tr><td>2</td></tr></table>""")
        first, second, third = found
        self.assertEqual(first.heading_path, ("Frequenzen und Programme", "Analoger Hörfunk (UKW)"))
        self.assertEqual(first.caption, "Liste")
        self.assertEqual(first.css_classes, ("wikitable", "sortable"))
        self.assertEqual(first.body_rows[0].cells[1].locator,
                         "Frequenzen und Programme > Analoger Hörfunk (UKW) / table 1 / row 2 / column RDS PI")
        self.assertEqual(second.heading_path, ("Frequenzen und Programme", "Ehemalige"))
        self.assertEqual(third.heading_path, ("Weblinks",))
        self.assertEqual(first.page.permalink, PAGE.permalink)

    def test_old_style_heading_with_headline_span_and_edit_link(self):
        found = tables("""<h2><span class="mw-headline" id="x">Sender</span>
            <span class="mw-editsection"><a>[Bearbeiten | Quelltext bearbeiten]</a></span></h2>
          <table><tr><th>A</th></tr><tr><td>1</td></tr></table>""")
        self.assertEqual(found[0].heading_path, ("Sender",))

    def test_table_before_any_heading_has_empty_path_and_top_locator(self):
        grid = table("<table><tr><th>A</th></tr><tr><td>1</td></tr></table>")
        self.assertEqual(grid.heading_path, ())
        self.assertEqual(grid.body_rows[0].cells[0].locator, "(top) / table 1 / row 2 / column A")

    def test_tables_inside_headings_do_not_change_the_path(self):
        found = tables("""<h2>Real</h2><table><tr><td><h2>Inside</h2></td></tr></table>
          <table><tr><th>A</th></tr><tr><td>1</td></tr></table>""")
        self.assertEqual(found[1].heading_path, ("Real",))


if __name__ == "__main__":
    unittest.main()
