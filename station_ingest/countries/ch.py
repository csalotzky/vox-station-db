"""Join BAKOM FM licence annexes to the current transmitter register."""

from collections import defaultdict
import json
from math import dist
import re

from ..matching import import_streams
from ..normalization import frequency_hz, name_key
from ..pdf_tables import read_pages
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources
from ..wikipedia.combine import WikipediaFill


SITE_LINE = re.compile(r"(.+) ([A-Z0-9]{4}) ([\d.]+) MHz \d{2}\.\d{2}\.\d{4}")
COORDINATES = re.compile(r"""(\d+)° (\d+)' (\d+)" E / (\d+)° (\d+)' (\d+)" N""")
POLARIZATION = {"Horizontal": "H", "Vertikal": "V", "Horizontale": "H", "Verticale": "V"}
HEADING = ("Datenblatt zur technischen Verbreitung", "Fiche technique de transmission")
FIELDS = {
    "code": ("Code des Sendestandortes", "Code du site"),
    "country": ("Standortland", "Pays"),
    "position": ("Geographische Koordinaten", "Coordonnées géographiques"),
    "grid": ("Geographische Koordinaten (Schweiz)", "Coordonnées géographiques (suisses)"),
    "elevation": ("Standorthöhe über Meer", "Altitude au-dessus du niveau de la mer"),
    "height": ("Antennenhöhe über Boden", "Hauteur physique de l‘antenne"),
    "mhz": ("Zugeteilte Frequenz", "Fréquence assignée"),
    "pi": ("RDS PI-Codes / - Regionalisierung", "Code PI RDS / - Régional"),
    "programme": ("Name des verbreiteten Programms", "Nom du programme radio"),
    "erp": ("Maximale äquivalente Strahlungsleistung (ERP)", "Puissance apparente rayonnée maximale (PAR)"),
    "polarization": ("Polarisation", "Polarisation"),
}


def regular_sites(pages):
    indexed = {}
    regular = False
    for lines in pages:
        if any(heading in lines for heading in HEADING):
            break
        for line in lines:
            if line in {"UKW-Sender", "OUC"}:
                regular = True
            elif re.search(r"Notfall|tunnel|secours", line, re.I):
                regular = False
            if regular and (match := SITE_LINE.fullmatch(line)):
                site, code, mhz = match.groups()
                indexed[code, frequency_hz(mhz)] = site
    return indexed


def technical_fields(lines):
    # Radio 32 renders the first block column-first. Other PDFs interleave labels and values.
    if "Code des Sendestandortes" in lines and "Name des verbreiteten Programms" in lines:
        first = lines.index("Code des Sendestandortes")
        last = lines.index("Name des verbreiteten Programms") + 1
        lines = [*lines[:first], *[f"{label} {value}" for label, value
                 in zip(lines[first:last], lines[last:last + last - first], strict=True)],
                 *lines[last + last - first:]]
    return {
        key: value
        for line in lines
        for key, labels in FIELDS.items()
        for label in set(labels)
        if line.startswith(label + " ") and (value := line[len(label) + 1:])
        and (key != "position" or COORDINATES.fullmatch(value))
    }


