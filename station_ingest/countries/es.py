"""Read Spanish Wikipedia transmitter tables and explicit PI declarations in FM lists."""

from datetime import date
from html.parser import HTMLParser
import json
import re
from urllib.parse import unquote, urlsplit

from ..matching import import_streams
from ..radio_browser import radio_catalogue
from ..normalization import frequency_hz, name_key
from ..storage import add_source
from ..wikipedia.importer import WikipediaImporter
from ..wikipedia.mediawiki import HttpTransport, fetch_record, load_manifest_records, manifest, page_meta, read_manifest
from ..wikipedia.report import Report
from ..wikipedia.rows import CandidateRow, extract_page
from ..wikipedia.tables import REFERENCE_MARK


PI_LABEL = re.compile(
    r'(?:RDS\s*PI|C[oó]d(?:igo|i)\s+PI(?:\s+RDS)?|PI\s+RDS)\s*(?:\(general\))?\s*[:=]\s*'
    r'["“«]?([0-9A-F]{4})\b', re.I
)
LOCAL_FM = re.compile(r"([^:]{2,100}):\s*(\d{2,3}[.,]\d{1,3})\s*(?:(?:MHz\s*)?FM|MHz\s*FM)\s*[.]?", re.I)
CONTEXT_PAGES = {
    "Radiodifusión en España", "Radio Data System", "Radio digital", "Transmisión digital de audio",
    "Radiodifusión sonora digital",
}
ADDITIONAL_ARTICLES = CONTEXT_PAGES | {"Anexo:Cadenas de radio de España"}
PROGRAMME_ALIASES = {"ICat": "iCat FM", "RPA": "Radio Principau Asturies - RPA"}
CANARIES = re.compile(r"\b(canarias|lanzarote|fuerteventura|gran canaria|tenerife|la gomera|la palma|el hierro)\b")


class FrequencyLists(HTMLParser):
    def __init__(self):
        super().__init__()
        self.blocks = []
        self.annexes = set()
        self.block = None
        self.text = []
        self.ignored = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"sup", "style", "script"}:
            self.ignored += 1
        if not self.ignored and tag == "a":
            href = dict(attrs).get("href", "")
            url = urlsplit(href)
            title = unquote(url.path).removeprefix("/wiki/").removeprefix("./").replace("_", " ")
            if url.netloc in {"", "es.wikipedia.org"} and title.startswith("Anexo:") and re.search(r"frecuencias|emisoras de radio", title, re.I):
                self.annexes.add(title)
        if not self.ignored and tag in {"p", "li", "h2", "h3", "h4", "h5"}:
            self.block = tag
            self.text = []

    def handle_endtag(self, tag):
        if tag in {"sup", "style", "script"} and self.ignored:
            self.ignored -= 1
        if tag == self.block:
            text = " ".join(REFERENCE_MARK.sub("", "".join(self.text)).split())
            self.blocks.append((tag, text))
            self.block = None

    def handle_data(self, data):
        if self.block and not self.ignored:
            self.text.append(data)


def network_pi(listing):
    pis = {match[1].upper() for tag, text in listing.blocks if tag == "p"
           for match in PI_LABEL.finditer(text)}
    if len(pis) == 1:
        pi = next(iter(pis))
        if pi.startswith("E"):
            return pi
    return None


def programme_name(title):
    return re.sub(r"\s*\((?:España|emisora de radio|radio)\)$", "", title, flags=re.I)


def annex_key(title):
    return "".join(name_key(title).split())


