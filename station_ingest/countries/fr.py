"""Join Arcom transmitter lists to official French RDS allocations."""

from base64 import b64decode
from collections import defaultdict
import csv
from datetime import date
from io import BytesIO
import json
import re
import tarfile
from urllib.parse import unquote, urljoin
from xml.etree import ElementTree

from ..html_tables import TableReader
from .fr_dab import fetch_arcom_dab
from ..dab_register import populate_sid_register
from ..matching import import_streams
from ..normalization import frequency_hz, name_key
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources
from ..wikipedia.combine import WikipediaFill


MONTHS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
FRENCH_DATE = re.compile(r"(\d{1,2})(?:er)? (" + "|".join(MONTHS) + r") (\d{4})")
TECHNICAL_FIELD = re.compile(r"(Site|Fréquence|Code PI|Code PS|Puissance)\s*:\s*(.+)")
ARCOM_HEADER = ["Diff Diffusion", "Fréq. Fréquence en MHz (bloc)", "Type Radio (type)",
                "Émetteur Site de diffusion", ""]
ARCOM_DETAIL = "/radio-et-audio-numerique/radio-fm-dab/emetteur/"


class ArcomTableReader(TableReader):
    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if self.depth == 1 and tag == "tr":
            self.detail = ""
        if self.depth == 1 and tag == "a":
            encoded = dict(attrs).get("data-action-url")
            if encoded:
                path = unquote(b64decode(encoded, validate=True).decode("utf-8"))
                if path.startswith(ARCOM_DETAIL):
                    self.detail = path

    def handle_endtag(self, tag):
        if self.depth == 1 and tag == "tr" and self.row:
            self.row.append(self.detail)
        super().handle_endtag(tag)


def programme_transmitters(source, programme, scope):
    reader = ArcomTableReader()
    reader.feed(source["content"])
    tables = [rows[1:] for _, rows in reader.tables if rows and rows[0] == ARCOM_HEADER]
    if len(tables) != 1:
        raise ValueError(f"Expected one Arcom transmitter table at {source['url']}")
    distinct = {}
    for mode, frequency, label, site, detail in tables[0]:
        if mode != "FM":
            continue
        name, _, category = label.rpartition(" (")
        if category != scope + ")" or name_key(name) != name_key(programme):
            continue
        match = re.fullmatch(r"([\d.,]+)\s*MHz", frequency)
        if not (match and site and detail):
            raise ValueError(f"Incomplete Arcom FM row at {source['url']}: {label}, {frequency}, {site}")
        hz = frequency_hz(match[1])
        distinct[(detail, hz)] = (hz, frequency, name, site, detail)
    return list(distinct.values())


def french_dates(text):
    return [date(int(year), MONTHS.index(month) + 1, int(day))
            for day, month, year in FRENCH_DATE.findall(text)]


def reading_lines(content):
    # JORF uses HTML breaks inside XML paragraphs for annex field boundaries.
    for node in content.iter("br"):
        node.tail = "\n" + (node.tail or "")
    return [" ".join(line.split()) for line in "".join(content.itertext()).splitlines() if line.strip()]


def rows_from_archive(source):
    articles = defaultdict(list)
    if source.get("encoding") != "base64":
        raise ValueError(f"Expected a compressed JORF archive from {source['url']}")
    try:
        with tarfile.open(fileobj=BytesIO(b64decode(source["content"], validate=True)), mode="r:gz") as archive:
            for member in archive:
                if not member.isfile() or not re.search(r"/JORFARTI\d+\.xml$", member.name):
                    continue
                xml = archive.extractfile(member).read()
                if b"radio temporaire" not in xml or b"RCAR" not in xml:
                    continue
                article = ElementTree.fromstring(xml)
                context = article.find("./CONTEXTE/TEXTE")
                if context is not None and context.get("nor", "").startswith("RCAR"):
                    articles[context.attrib["cid"]].append(article)
    except (OSError, EOFError, tarfile.TarError, ElementTree.ParseError) as error:
        raise ValueError(f"Could not read JORF archive {source['url']}") from error

    for decision_id, entries in articles.items():
        programme = None
        period = []
        annexes = []
        for article in entries:
            number = article.findtext("./META/META_SPEC/META_ARTICLE/NUM")
            lines = reading_lines(article.find("./BLOC_TEXTUEL/CONTENU"))
            text = " ".join(lines)
            if number == "1":
                match = re.search(r"dénommé (.+?) en modulation de fréquence", text)
                if match:
                    programme = match[1]
            elif number == "2":
                period = french_dates(text)
            elif lines and lines[0].startswith("ANNEXE"):
                fields = {}
                for line in lines[1:]:
                    match = TECHNICAL_FIELD.fullmatch(line)
                    if match:
                        field, value = match.groups()
                        if field in fields:
                            raise ValueError(f"Multiple {field} entries in {decision_id} annex")
                        fields[field] = value.rstrip(".")
                if fields:
                    annexes.append((article.findtext("./META/META_COMMUN/ID"), fields))

        for article_id, fields in annexes:
            pi = fields.get("Code PI", "")
            mhz = fields.get("Fréquence", "")
            match = re.fullmatch(r"([\d.,]+) MHz", mhz)
            if not (programme and fields.get("Site") and match and re.fullmatch(r"F[0-9A-F]{3}", pi)):
                continue
            yield decision_id, article_id, programme, period, frequency_hz(match[1]), fields