def parse_annex(source, programme_aliases):
    pages = [[" ".join(line.split()) for line in page.splitlines() if line.strip()] for page in read_pages(source)]
    indexed = regular_sites(pages)
    if not indexed:
        raise ValueError(f"No regular FM transmitter index in {source['url']}")
    by_name = {name_key(alias): name for name, aliases in programme_aliases.items() for alias in (name, *aliases)}
    rows = []
    for number, lines in enumerate(pages, 1):
        if not any(heading in lines for heading in HEADING):
            continue
        row = technical_fields(lines)
        raw_mhz = row.get("mhz", "")
        if not re.fullmatch(r"[\d.]+ MHz", raw_mhz):
            continue
        hz = frequency_hz(raw_mhz.removesuffix(" MHz"))
        site = indexed.get((row.get("code"), hz))
        programme = by_name.get(name_key(row.get("programme", "")))
        if not site or not programme or not re.fullmatch(r"4[0-9A-F]{3} /", row.get("pi", "")):
            continue
        position = COORDINATES.fullmatch(row.get("position", ""))
        grid = re.fullmatch(r"(\d+) / (\d+)", row.get("grid", ""))
        country = {"SUI": "CH", "F": "FR"}.get(row.get("country"))
        if not position or not grid or country is None:
            continue
        lon_d, lon_m, lon_s, lat_d, lat_m, lat_s = map(int, position.groups())
        rows.append({
            **row, "programme": programme, "site": site, "page": number, "hz": hz,
            "grid": tuple(map(int, grid.groups())), "site_country": country,
            "longitude": lon_d + lon_m / 60 + lon_s / 3600, "latitude": lat_d + lat_m / 60 + lat_s / 3600,
        })
    if not rows:
        raise ValueError(f"No recognised regular FM sheets in {source['url']}")
    return rows


def reconcile(annex, register):
    matches = defaultdict(dict)
    for feature in register["features"]:
        props = feature["properties"]
        coordinates = feature["geometry"]["coordinates"]
        columns = (props[key].split(",") for key in ("program", "service", "freqchan"))
        for name, service, frequency in zip(*columns, strict=True):
            if service == "RADIO" and frequency.endswith(" MHz"):
                key = name_key(name), name_key(props["name"]), frequency_hz(frequency.removesuffix(" MHz"))
                matches[key][props["id"]] = (props, coordinates)
    joined = defaultdict(list)
    for row in annex:
        key = name_key(row["programme"]), name_key(row["site"]), row["hz"]
        close = [props for props, coordinates in matches[key].values() if dist(row["grid"], coordinates) <= 100]
        if len(close) == 1:
            joined[(row["programme"], close[0]["id"], row["hz"])].append((row, close[0]))
    result = []
    for variants in joined.values():
        if len({row["pi"] for row, _ in variants}) == 1:
            result.append(variants[0])
    return result


def scalar(raw, unit):
    match = re.fullmatch(rf"(\d+(?:\.\d+)?) {unit}", raw or "")
    return float(match[1]) if match else None


