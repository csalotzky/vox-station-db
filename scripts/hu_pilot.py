"""Build the Hungarian FM database from NMHH and Radio Browser snapshots."""

import argparse
from collections import defaultdict
from contextlib import closing, contextmanager
import csv
from datetime import datetime, timezone
from decimal import Decimal
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import unicodedata
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import UUID


ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "sources"
CATALOGUES = (
    "https://de1.api.radio-browser.info/json/stations/bycountrycodeexact/HU",
    "https://de2.api.radio-browser.info/json/stations/bycountrycodeexact/HU",
)
FM_LABEL = re.compile(r"(?<![\w.,])((?:8[7-9]|9\d|10[0-8])[.,]\d)(?!\d)(?:\s*mhz\b)?", re.I)


@contextmanager
def temporary_sibling(target):
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix=f".{target.name}.",
                                     delete=False) as handle:
        temporary = Path(handle.name)
    try:
        yield temporary
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def download(url):
    request = Request(url, headers={"User-Agent": "vox-station-db/hu-pilot (github.com/csalotzky/vox-station-db)"})
    with urlopen(request, timeout=20) as response:
        return {
            "url": response.url,
            "retrieved_on": datetime.now(timezone.utc).date().isoformat(),
            "content": response.read().decode(response.headers.get_content_charset() or "utf-8-sig"),
        }


def radio_catalogue(source):
    rows = json.loads(source["content"])
    if not isinstance(rows, list) or not rows or any(
        not isinstance(row, dict) or row.get("countrycode") != "HU" or not row.get("stationuuid")
        for row in rows
    ):
        raise ValueError(f"Invalid Hungarian catalogue from {source['url']}")
    return rows


