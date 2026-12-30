"""Layer 2: turn the HTML of a Wikipedia article into rectangular grid tables.

The module is pure: it reads an HTML string and returns ``GridTable`` objects. It knows nothing
about radio. Spans are resolved into a full grid, headers are detected, band rows become row
context, reference marks are dropped, and every cell keeps a locator that names its place on the
page.
"""

from dataclasses import dataclass, field, replace
from html.parser import HTMLParser
import re
from urllib.parse import quote


VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
SKIPPED_TAGS = {"style", "script", "noscript", "template"}
LINE_BREAK_TAGS = {"br", "p", "div", "li", "ul", "ol", "dl", "dd", "dt", "hr", "blockquote", "center"}
STRIKE_TAGS = {"s", "del", "strike"}
HEADING_LEVELS = {"h2": 2, "h3": 3, "h4": 4}
GREY_COLOURS = {"gray", "grey", "silver", "darkgray", "darkgrey", "lightgray", "lightgrey", "dimgray", "dimgrey"}
REFERENCE_MARK = re.compile(r"\[(?:\d{1,3}|[a-z]|(?:Anm\.?|Note|note|nota|nb)\s*\d{1,3})\]")
EDIT_SUFFIX = re.compile(r"\s*\[[^\]]*(?:edit|bearbeiten|modifier|bewerken|uredi)[^\]]*\]\s*$", re.IGNORECASE)
INVISIBLE = dict.fromkeys(map(ord, "\u00ad\u200b\u200c\u200d\u200e\u200f\u2060\ufeff"))
MAX_SPAN = 1000


@dataclass(frozen=True)
class PageInfo:
    """Identity of one article revision, as supplied by the MediaWiki layer."""

    lang: str
    title: str
    pageid: int | None = None
    revid: int | None = None
    wikidata_qid: str | None = None
    lat: float | None = None
    lon: float | None = None

    @property
    def permalink(self):
        title = quote(self.title.replace(" ", "_"), safe="_(),:;@$!*'-.~")
        if self.revid is None:
            return f"https://{self.lang}.wikipedia.org/wiki/{title}"
        return f"https://{self.lang}.wikipedia.org/w/index.php?title={title}&oldid={self.revid}"


@dataclass
class Cell:
    text: str = ""
    lines: list = field(default_factory=list)
    links: list = field(default_factory=list)
    sort_value: str | None = None
    is_header: bool = False
    row_span: int = 1
    col_span: int = 1
    inherited_from: tuple | None = None
    struck: bool = False
    struck_parts: list = field(default_factory=list)
    greyed: bool = False
    hidden: bool = False
    notes: list = field(default_factory=list)
    locator: str = ""


@dataclass
class Row:
    cells: list
    source_index: int
    context: tuple = ()
    row_header: Cell | None = None
    struck: bool = False
    greyed: bool = False
    hidden: bool = False


@dataclass
class GridTable:
    page: PageInfo
    index: int
    caption: str
    heading_path: tuple
    css_classes: tuple
    header_rows: list
    body_rows: list
    parent: int | None = None
    width: int = 0
    title: str = ""

    @property
    def column_headers(self):
        """One label per column; multi-row headers are joined as ``A > B``."""
        labels = []
        for column in range(self.width):
            parts, seen = [], set()
            for row in self.header_rows:
                cell = row.cells[column] if column < len(row.cells) else None
                if cell is None or not cell.text:
                    continue
                origin = cell.inherited_from or (row.source_index, column)
                if origin in seen:
                    continue
                seen.add(origin)
                if not parts or parts[-1] != cell.text:
                    parts.append(cell.text)
            labels.append(" > ".join(parts))
        return labels

    def locator(self, source_index, column):
        """Place of a cell: heading path, table number, 1-based ``tr`` number and column header."""
        headers = self.column_headers
        label = headers[column] if column < len(headers) else ""
        path = " > ".join(self.heading_path) or "(top)"
        text = f"{path} / table {self.index + 1} / row {source_index + 1}"
        return f"{text} / column {label}" if label else f"{text} / column {column + 1}"


class Node:
    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag, attrs=None, parent=None):
        self.tag = tag
        self.attrs = attrs or {}
        self.children = []
        self.parent = parent

    @property
    def classes(self):
        return self.attrs.get("class", "").split()

    @property
    def style(self):
        return self.attrs.get("style", "").replace(" ", "").lower()