class FranceImporter:
    country_code = "FR"

    def __init__(self, root):
        config = json.loads((root / "sources/fr-jorf.json").read_text(encoding="utf-8"))
        self.archive_urls = {url.rsplit("/", 1)[1]: url for url in config["archives"]}
        with (root / "sources/fr-arcom-programmes.csv").open(encoding="utf-8", newline="") as handle:
            self.allocations = list(csv.DictReader(handle))
        self.official_urls = {**self.archive_urls, **{
            row["slug"]: config["arcom_base_url"] + row["slug"] for row in self.allocations
        }}
        self.fill = WikipediaFill(root, self.country_code)
        self.source_urls = self.official_urls
        self.pi_source = {"url": config["default_pi_source_url"], "retrieved_on": config["pi_sources_retrieved_on"]}
        self.ecc = config["ecc"]
        self.snapshot_path = root / ".cache/fr-jorf.json"
        self.output_path = root / ".cache/fr-jorf.sqlite"

    def ecc_for(self, code):
        """The country's ECC when the PI starts with the country digit, otherwise none."""
        return int(self.ecc["value"], 16) if code.upper().startswith(self.ecc["pi_prefix"]) else None

    def rows(self, snapshot):
        rows = {}
        for archive in self.archive_urls:
            source = snapshot[archive]
            for row in rows_from_archive(source):
                rows.setdefault(row[1], (row, source))
        if not rows:
            raise ValueError("No matching FM transmitter annexes in the configured JORF archives")
        return rows.values()

    def fetch_sources(self):
        snapshot = self.fill.fetch_sources(self.official_urls)
        snapshot["arcom_dab"] = fetch_arcom_dab()
        return snapshot

    def check_sources(self, snapshot):
        self.rows(snapshot)
        self.network_rows(snapshot)
        self.fill.check_sources(snapshot)

    def network_rows(self, snapshot):
        result = []
        for allocation in self.allocations:
            slug = allocation["slug"]
            if not re.fullmatch(r"F[0-9A-F]{3}", allocation["pi"]):
                raise ValueError(f"Invalid allocation PI for {slug}")
            source = snapshot[slug]
            rows = programme_transmitters(source, allocation["programme"], allocation["scope"])
            if rows:
                result.append((allocation, source, rows))
        if not result:
            raise ValueError("No Arcom FM transmitters matched to the reviewed RDS allocations")
        return result

    def populate_networks(self, db, snapshot, programmes):
        count = 0
        for allocation, source, rows in self.network_rows(snapshot):
            slug = allocation["slug"]
            name, code = rows[0][2], allocation["pi"]
            allocation_name = allocation["allocation_name"]
            pi_source = {**self.pi_source, "url": allocation["source_url"] or self.pi_source["url"]}
            pi_locator = f"RDS annex, {allocation_name}, Code PI"
            programme_id = f"fr-programme-{slug}"
            aliases = [allocation_name] if name_key(name) != name_key(allocation_name) else []
            if slug == "france-info":
                aliases = ["franceinfo"]
            if slug.startswith("ici-"):
                aliases.append(f"France Bleu {name.split(' ', 1)[1]}")
            aliases.extend({
                "ici-bearn-bigorre": ["France Bleu Béarn"],
                "ici-normandie-calvados-orne": ["France Bleu Basse Normandie"],
                "ici-normandie-seine-maritime-eure": ["France Bleu Haute Normandie"],
            }.get(slug, []))
            if " et " in name.lower():
                aliases.append(re.sub(r"\bet\b", "&", name, flags=re.I))
            if " & " in name:
                aliases.append(name.replace(" & ", " et "))
            programmes[programme_id] = {"name": name, "aliases": aliases}
            db.execute("""
                INSERT INTO programmes (programme_id, name, country_code, aliases)
                VALUES (?, ?, 'FR', ?)
            """, (programme_id, name, json.dumps(aliases, ensure_ascii=False)))
            add_source(db, "programme", programme_id, "name", name, source, "Arcom FM transmitter table")

            sites = set()
            for hz, frequency, _, site, detail in rows:
                detail_source = {**source, "url": urljoin(source["url"], detail)}
                site_slug = detail.rsplit("/", 1)[1]
                site_id = f"fr-site-{site_slug}"
                transmission_id = f"fr-fm-{site_slug}-{hz}"
                locator = f"FM transmitter table, {site}, {frequency}"
                if site_id not in sites:
                    db.execute("INSERT INTO transmitter_sites (site_id, name, country_code) VALUES (?, ?, 'FR')",
                               (site_id, site))
                    add_source(db, "transmitter_site", site_id, "name", site, detail_source, "Arcom transmitter site")
                    sites.add(site_id)
                ecc_value = self.ecc_for(code)
                db.execute("""
                    INSERT INTO fm_transmissions (
                        transmission_id, programme_id, site_id, frequency_hz, pi, ecc,
                        ecc_origin, pi_verification, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'unverified', 'active')
                """, (transmission_id, programme_id, site_id, hz, int(code, 16), ecc_value,
                      "derived" if ecc_value is not None else None))
                for field, raw in (("frequency_hz", frequency), ("programme_id", name), ("site_id", site)):
                    add_source(db, "fm_transmission", transmission_id, field, raw, source, locator)
                add_source(db, "fm_transmission", transmission_id, "pi", code, pi_source, pi_locator)
                if ecc_value is not None:
                    add_source(db, "fm_transmission", transmission_id, "ecc", self.ecc["value"],
                               self.ecc, self.ecc["locator"], "standard", "derived")
                count += 1
        return count

    def populate(self, db, snapshot):
        rows = self.rows(snapshot)
        catalogue = snapshot["radio_browser"]
        stations = radio_catalogue(catalogue, self.country_code)
        programmes = {}

        for (decision, article, name, period, hz, fields), archive in rows:
            source = {**archive, "url": f"https://www.legifrance.gouv.fr/jorf/id/{decision}"}
            locator = f"Technical annex {article}"
            programme_id = f"fr-programme-{decision.lower()}"
            site_id = f"fr-site-{article.lower()}"
            transmission_id = f"fr-fm-{article.lower()}"
            site, code = fields["Site"], fields["Code PI"]
            if programme_id not in programmes:
                programmes[programme_id] = {"name": name, "aliases": []}
                db.execute("INSERT INTO programmes (programme_id, name, country_code) VALUES (?, ?, 'FR')",
                           (programme_id, name))
                add_source(db, "programme", programme_id, "name", name, source, "Article 1, authorized service")
            db.execute("INSERT INTO transmitter_sites (site_id, name, country_code) VALUES (?, ?, 'FR')",
                       (site_id, site))
            add_source(db, "transmitter_site", site_id, "name", site, source, f"{locator}, Site")

            end = period[1] if len(period) == 2 else None
            status = "former" if end and end < date.fromisoformat(archive["retrieved_on"]) else "unknown"
            ecc_value = self.ecc_for(code)
            db.execute("""
                INSERT INTO fm_transmissions (
                    transmission_id, programme_id, site_id, frequency_hz, pi, ecc,
                    ecc_origin, pi_verification, rds_ps, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'verified', ?, ?)
            """, (transmission_id, programme_id, site_id, hz, int(code, 16), ecc_value,
                  "derived" if ecc_value is not None else None, fields.get("Code PS"), status))
            for field, raw, label in (
                ("frequency_hz", fields["Fréquence"], "Fréquence"), ("pi", code, "Code PI"),
                ("rds_ps", fields.get("Code PS"), "Code PS"), ("site_id", site, "Site"),
                (None, fields.get("Puissance"), "Puissance"),
            ):
                if raw:
                    add_source(db, "fm_transmission", transmission_id, field, raw, source, f"{locator}, {label}")
            add_source(db, "fm_transmission", transmission_id, "programme_id", name, source, "Article 1")
            if period:
                add_source(db, "fm_transmission", transmission_id, "status", " – ".join(map(str, period)),
                           source, "Article 2, authorization period")
            if ecc_value is not None:
                add_source(db, "fm_transmission", transmission_id, "ecc", self.ecc["value"],
                           self.ecc, self.ecc["locator"], "standard", "derived")

        count = len(rows) + self.populate_networks(db, snapshot, programmes)
        validate_fm_sources(db, self.country_code, count, ("frequency_hz", "pi", "programme_id", "site_id"))
        added = self.fill.apply(db, snapshot, programmes)
        if "arcom_dab" in snapshot:
            registry = json.loads(snapshot["arcom_dab"]["content"])
            records = [(row["sid"], row["name"], row, "DAB+ service signalling") for row in registry["records"]]
            populate_sid_register(db, "FR", programmes, records, self.ecc)
        import_streams(db, programmes, catalogue["url"], stations, [])
        if added:
            validate_fm_sources(db, self.country_code, count + added, ("frequency_hz", "pi", "programme_id"))
        return count + added
