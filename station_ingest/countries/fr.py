"""Import exact FM assignments from JORF technical annexes."""

from base64 import b64decode
from collections import defaultdict
from datetime import date
from io import BytesIO
import json
import re
import tarfile
from xml.etree import ElementTree

from ..matching import import_streams
from ..normalization import frequency_hz
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources


MONTHS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
FRENCH_DATE = re.compile(r"(\d{1,2})(?:er)? (" + "|".join(MONTHS) + r") (\d{4})")
TECHNICAL_FIELD = re.compile(r"(Site|Fréquence|Code PI|Code PS|Puissance)\s*:\s*(.+)")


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
        self.source_urls = {url.rsplit("/", 1)[1]: url for url in config["archives"]}
        self.ecc = config["ecc"]
        self.snapshot_path = root / ".cache/fr-jorf.json"
        self.output_path = root / ".cache/fr-jorf.sqlite"

    def rows(self, snapshot):
        rows = {}
        for archive in self.source_urls:
            source = snapshot[archive]
            for row in rows_from_archive(source):
                rows.setdefault(row[1], (row, source))
        if not rows:
            raise ValueError("No matching FM transmitter annexes in the configured JORF archives")
        return rows.values()

    def check_sources(self, snapshot):
        self.rows(snapshot)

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
            db.execute("""
                INSERT INTO fm_transmissions (
                    transmission_id, programme_id, site_id, frequency_hz, pi, ecc,
                    ecc_origin, pi_verification, rds_ps, status
                ) VALUES (?, ?, ?, ?, ?, ?, 'derived', 'verified', ?, ?)
            """, (transmission_id, programme_id, site_id, hz, int(code, 16), int(self.ecc["value"], 16),
                  fields.get("Code PS"), status))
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
            add_source(db, "fm_transmission", transmission_id, "ecc", self.ecc["value"],
                       self.ecc, self.ecc["locator"], "standard", "derived")

        import_streams(db, programmes, catalogue["url"], stations, [])
        validate_fm_sources(db, self.country_code, len(rows), ("frequency_hz", "pi", "programme_id", "site_id"))
        return len(rows)
