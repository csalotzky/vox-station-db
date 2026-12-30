"""Import the NMHH registers and apply Hungarian stream rules."""

from collections import defaultdict
import csv
import json
import re

from ..html_tables import TableReader
from ..matching import compact, import_streams, radio_label, stream_url_candidates
from ..normalization import frequency_hz, name_key
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources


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


def csv_rows(path):
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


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


def apply_supplement(db, rows):
    updates = {
        ("fm_transmission", "erp_max_w"): ("fm_transmissions", "transmission_id"),
        ("transmitter_site", "name"): ("transmitter_sites", "site_id"),
        ("transmitter_site", "latitude_deg"): ("transmitter_sites", "site_id"),
        ("transmitter_site", "longitude_deg"): ("transmitter_sites", "site_id"),
        ("programme", "website_url"): ("programmes", "programme_id"),
    }
    for row in rows:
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


class HungaryImporter:
    country_code = "HU"

    def __init__(self, root, pilot_only=False):
        self.sources_dir = root / "sources"
        self.config = json.loads((self.sources_dir / "hu-pilot.json").read_text(encoding="utf-8"))
        self.pilot_only = pilot_only
        if pilot_only:
            self.config["registers"].pop("community")
        self.source_urls = self.config["registers"]
        self.snapshot_path = root / (".cache/hu-pilot.json" if pilot_only else ".cache/hu-nmhh.json")
        self.output_path = root / (".cache/hu-pilot.sqlite" if pilot_only else "docs/vox-station-db.sqlite")

    def check_sources(self, snapshot):
        select_transmissions(self.config, snapshot, self.pilot_only)

    def country_candidates(self, programme_id, programme, stations):
        official = self.config["official_streams"].get(programme_id)
        if official:
            return stream_url_candidates(stations, [official["url"]],
                                         "URL published by the station's player", official["source_url"])
        if compact(radio_label(programme["name"])) == "hirfm":
            return hir_fm_candidates(self.config["hir_fm"], programme["hir_region"], stations)
        return None

    def populate(self, db, snapshot):
        selected, programmes = select_transmissions(self.config, snapshot, self.pilot_only)
        national_ids = {
            target["programme_id"] for target, _ in selected if target["register"] in {"public", "commercial"}
        }
        source = snapshot["radio_browser"]
        stations = radio_catalogue(source, self.country_code)
        reviews = csv_rows(self.sources_dir / "hu-pilot-stream-reviews.csv")
        import_fm(db, self.config, snapshot, selected, programmes)
        apply_supplement(db, csv_rows(self.sources_dir / "hu-pilot-supplement.csv"))
        for programme_id in programmes:
            official = self.config["official_streams"].get(programme_id)
            if official:
                player = {"url": official["source_url"], "retrieved_on": official["retrieved_on"]}
                db.execute("UPDATE programmes SET website_url = ? WHERE programme_id = ?",
                           (official["source_url"], programme_id))
                add_source(db, "programme", programme_id, "website_url", official["source_url"],
                           player, official["locator"], "broadcaster", "reported")
                add_source(db, "programme", programme_id, None, official["url"],
                           player, official["locator"], "broadcaster", "reported")
        import_streams(db, programmes, source["url"], stations, reviews,
                       national_ids=national_ids, country_candidates=self.country_candidates)
        validate_fm_sources(db, self.country_code, len(selected),
                            ("frequency_hz", "pi", "ecc", "polarization", "programme_id"))
        return len(selected)