def list_rows(record, listing, network=None):
    if network is None:
        pi = network_pi(listing)
        if pi is None:
            return []
        programme = programme_name(record.title)
        pi_source = record
    else:
        programme, pi, pi_source = network
    path = {}
    seen, rows = set(), []
    for tag, text in listing.blocks:
        if tag.startswith("h"):
            level = int(tag[1])
            path = {key: value for key, value in path.items() if key < level}
            path[level] = name_key(text)
        if tag != "li" or (network is None and not any(re.search(r"\b(frequencies|frecuencias)\b", label) for label in path.values())):
            continue
        match = LOCAL_FM.fullmatch(text)
        if not match:
            continue
        locality, mhz = match.groups()
        location = name_key(" ".join([locality, *path.values()]))
        if CANARIES.search(location) or re.search(r"\b(andorra|portugal|antiguas|historicas)\b", location):
            continue
        if not 87.5 <= float(mhz.replace(",", ".")) <= 108:
            continue
        hz = frequency_hz(mhz)
        if (locality, hz) in seen:
            continue
        seen.add((locality, hz))
        locator = f"FM frequency list: {locality}, {mhz} MHz"
        raw = {"frequency_hz": mhz, "programme": programme, "pi": pi, "site_id": locality}
        rows.append(CandidateRow(record.info, -1, len(rows), locator, "fm", "unknown", locality,
                                 programme_name=programme, programme_link_title=PROGRAMME_ALIASES.get(programme),
                                 frequency_hz=hz, pi=pi, pi_role="normal", pi_source=pi_source,
                                 raw=raw, locators={**dict.fromkeys(raw, locator),
                                                    "pi": "Network RDS PI declaration"},
                                 flags=["network_pi_from_prose"]))
    return rows


