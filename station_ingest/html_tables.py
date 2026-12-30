"""Read captions and cells from regular HTML tables."""

from html.parser import HTMLParser


class TableReader(HTMLParser):
    """Read captions and cells from regular HTML tables."""

    def __init__(self):
        super().__init__()
        self.tables = []
        self.depth = 0
        self.caption = ""
        self.rows = []
        self.row = []
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.depth += 1
            if self.depth == 1:
                self.caption, self.rows = "", []
        elif self.depth == 1:
            if tag == "tr":
                self.row = []
            elif tag in {"caption", "th", "td"}:
                self.cell = []

    def handle_data(self, data):
        if self.depth == 1 and self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if self.depth == 1:
            if tag == "table":
                self.tables.append((self.caption, self.rows))
            elif tag == "tr" and self.row:
                self.rows.append(self.row)
            elif tag in {"caption", "th", "td"} and self.cell is not None:
                value = " ".join("".join(self.cell).split())
                if tag == "caption":
                    self.caption = value
                else:
                    self.row.append(value)
                self.cell = None
        if tag == "table" and self.depth:
            self.depth -= 1