def fetch(config, snapshot_path, pilot_only):
    snapshot = {
        key: download(url) for key, url in config["registers"].items()
    }
    for url in CATALOGUES:
        try:
            snapshot["radio_browser"] = download(url)
            catalogue = radio_catalogue(snapshot["radio_browser"])
            break
        except (OSError, ValueError) as error:
            print(f"{url}: {error}", file=sys.stderr)
    else:
        raise ValueError("No Radio Browser mirror returned the Hungarian catalogue")

    select_transmissions(config, snapshot, pilot_only)
    with temporary_sibling(snapshot_path) as temporary:
        temporary.write_text(json.dumps(snapshot, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Cached {len(config['registers'])} NMHH registers and {len(catalogue)} Radio Browser records in {snapshot_path}")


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


def name_key(text):
    letters = unicodedata.normalize("NFKD", text.casefold())
    return " ".join(re.findall(r"[a-z0-9]+", "".join(
        letter for letter in letters if not unicodedata.combining(letter)
    )))


def frequency_hz(mhz):
    hz = Decimal(mhz.replace(",", ".")) * 1_000_000
    if hz != hz.to_integral_value() or not 87_500_000 <= hz <= 108_000_000:
        raise ValueError(f"Invalid FM frequency: {mhz}")
    return int(hz)


def register_rows(html, columns):
    reader = TableReader()
    reader.feed(html)
    required = {"row", "site", "mhz", "pi", "polarization"}
    for caption, rows in reader.tables:
        if not rows:
            continue
        indexes = {
            field: i for i, label in enumerate(rows[0])
            for field, names in columns.items() if label in names
        }
        if not required <= indexes.keys():
            continue
        for cells in rows[1:]:
            if max(indexes.values()) >= len(cells):
                raise ValueError(f"Incomplete row in table {caption!r}: {cells}")
            row = {field: cells[i] for field, i in indexes.items()}
            row.setdefault("programme", caption)
            if not row["programme"]:
                raise ValueError(f"Missing programme name in {caption!r}, row {row['row']}")
            row["caption"] = caption
            row["frequency_hz"] = frequency_hz(row["mhz"])
            yield row


def select_transmissions(config, snapshot, pilot_only):
    rows = defaultdict(list)
    for register in config["registers"]:
        source_rows = list(register_rows(snapshot[register]["content"], config["columns"]))
        if not source_rows:
            raise ValueError(f"No FM table parsed from {snapshot[register]['url']}")
        for row in source_rows:
            key = (register, name_key(row["programme"]), name_key(row["site"]), row["frequency_hz"])
            rows[key].append(row)

    selected, errors = [], []
    for target in config["transmissions"]:
        programme = config["programmes"][target["programme_id"]]
        key = (target["register"], name_key(programme["name"]), name_key(target["site"]), target["frequency_hz"])
        matches = rows.get(key, [])
        if len(matches) != 1:
            errors.append(f"{programme['name']}, {target['site']}, {target['frequency_hz']} Hz: {len(matches)} rows")
        else:
            selected.append((target, matches[0]))
    if errors:
        raise ValueError("Expected one NMHH row per selection:\n" + "\n".join(errors))
    programmes = dict(config["programmes"])
    if pilot_only:
        return selected, programmes

    def service_key(row):
        return name_key(row["programme"]), row["pi"].upper()

    reviewed_ids = {}
    pilot_keys = set()
    for target, row in selected:
        reviewed_ids[service_key(row)] = target["programme_id"]
        pilot_keys.add((target["register"], name_key(row["programme"]), name_key(row["site"]),
                        row["frequency_hz"]))

    hir_regions = {
        name_key(site): region
        for region in config["hir_fm"]["regions"] for site in region["sites"]
    }
    for key, matches in rows.items():
        if key in pilot_keys:
            continue
        register = key[0]
        for row in matches:
            name, pi = service_key(row)
            programme_id = reviewed_ids.get((name, pi), f"hu-{name.replace(' ', '-')}-{pi.lower()}")
            region = {}
            if compact(radio_label(row["programme"])) == "hirfm":
                region = hir_regions.get(name_key(row["site"]), {})
                programme_id += f"-{name_key(' / '.join(region.get('sites', [row['site']]))).replace(' ', '-')}"
            programmes.setdefault(programme_id, {
                "name": row["programme"],
                "aliases": config["aliases_by_name"].get(row["programme"], []),
                "hir_region": region,
            })
            # NMHH often gives a locality only. Keep nominal sites per service until
            # evidence identifies a shared physical facility.
            site_id = f"hu-{register}-{name_key(row['site']).replace(' ', '-')}-{row['frequency_hz']}"
            if len(matches) > 1:
                site_id += f"-{pi.lower()}-{row['row']}"
            selected.append(({
                "register": register, "programme_id": programme_id,
                "site_id": site_id,
            }, row))
    return selected, programmes


def csv_rows(filename):
    with (SOURCES / filename).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def add_source(db, record_type, record_id, field, value, source, locator,
               source_type="authority", evidence_type="assignment"):
    source_id = f"{record_type}:{record_id}:{field}:{source['url']}:{locator}"
    db.execute("""
        INSERT INTO record_sources (
            source_ref_id, record_type, record_id, field_name, source_value, source_type,
            evidence_type, source_url, retrieved_on, locator
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (source_id, record_type, record_id, field, value, source_type,
          evidence_type, source["url"], source["retrieved_on"], locator))


def import_fm(db, config, snapshot, selected, programmes):
    seen_programmes = set()
    for target, row in selected:
        programme_id, site_id = target["programme_id"], target["site_id"]
        transmission_id = f"{site_id}-{row['frequency_hz']}"
        source = snapshot[target["register"]]
        locator = f"Row {row['row']}"
        if row["caption"]:
            locator = f"{row['caption']}, {locator}"
        if programme_id not in seen_programmes:
            programme = programmes[programme_id]
            aliases = json.dumps(programme["aliases"], ensure_ascii=False)
            region = programme.get("hir_region", {})
            region_label = " / ".join(region["sites"]) if region else None
            db.execute("""
                INSERT INTO programmes (programme_id, name, country_code, aliases, region)
                VALUES (?, ?, 'HU', ?, ?)
            """, (programme_id, row["programme"], aliases, region_label))
            add_source(db, "programme", programme_id, "name", row["programme"], source, locator)
            if region:
                network = config["hir_fm"]
                player = {"url": network["source_url"], "retrieved_on": network["retrieved_on"]}
                place = f"Official player, {region_label} selector"
                add_source(db, "programme", programme_id, "region", region_label, player,
                           place, "broadcaster", "reported")
                add_source(db, "programme", programme_id, None, region["url"], player,
                           place, "broadcaster", "reported")
            seen_programmes.add(programme_id)

        db.execute("INSERT INTO transmitter_sites (site_id, name, country_code) VALUES (?, ?, 'HU')",
                   (site_id, row["site"]))
        add_source(db, "transmitter_site", site_id, "name", row["site"], source, locator)
        ecc = config["ecc"]
        pi_text = row["pi"].upper()
        if not re.fullmatch(r"[0-9A-F]{4}", pi_text) or not pi_text.startswith(ecc["pi_prefix"]):
            raise ValueError(f"Invalid Hungarian PI {row['pi']!r} in {locator}")
        if row["polarization"] not in {"H", "V", "M"}:
            raise ValueError(f"Invalid polarization {row['polarization']!r} in {locator}")
        erp = row.get("erp_max_w")
        db.execute("""
            INSERT INTO fm_transmissions (
                transmission_id, programme_id, site_id, frequency_hz, pi, ecc,
                ecc_origin, pi_verification, erp_max_w, polarization, status
            ) VALUES (?, ?, ?, ?, ?, ?, 'derived', 'verified', ?, ?, 'active')
        """, (transmission_id, programme_id, site_id, row["frequency_hz"], int(pi_text, 16),
              int(ecc["value"], 16), float(erp.replace(",", ".")) if erp else None,
              row["polarization"]))
        fields = {"frequency_hz": f"{row['mhz']} MHz", "pi": row["pi"],
                  "polarization": row["polarization"], "programme_id": row["programme"],
                  "status": "Listed with a valid radio licence"}
        if erp:
            fields["erp_max_w"] = f"{erp} W"
        for field, value in fields.items():
            add_source(db, "fm_transmission", transmission_id, field, value, source, locator)
        add_source(db, "fm_transmission", transmission_id, "ecc", ecc["value"],
                   ecc, ecc["locator"], "standard", "derived")


def apply_supplement(db):
    updates = {
        ("fm_transmission", "erp_max_w"): ("fm_transmissions", "transmission_id"),
        ("transmitter_site", "name"): ("transmitter_sites", "site_id"),
        ("transmitter_site", "latitude_deg"): ("transmitter_sites", "site_id"),
        ("transmitter_site", "longitude_deg"): ("transmitter_sites", "site_id"),
        ("programme", "website_url"): ("programmes", "programme_id"),
    }
    for row in csv_rows("hu-pilot-supplement.csv"):
        kind, record_id, field = row["record_type"], row["record_id"], row["field_name"]
        if field:
            table, key = updates[kind, field]
            where = f"{key} = ?"
            if field == "erp_max_w":
                where += " AND erp_max_w IS NULL"
            db.execute(f"UPDATE {table} SET {field} = ? WHERE {where}", (row["value"], record_id))
        source = {"url": row["source_url"], "retrieved_on": row["retrieved_on"]}
        add_source(db, kind, record_id, field or None, row["source_value"], source,
                   row["locator"], row["source_type"], row["evidence_type"])


def radio_label(label):
    stripped = FM_LABEL.sub("", label)
    if stripped != label:
        stripped = re.sub(r"^\W*és\b", "", stripped, flags=re.I)
    return name_key(stripped)


def compact(label):
    return label.replace(" ", "")


def label_frequencies(label):
    return {int(Decimal(match[1].replace(",", ".")) * 1_000_000) for match in FM_LABEL.finditer(label)}


def catalogue_labels(label, locations):
    """Keep place qualifiers and expand labels such as 'Hír FM - Eger / Gyöngyös'."""
    yield radio_label(label)
    first, *others = label.split("/")
    if others and all(name_key(other) in locations for other in others):
        prefix = radio_label(first)
        yield prefix
        for location in locations:
            if prefix.endswith(f" {location}"):
                brand = prefix.removesuffix(f" {location}")
                for other in others:
                    yield f"{brand} {name_key(other)}"

    left, dash, right = label.partition("-")
    if dash:
        prefix, suffix = radio_label(left), name_key(right)
        if any(prefix.endswith(f" {site}") and suffix.startswith(f"{site} ") for site in locations):
            yield prefix


def catalogue_candidates(programme, sites, frequencies, stations_by_label):
    candidates = {}
    labels = [programme["name"], *programme["aliases"]]
    programme_frequencies = frequencies.union(*(label_frequencies(label) for label in labels))
    for label in labels:
        base = radio_label(label)
        names = {compact(base): "Normalized programme name or alias"}
        for site in sites:
            if base.startswith(f"{site} "):
                by_site = [f"{base.removeprefix(site + ' ')} {site}"]
            elif base.endswith(f" {site}"):
                by_site = [f"{site} {base.removesuffix(' ' + site)}"]
            else:
                by_site = [f"{base} {site}", f"{site} {base}"]
            for name in by_site:
                names.setdefault(compact(name), "Programme name and locality")
        for name, reason in names.items():
            for station in stations_by_label[name]:
                # When a directory label names a frequency, require a frequency
                # from the NMHH rows or one of the programme's labels.
                listed = station["label_frequencies"]
                if not listed or listed & programme_frequencies:
                    candidates.setdefault(station["stationuuid"], (station, reason, None))
    return candidates


def stream_key(url):
    parts = urlsplit(url)
    host = parts.hostname or ""
    if host.endswith(".rcs.revma.com"):
        return "rcs.revma.com", None, parts.path.rstrip("/")
    return host, parts.port, parts.path.rstrip("/")


def stream_url_candidates(stations, urls, reason, evidence):
    keys = {stream_key(url) for url in urls}
    return {
        station["stationuuid"]: (station, reason, evidence)
        for station in stations
        if any(stream_key(station[field]) in keys for field in ("url", "url_resolved"))
    }


def hir_fm_candidates(network, region, stations):
    """Prefer a published local feed and otherwise offer the designated network stream."""
    local = stream_url_candidates(
        stations, [region["url"]], "Hír FM player lists this stream for the transmitter's area",
        network["source_url"],
    ) if region else {}
    return local or stream_url_candidates(
        stations, [network["central_url"]],
        "Hír FM network fallback: no Radio Browser UUID for the local stream", network["source_url"],
    )


def import_streams(db, programmes, source, config, national_ids):
    stations_by_name = defaultdict(list)
    stations_by_uuid = {}
    locations = defaultdict(set)
    frequencies = defaultdict(set)
    for programme_id, site, hz in db.execute("""
        SELECT programme_id, name, frequency_hz
        FROM fm_transmissions JOIN transmitter_sites USING (site_id)
    """):
        locations[programme_id].add(name_key(site))
        frequencies[programme_id].add(hz)
    all_sites = sorted(set().union(*locations.values()), key=lambda site: (-len(site), site))
    stations = radio_catalogue(source)
    for station in stations:
        station["label_frequencies"] = label_frequencies(station["name"])
        for label in sorted(set(catalogue_labels(station["name"], all_sites))):
            stations_by_name[compact(label)].append(station)
        stations_by_uuid[station["stationuuid"]] = station

    reviews = defaultdict(dict)
    for row in csv_rows("hu-pilot-stream-reviews.csv"):
        review_uuid = row["radio_browser_uuid"]
        reviews[row["programme_id"]][review_uuid] = row

    api_root = source["url"].split("/json/", 1)[0]
    unmatched = 0
    for programme_id, programme in programmes.items():
        sites = locations[programme_id]
        official = config["official_streams"].get(programme_id)
        if official:
            player = {"url": official["source_url"], "retrieved_on": official["retrieved_on"]}
            db.execute("UPDATE programmes SET website_url = ? WHERE programme_id = ?",
                       (official["source_url"], programme_id))
            add_source(db, "programme", programme_id, "website_url", official["source_url"],
                       player, official["locator"], "broadcaster", "reported")
            add_source(db, "programme", programme_id, None, official["url"],
                       player, official["locator"], "broadcaster", "reported")
            candidates = stream_url_candidates(stations, [official["url"]],
                                               "URL published by the station's player", official["source_url"])
        elif compact(radio_label(programme["name"])) == "hirfm":
            candidates = hir_fm_candidates(config["hir_fm"], programme["hir_region"], stations)
        else:
            localities = sites if programme_id not in national_ids else ()
            candidates = catalogue_candidates(programme, localities, frequencies[programme_id], stations_by_name)
        for uuid in reviews[programme_id]:
            if uuid in stations_by_uuid:
                candidates.setdefault(uuid, (stations_by_uuid[uuid], "Previously reviewed UUID", None))
            else:
                print(f"Review needed: {programme['name']} UUID {uuid} is absent from the catalogue")

        if not candidates:
            unmatched += 1
        for uuid, (station, reason, evidence) in sorted(candidates.items()):
            if str(UUID(uuid)) != uuid:
                raise ValueError(f"Invalid Radio Browser UUID: {uuid}")
            review = reviews[programme_id].get(uuid)
            stream = station["url_resolved"] or station["url"]
            status, rank, reviewed_on = "candidate", None, None
            evidence = evidence or f"{api_root}/json/stations/byuuid/{uuid}"
            notes = f"{reason}. Radio Browser name: {station['name']}"
            if review and review["stream_url"] == stream:
                status, rank = review["status"], int(review["rank"]) if review["rank"] else None
                reviewed_on, evidence, notes = review["reviewed_on"], review["evidence_url"], review["notes"]
            elif review:
                print(f"Review needed: {programme['name']} UUID {uuid} changed URL")
                notes += f". Reviewed URL: {review['stream_url']}"
            db.execute("""
                INSERT INTO stream_matches (
                    programme_id, radio_browser_uuid, rank, status, reviewed_on,
                    evidence_url, stream_url, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (programme_id, uuid, rank, status, reviewed_on, evidence, stream, notes))
    print(f"No Radio Browser candidate for {unmatched} of {len(programmes)} programmes")


def compare_streams(db, output):
    if not output.is_file():
        return
    query = "SELECT programme_id, radio_browser_uuid, stream_url FROM stream_matches"
    with closing(sqlite3.connect(output.resolve().as_uri() + "?mode=ro", uri=True)) as prior:
        old = {(programme, uuid): url for programme, uuid, url in prior.execute(query)}
    new = {(programme, uuid): url for programme, uuid, url in db.execute(query)}
    for (programme, uuid), url in old.items():
        key = programme, uuid
        if key not in new:
            print(f"Catalogue match removed: {programme} {uuid}")
        elif new[key] != url:
            print(f"Catalogue URL changed: {programme} {uuid}")


def validate(db, expected_count):
    transmissions = db.execute("SELECT COUNT(*) FROM fm_overview").fetchone()[0]
    has_missing_sources = db.execute("""
        SELECT transmission_id FROM fm_transmission_sources
        GROUP BY transmission_id
        HAVING COUNT(DISTINCT CASE WHEN record_type = 'fm_transmission'
            AND field_name IN ('frequency_hz', 'pi', 'ecc', 'polarization', 'programme_id')
            THEN field_name END) <> 5
        OR COUNT(CASE WHEN record_type = 'programme' AND field_name = 'name' THEN 1 END) = 0
        OR COUNT(CASE WHEN record_type = 'transmitter_site' AND field_name = 'name' THEN 1 END) = 0
    """).fetchone()
    sourced_transmissions = db.execute("""
        SELECT COUNT(DISTINCT transmission_id) FROM fm_transmission_sources
    """).fetchone()[0]
    if (transmissions != expected_count or sourced_transmissions != transmissions
            or has_missing_sources or db.execute("PRAGMA foreign_key_check").fetchone()):
        raise ValueError("The pilot output failed validation")
    return transmissions


def build(config, snapshot_path, output, pilot_only):
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    selected, programmes = select_transmissions(config, snapshot, pilot_only)
    national_ids = {
        target["programme_id"] for target, _ in selected if target["register"] in {"public", "commercial"}
    }
    with temporary_sibling(output) as temporary:
        with closing(sqlite3.connect(temporary)) as db:
            db.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
            with db:
                import_fm(db, config, snapshot, selected, programmes)
                apply_supplement(db)
                import_streams(db, programmes, snapshot["radio_browser"], config, national_ids)
                transmissions = validate(db, len(selected))
                compare_streams(db, output)
                matches = db.execute("SELECT COUNT(*) FROM stream_matches").fetchone()[0]
    print(f"Built {transmissions} transmissions and {matches} programme/UUID pairs in {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["fetch", "build"])
    parser.add_argument("--pilot-only", action="store_true", help="Limit the run to the original seven transmissions")
    parser.add_argument("--snapshot", type=Path,
                        help="Saved NMHH and Radio Browser responses")
    parser.add_argument("--output", type=Path,
                        help="SQLite output for build")
    args = parser.parse_args()
    try:
        config = json.loads((SOURCES / "hu-pilot.json").read_text(encoding="utf-8"))
        snapshot = args.snapshot or ROOT / (".cache/hu-pilot.json" if args.pilot_only else ".cache/hu-nmhh.json")
        if args.pilot_only:
            config["registers"].pop("community")
        if args.command == "fetch":
            fetch(config, snapshot, args.pilot_only)
        else:
            output = args.output or ROOT / (".cache/hu-pilot.sqlite" if args.pilot_only else "docs/vox-station-db.sqlite")
            build(config, snapshot, output, args.pilot_only)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