class TreeBuilder(HTMLParser):
    """A forgiving DOM builder; MediaWiki output is well formed but may omit closing tags."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root")
        self.current = self.root

    def handle_starttag(self, tag, attrs):
        self._implied_close(tag)
        node = Node(tag, {name: value or "" for name, value in attrs}, self.current)
        self.current.children.append(node)
        if tag not in VOID_TAGS:
            self.current = node

    def handle_startendtag(self, tag, attrs):
        self._implied_close(tag)
        self.current.children.append(Node(tag, {name: value or "" for name, value in attrs}, self.current))

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            return
        node = self.current
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.current = node.parent

    def handle_data(self, data):
        self.current.children.append(data)

    def _pop_to(self, tags, stop):
        node = self.current
        while node is not self.root and node.tag not in stop:
            if node.tag in tags:
                self.current = node.parent
                return
            node = node.parent

    def _implied_close(self, tag):
        if tag in {"td", "th"}:
            self._pop_to({"td", "th"}, {"tr", "table"})
        elif tag == "tr":
            self._pop_to({"tr"}, {"table"})
        elif tag in {"tbody", "thead", "tfoot"}:
            self._pop_to({"tbody", "thead", "tfoot"}, {"table"})
        elif tag == "li":
            self._pop_to({"li"}, {"ul", "ol"})


def parse_html(html):
    builder = TreeBuilder()
    builder.feed(html)
    builder.close()
    return builder.root


def is_grey(style):
    match = re.search(r"(?:^|;)color:([^;]+)", style)
    if not match:
        return False
    value = match.group(1)
    if value in GREY_COLOURS:
        return True
    hex_match = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", value)
    if not hex_match:
        return False
    digits = hex_match.group(1)
    if len(digits) == 3:
        digits = "".join(digit * 2 for digit in digits)
    red, green, blue = (int(digits[index:index + 2], 16) for index in (0, 2, 4))
    return red == green == blue and 0x60 <= red <= 0xD0


def is_hidden(node):
    return "display:none" in node.style or "visibility:hidden" in node.style or "hidden" in node.attrs


def is_reference(node):
    return node.tag == "sup" and any(name in {"reference", "mw-ref"} for name in node.classes)


def clean_text(text):
    text = text.translate(INVISIBLE)
    for space in "\u00a0\u202f\u2009\u2002\u2003":
        text = text.replace(space, " ")
    return " ".join(text.split())


class CellReader:
    """Collect the visible text, lines, links and strike-through state of one cell."""

    def __init__(self):
        self.lines = [[]]
        self.links = []
        self.notes = []

    def read(self, node, struck=False, grey=False):
        for child in node.children:
            if isinstance(child, str):
                self.lines[-1].append((child, struck, grey))
                continue
            if child.tag == "table":
                self.lines.append([])
                continue
            if child.tag in SKIPPED_TAGS or is_hidden(child):
                continue
            if "mw-editsection" in child.classes:
                continue
            if is_reference(child):
                mark = clean_text("".join(self.flat(child)))
                if mark:
                    self.notes.append(mark)
                continue
            if child.tag in LINE_BREAK_TAGS:
                self.lines.append([])
            href = child.attrs.get("href", "")
            if child.tag == "a" and href and not href.startswith("#"):
                title = child.attrs.get("title") or clean_text("".join(self.flat(child)))
                self.links.append({"title": clean_text(title), "href": href})
            self.read(child, struck or child.tag in STRIKE_TAGS or "line-through" in child.style,
                      grey or is_grey(child.style))
            if child.tag in LINE_BREAK_TAGS:
                self.lines.append([])

    def flat(self, node):
        for child in node.children:
            if isinstance(child, str):
                yield child
            elif child.tag not in SKIPPED_TAGS:
                yield from self.flat(child)


def read_cell(node):
    reader = CellReader()
    hidden = is_hidden(node)
    if not hidden:
        reader.read(node, grey=is_grey(node.style))
    lines, visible = [], []
    for line in reader.lines:
        text = clean_text(REFERENCE_MARK.sub("", "".join(part for part, _, _ in line)))
        if text:
            lines.append(text)
        visible.extend((clean_text(REFERENCE_MARK.sub("", part)), struck, grey)
                       for part, struck, grey in line if clean_text(REFERENCE_MARK.sub("", part)))
    struck = bool(visible) and all(item[1] for item in visible)
    return Cell(
        text=" ".join(lines), lines=lines, links=reader.links, sort_value=node.attrs.get("data-sort-value"),
        is_header=node.tag == "th", row_span=span(node.attrs.get("rowspan")), col_span=span(node.attrs.get("colspan")),
        struck=struck, struck_parts=[] if struck else [part for part, flag, _ in visible if flag],
        greyed=bool(visible) and all(item[2] for item in visible), hidden=hidden, notes=reader.notes,
    )


def span(value):
    match = re.match(r"\s*(\d+)", value or "")
    return min(int(match.group(1)), MAX_SPAN) if match else 1


def table_rows(table):
    """The ``tr`` nodes that belong directly to this table, not to nested tables."""
    rows = []

    def walk(node):
        for child in node.children:
            if isinstance(child, str):
                continue
            if child.tag == "tr":
                rows.append(child)
            elif child.tag in {"tbody", "thead", "tfoot"}:
                walk(child)

    walk(table)
    return rows


def fill_grid(raw_rows):
    """Place cells on a rectangular grid; copies carry ``inherited_from`` of their origin cell."""
    total = len(raw_rows)
    occupied = {}
    for row_index, cells in enumerate(raw_rows):
        column = 0
        for cell in cells:
            while (row_index, column) in occupied:
                column += 1
            row_end = total if cell.row_span == 0 else min(row_index + cell.row_span, total)
            for r in range(row_index, max(row_end, row_index + 1)):
                for c in range(column, column + max(cell.col_span, 1)):
                    if (r, c) in occupied:
                        continue
                    if (r, c) == (row_index, column):
                        occupied[r, c] = cell
                    else:
                        occupied[r, c] = replace(
                            cell, inherited_from=(row_index, column), lines=list(cell.lines),
                            links=list(cell.links), notes=list(cell.notes), struck_parts=list(cell.struck_parts))
            column += max(cell.col_span, 1)
    width = max((column + 1 for _, column in occupied), default=0)
    return [[occupied.get((r, c)) or Cell() for c in range(width)] for r in range(total)], width


class Walker:
    def __init__(self, page):
        self.page = page
        self.tables = []
        self.headings = []

    def walk(self, node):
        for child in node.children:
            if isinstance(child, str) or child.tag in SKIPPED_TAGS:
                continue
            if child.tag == "table":
                self.table(child, None)
            elif child.tag in HEADING_LEVELS:
                self.heading(child)
            else:
                self.walk(child)

    def nested(self, node, parent):
        """Tables inside the cells and caption of a table, in document order."""
        for child in node.children:
            if isinstance(child, str) or child.tag in SKIPPED_TAGS:
                continue
            if child.tag == "table":
                self.table(child, parent)
            else:
                self.nested(child, parent)

    def heading(self, node):
        reader = CellReader()
        reader.read(node)
        text = clean_text(" ".join("".join(part for part, _, _ in line) for line in reader.lines))
        level = HEADING_LEVELS[node.tag]
        self.headings = [item for item in self.headings if item[0] < level] + [(level, EDIT_SUFFIX.sub("", text))]

    def table(self, node, parent):
        index = len(self.tables)
        self.tables.append(None)
        caption = next((read_cell(child).text for child in node.children
                        if not isinstance(child, str) and child.tag == "caption"), "")
        rows = table_rows(node)
        raw = [[read_cell(cell) for cell in row.children if not isinstance(cell, str) and cell.tag in {"td", "th"}]
               for row in rows]
        grid, width = fill_grid(raw)
        header_count = 0
        for cells in raw:
            if cells and all(cell.is_header for cell in cells):
                header_count += 1
            else:
                break
        # A leading single cell spanning the table is a title, not a column header, if a header row follows.
        title_rows = 0
        while (title_rows + 1 < header_count and len(raw[title_rows]) == 1 and width > 1
               and raw[title_rows][0].col_span >= width):
            title_rows += 1
        table = GridTable(
            page=self.page, index=index, caption=caption, heading_path=tuple(text for _, text in self.headings),
            css_classes=tuple(node.classes), header_rows=[], body_rows=[], parent=parent, width=width,
            title=" ".join(raw[row][0].text for row in range(title_rows)),
        )
        context = ()
        for row_index, cells in enumerate(raw):
            if not cells or row_index < title_rows:
                continue
            is_band = (row_index >= header_count and len(cells) == 1 and width > 1
                       and cells[0].col_span >= width and bool(cells[0].text))
            if is_band:
                context = (cells[0].text,)
                continue
            filled = grid[row_index]
            non_empty = [cell for cell in filled if cell.text]
            row = Row(cells=filled, source_index=row_index, context=context)
            row.hidden = is_hidden(rows[row_index]) or all(cell.hidden for cell in filled)
            row.struck = bool(non_empty) and all(cell.struck for cell in non_empty)
            row.greyed = is_grey(rows[row_index].style) or (bool(non_empty) and all(cell.greyed for cell in non_empty))
            if row_index < header_count:
                table.header_rows.append(row)
            else:
                if filled[0].is_header and filled[0].inherited_from is None:
                    row.row_header = filled[0]
                table.body_rows.append(row)
        for row in (*table.header_rows, *table.body_rows):
            for column, cell in enumerate(row.cells):
                cell.locator = table.locator(row.source_index, column)
        self.tables[index] = table
        self.nested(node, index)


def parse_tables(html, page):
    """Return every table of the article HTML as a ``GridTable``, in document order."""
    walker = Walker(page)
    walker.walk(parse_html(html))
    return walker.tables