class SpainImporter(WikipediaImporter):
    def __init__(self, root):
        super().__init__(root, "ES")

    def fetch_sources(self):
        snapshot = super().fetch_sources()
        self.append_annexes(snapshot)
        return snapshot

    def append_annexes(self, snapshot):
        source = snapshot["wikipedia"]
        entries = read_manifest(source["content"])
        records = load_manifest_records(self.cache, entries)
        seen = {(r.lang, r.pageid) for r in records}
        visited = {r.title for r in records if r.lang == "es"}
        pending = set(ADDITIONAL_ARTICLES) - visited
        transport = self.transport or HttpTransport(self.settings)
        batch = records
        missing = []
        while batch or pending:
            for record in batch:
                if record.lang == "es":
                    listing = FrequencyLists()
                    listing.feed(record.html)
                    pending.update(listing.annexes - visited)
            if not pending:
                break
            titles = sorted(pending)
            pending.clear()
            visited.update(titles)
            metas = page_meta(transport, "es", titles, self.settings.batch_size)
            batch = []
            for title in titles:
                meta = metas.get(title)
                if meta is None or meta.missing:
                    missing.append(title)
                    continue
                if (meta.lang, meta.pageid) in seen:
                    continue
                if self.cache.has(meta.lang, meta.pageid, meta.revid):
                    record = self.cache.load(meta.lang, meta.pageid, meta.revid)
                else:
                    record = fetch_record(transport, meta, source["retrieved_on"])
                    self.cache.store(record)
                batch.append(record)
                seen.add((record.lang, record.pageid))
                visited.add(record.title)
            records.extend(batch)
        source["content"] = json.dumps(manifest(records), ensure_ascii=False)
        print(f"Wikipedia ES: {len(records)} revisions including linked frequency annexes")
        if missing:
            print(f"Wikipedia ES: missing pages: {', '.join(missing)}")

    def parse(self, snapshot):
        source = snapshot["wikipedia"]
        records = load_manifest_records(self.cache, read_manifest(source["content"]))
        as_of = date.fromisoformat(source["retrieved_on"])
        report = Report(self.country_code)
        parsed = []
        listings = {}
        linked_networks = {}
        for record in records:
            if record.lang not in {"es", "ca"}:
                continue
            listing = FrequencyLists()
            listing.feed(record.html)
            listings[record.pageid] = listing
            pi = network_pi(listing)
            if pi and record.lang == "es" and not record.title.startswith("Anexo:"):
                for title in listing.annexes:
                    if name_key(title).startswith("anexo frecuencias "):
                        key = annex_key(title)
                        linked_networks.setdefault(key, {})[record.pageid] = (programme_name(record.title), pi, record)
        for record in records:
            result = extract_page(record.info, record.html, self.languages[record.lang], self.country, as_of)
            if record.lang == "es" and record.title in CONTEXT_PAGES:
                result.candidates.clear()
            elif record.lang in {"es", "ca"}:
                networks = linked_networks.get(annex_key(record.title), {})
                network = next(iter(networks.values())) if len(networks) == 1 else None
                if not record.title.startswith("Anexo:") or network:
                    result.candidates.extend(list_rows(record, listings[record.pageid], network))
            report.add_page(record, result)
            parsed.append((record, result))
        return parsed, report

    @staticmethod
    def national_stream_ids(programmes):
        return {key for key, programme in programmes.items() if programme["name"] in {"Cadena Dial", "Los 40"}}

    def populate_rds_examples(self, db, snapshot):
        supplement = self.root / "sources/es-wikipedia-rds.json"
        if not supplement.is_file():
            return
        data = json.loads(supplement.read_text(encoding="utf-8"))
        source = data["source"]
        locator = "Datos que transporta una señal RDS, identificación de la red de emisoras (PI)"
        programmes = {}
        for code, programme_id, name, aliases in data["assignments"]:
            if not re.fullmatch(r"E[0-9A-F]{3}", code):
                raise ValueError(f"Invalid Spanish RDS example: {code}")
            if not db.execute("SELECT 1 FROM programmes WHERE programme_id=? AND country_code='ES'",
                              (programme_id,)).fetchone():
                db.execute("INSERT INTO programmes (programme_id,name,country_code) VALUES (?,?,'ES')",
                           (programme_id, name))
                add_source(db, "programme", programme_id, "name", name, source, locator, "wikipedia", "reported")
            range_id = f"es-wikipedia-rds-{code.lower()}"
            db.execute("INSERT INTO fm_pi_ranges VALUES (?,'ES',?,?,?)", (range_id, name, code, programme_id))
            add_source(db, "fm_pi_range", range_id, "pi_pattern", code, source, locator, "wikipedia", "reported")
            add_source(db, "fm_pi_range", range_id, "ecc", "E2", self.country.ecc,
                       "ETSI Table 3: Spain (mainland), Country Id E", "standard", "derived")
            if not db.execute("SELECT 1 FROM stream_matches WHERE programme_id=? AND status IN ('approved','candidate')",
                              (programme_id,)).fetchone():
                programmes[programme_id] = {"name": name, "aliases": aliases}

        if programmes:
            catalogue = snapshot["radio_browser"]
            import_streams(db, programmes, catalogue["url"], radio_catalogue(catalogue, "ES"), [],
                           national_ids=programmes)

    def populate(self, db, snapshot):
        count = super().populate(db, snapshot)
        canary_transmissions = db.execute("""
            SELECT transmission_id FROM fm_transmissions
            JOIN programmes USING (programme_id) JOIN transmitter_sites USING (site_id)
            WHERE programmes.country_code = 'ES' AND fm_transmissions.ecc = 0xE2
              AND latitude_deg BETWEEN 27.5 AND 29.5 AND longitude_deg BETWEEN -18.3 AND -13.3
        """).fetchall()
        for (transmission_id,) in canary_transmissions:
            db.execute("UPDATE fm_transmissions SET ecc = 0xE0 WHERE transmission_id = ?", (transmission_id,))
            db.execute("DELETE FROM record_sources WHERE record_type = 'fm_transmission' AND record_id = ? AND field_name = 'ecc'",
                       (transmission_id,))
            add_source(db, "fm_transmission", transmission_id, "ecc", "E0", self.country.ecc,
                       "ETSI Table 3: Canaries (Spain), Country Id E", "standard", "derived")
        self.populate_rds_examples(db, snapshot)
        return count