class SwitzerlandImporter:
    country_code = "CH"

    def __init__(self, root):
        self.config = json.loads((root / "sources/ch-bakom.json").read_text(encoding="utf-8"))
        self.licences = [
            {"id": "licence", "url": self.config["licence_url"], "edition": "2021-02-10",
             "programmes": {self.config["programme"]: self.config["aliases"]}},
            *self.config["additional_licences"],
        ]
        self.official_urls = {"register": self.config["register_url"], **{
            licence["id"]: licence["url"] for licence in self.licences
        }}
        self.fill = WikipediaFill(root, self.country_code)
        self.source_urls = {**self.official_urls, **self.fill.source_urls}
        self.snapshot_path = root / ".cache/ch-bakom.json"
        self.output_path = root / ".cache/ch-bakom.sqlite"

    def rows(self, snapshot):
        historic = []
        for licence in self.licences:
            source = snapshot[licence["id"]]
            historic.extend({**row, "source": source, "edition": licence["edition"]}
                            for row in parse_annex(source, licence["programmes"]))
        rows = reconcile(historic, json.loads(snapshot["register"]["content"]))
        if not rows:
            raise ValueError("No BAKOM licence transmitters match the current register")
        return rows

    def fetch_sources(self):
        return self.fill.fetch_sources(self.official_urls)

    def check_sources(self, snapshot):
        self.rows(snapshot)
        self.fill.check_sources(snapshot)

    def populate(self, db, snapshot):
        rows = self.rows(snapshot)
        catalogue = snapshot["radio_browser"]
        stations = radio_catalogue(catalogue, self.country_code)
        aliases = {name: aliases for licence in self.licences for name, aliases in licence["programmes"].items()}
        programmes, sites = {}, set()
        ecc = self.config["ecc"]

        for row, registered in rows:
            name, source = row["programme"], row["source"]
            licence = {**source, "url": f"{source['url']}#page={row['page']}"}
            page = f"{row['edition']}, technical sheet, page {row['page']}, {row['code']}"
            programme_id = "ch-programme-" + name_key(name).replace(" ", "-")
            site_id = f"ch-site-{row['code'].lower()}"
            transmission_id = (f"ch-fm-{row['code'].lower()}-{row['hz']}" if name == "Sunshine Radio"
                               else f"{programme_id}-{row['code'].lower()}-{row['hz']}")
            if programme_id not in programmes:
                programmes[programme_id] = {"name": name, "aliases": aliases[name]}
                db.execute("INSERT INTO programmes (programme_id, name, country_code, aliases) VALUES (?, ?, 'CH', ?)",
                           (programme_id, name, json.dumps(aliases[name])))
                add_source(db, "programme", programme_id, "name", row["programme"], licence, f"{page}, programme")
            if site_id not in sites:
                db.execute("""
                    INSERT INTO transmitter_sites (site_id, name, country_code, latitude_deg, longitude_deg, elevation_m)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (site_id, row["site"], row["site_country"], row["latitude"], row["longitude"],
                      scalar(row.get("elevation"), "m")))
                for field, raw, label in (
                    ("name", row["site"], "site"), ("latitude_deg", row["position"], "geographical coordinates"),
                    ("longitude_deg", row["position"], "geographical coordinates"),
                    ("elevation_m", row.get("elevation"), "site elevation"),
                ):
                    if raw:
                        add_source(db, "transmitter_site", site_id, field, raw, licence, f"{page}, {label}")
                sites.add(site_id)

            code = row["pi"].split()[0]
            ecc_value = int(ecc["value"], 16) if code.startswith(ecc["pi_prefix"]) else None
            db.execute("""
                INSERT INTO fm_transmissions (
                    transmission_id, programme_id, site_id, frequency_hz, pi, ecc, ecc_origin,
                    pi_verification, erp_max_w, polarization, antenna_height_agl_m, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'unverified', ?, ?, ?, 'active')
            """, (transmission_id, programme_id, site_id, row["hz"], int(code, 16), ecc_value,
                  "derived" if ecc_value is not None else None, scalar(row.get("erp"), "Watt"),
                  POLARIZATION.get(row.get("polarization")), scalar(row.get("height"), "m")))
            for field, value, label in (
                ("frequency_hz", row["mhz"], "assigned frequency"), ("pi", row["pi"], "RDS PI"),
                ("programme_id", name, "programme"), ("site_id", row["site"], "site"),
                ("erp_max_w", row.get("erp"), "licensed maximum ERP"), ("polarization", row.get("polarization"), "polarization"),
                ("antenna_height_agl_m", row.get("height"), "antenna height"),
            ):
                if value:
                    add_source(db, "fm_transmission", transmission_id, field, value, licence, f"{page}, {label}")
            if ecc_value is not None:
                add_source(db, "fm_transmission", transmission_id, "ecc", ecc["value"],
                           ecc, ecc["locator"], "standard", "derived")
            add_source(db, "fm_transmission", transmission_id, "status", f"{name}, {row['mhz']}",
                       snapshot["register"], f"BAKOM feature {registered['id']}, {registered['name']}",
                       evidence_type="reported")
        validate_fm_sources(db, self.country_code, len(rows), ("frequency_hz", "pi", "programme_id", "site_id", "status"))
        added = self.fill.apply(db, snapshot, programmes)
        import_streams(db, programmes, catalogue["url"], stations, [], national_ids=programmes)
        if added:
            validate_fm_sources(db, self.country_code, len(rows) + added, ("frequency_hz", "pi", "programme_id"))
        return len(rows) + added
