"""Import the Russian active PI code register (station name, region, category, PI)."""

import json
import re
import time
import unicodedata
from urllib.parse import urlsplit

from ..html_tables import TableReader
from ..matching import import_streams
from ..normalization import name_key
from ..radio_browser import radio_catalogue
from ..snapshots import download
from ..storage import add_source

PAGE_BREAK = "\n<!-- page break -->\n"
COLUMNS = ("category", "region", "name", "pi")
HEADER_PI = "Код PI"
MAX_PAGES = 30
# Cyrillic capitals that look like the hexadecimal letters A, B, C, E.
LOOKALIKES = str.maketrans("АВСЕ", "ABCE")
TRANSLITERATION = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh", "з": "z", "и": "i",
    "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t",
    "у": "u", "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "", "ы": "y", "ь": "",
    "э": "e", "ю": "yu", "я": "ya",
}


def latin(text):
    """Latin spelling of a Russian name; name_key drops Cyrillic letters, so matching uses this."""
    return "".join(TRANSLITERATION.get(letter, letter) for letter in unicodedata.normalize("NFC", text.casefold()))


def register_rows(source):
    """Return (number, row) for every register entry across all fetched pages."""
    reader = TableReader()
    reader.feed(source["content"])
    rows = []
    for _, table in reader.tables:
        if not table or HEADER_PI not in table[0]:
            continue
        header, *data = table
        if len(header) != len(COLUMNS) or header[-1] != HEADER_PI:
            raise ValueError(f"Unexpected Russian PI register columns: {header}")
        for cells in data:
            if len(cells) != len(COLUMNS):
                raise ValueError(f"Incomplete Russian PI register row: {cells}")
            row = dict(zip(COLUMNS, cells))
            code = row["pi"].strip().upper().translate(LOOKALIKES)
            if not re.fullmatch(r"[0-9A-F]{4}", code) or not row["name"]:
                raise ValueError(f"Invalid Russian PI register row: {cells}")
            rows.append((len(rows) + 1, {**row, "code": code}))
    if not rows:
        raise ValueError(f"No PI rows in {source['url']}")
    codes = [row["code"] for _, row in rows]
    if len(set(codes)) != len(codes):
        raise ValueError("Duplicate PI codes in the Russian PI register")
    return rows


class RussiaImporter:
    country_code = "RU"

    def __init__(self, root):
        self.config = json.loads((root / "sources/ru-radioacademy.json").read_text(encoding="utf-8"))
        self.source_urls = {"registry": self.config["registry_url"]}
        self.snapshot_path = root / ".cache/ru-radioacademy.json"
        self.output_path = root / ".cache/ru-radioacademy.sqlite"

    def fetch_sources(self):
        """Read the register list pages one at a time, two seconds apart, on the one path only."""
        first = download(self.config["registry_url"])
        path = urlsplit(first["url"]).path
        last = max([1, *(int(number) for number in re.findall(r"PAGEN_1=(\d+)", first["content"]))])
        if last > MAX_PAGES:
            raise ValueError(f"The Russian PI register claims {last} pages")
        contents = [first["content"]]
        for number in range(2, last + 1):
            time.sleep(2)
            page = download(f"{self.config['registry_url']}?PAGEN_1={number}")
            if urlsplit(page["url"]).path != path:
                raise ValueError(f"Page {number} of the Russian PI register moved to {page['url']}")
            contents.append(page["content"])
        return {"registry": {**first, "content": PAGE_BREAK.join(contents)}}

    def check_sources(self, snapshot):
        register_rows(snapshot["registry"])

    def populate(self, db, snapshot):
        source = snapshot["registry"]
        rows = register_rows(source)
        catalogue = snapshot["radio_browser"]
        stations = radio_catalogue(catalogue, self.country_code)
        # name_key keeps Latin letters and digits only, so matching works on Latin spellings
        # of both sides; the stored names stay as published and as catalogued.
        spelled = {}
        for station in stations:
            spelled[station["stationuuid"]] = station["name"]
            station["name"] = latin(station["name"])
        aliases_by_name = {name_key(latin(name)): aliases for name, aliases in self.config["aliases"].items()}
        programmes, matching = {}, {}
        for number, row in rows:
            code = row["code"]
            programme_id = f"ru-programme-{code.lower()}"
            locator = f"PI register row {number}, PI {row['pi']}"
            aliases = aliases_by_name.get(name_key(latin(row["name"])), [])
            programmes[programme_id] = {"name": row["name"], "aliases": aliases}
            matching[programme_id] = {"name": latin(row["name"]), "aliases": [latin(alias) for alias in aliases],
                                      "states": None}
            db.execute("""
                INSERT INTO programmes (programme_id, name, country_code, region, aliases)
                VALUES (?, ?, 'RU', ?, ?)
            """, (programme_id, row["name"], row["region"], json.dumps(aliases, ensure_ascii=False)))
            add_source(db, "programme", programme_id, "name", row["name"], source, f"{locator}, name")
            add_source(db, "programme", programme_id, "region", row["region"], source, f"{locator}, region")
            range_id = f"{programme_id}-pi"
            db.execute("""
                INSERT INTO fm_pi_ranges (range_id, country_code, network_name, pi_pattern, programme_id)
                VALUES (?, 'RU', ?, ?, ?)
            """, (range_id, row["name"], code, programme_id))
            add_source(db, "fm_pi_range", range_id, "pi_pattern", row["pi"], source, f"{locator}, {HEADER_PI}")
            if row["category"]:
                add_source(db, "fm_pi_range", range_id, "category", row["category"], source, f"{locator}, category")
        import_streams(db, matching, catalogue["url"], stations, [], relaxed_names=self.config.get("relaxed_name"))
        for programme_id, uuid, notes in db.execute(
            "SELECT programme_id, radio_browser_uuid, notes FROM stream_matches WHERE programme_id LIKE 'ru-programme-%'"
        ).fetchall():
            original = spelled[uuid]
            if notes.endswith(f"Radio Browser name: {latin(original)}"):
                notes = notes[:-len(latin(original))] + original
                db.execute("UPDATE stream_matches SET notes = ? WHERE programme_id = ? AND radio_browser_uuid = ?",
                           (notes, programme_id, uuid))
        return 0
