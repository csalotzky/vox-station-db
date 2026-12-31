"""Wikipedia importer: the shared parser as a country importer for the existing pipeline.

The snapshot holds only a manifest of article revisions (with checksums); the article HTML is in the
revision-keyed cache, so a rebuild from a snapshot is offline and reproducible. Only the ``primary``
role is wired here (Belgium); ``fill_fields`` is applied by a country importer through ``combine`` (Denmark),
``fill_rows`` has pure rules in ``fill`` but is not connected.
"""

from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from hashlib import sha1
import json
from pathlib import Path

from ..dab_register import populate_sid_register, read_sid_supplement
from ..matching import import_streams
from ..normalization import name_key
from ..radio_browser import radio_catalogue
from ..snapshots import temporary_sibling
from ..storage import add_source, validate_fm_sources
from .config import load_country, load_language, load_settings
from .mediawiki import Cache, HttpTransport, collect, has_fm_numbers, load_manifest_records, manifest, read_manifest
from .report import Report
from .rows import extract_page


FM_SOURCE_FIELDS = ("frequency_hz", "programme_id", "site_id")
DAB_FIRST_BLOCK_KHZ = {5: 174928, 6: 181936, 7: 188928, 8: 195936, 9: 202928, 10: 209936, 11: 216928, 12: 223936}
DAB_CHANNELS = {f"{block}{letter}": (start + 1712 * index) * 1000
                for block, start in DAB_FIRST_BLOCK_KHZ.items() for index, letter in enumerate("ABCD")}
DAB_CHANNELS.update({"13A": 230_784_000, "13B": 232_496_000, "13C": 234_208_000,
                     "13D": 235_776_000, "13E": 237_488_000, "13F": 239_200_000})
FIELDS_WITH_VALUES = ("erp_w", "erp_max_w", "polarization", "antenna_height_agl_m")


def slug(text):
    key = name_key(text)
    return key.replace(" ", "-") if key else sha1(text.encode("utf-8")).hexdigest()[:10]


def combine_statuses(statuses):
    """Different pages may disagree; ``unknown`` carries no information and a real disagreement is ``unknown``."""
    known = set(statuses) - {"unknown"}
    return known.pop() if len(known) == 1 else "unknown"


class WikipediaImporter:
    """Importer for Wikipedia transmitter articles.

    A country configuration with a "streams" object also matches its programmes to the Radio Browser catalogue.
    """

    def __init__(self, root, country_code, transport=None, cache_root=None):
        root = Path(root)
        self.root, self.transport = root, transport
        self.country_code = country_code
        base = root / "sources/wikipedia"
        self.settings = load_settings(base / "wikipedia.json")
        self.country = load_country(base / "countries" / f"{country_code}.json")
        if self.country.country_code != country_code:
            raise ValueError(f"{country_code}.json describes {self.country.country_code}")
        self.languages = {category.lang: load_language(base / "languages" / f"{category.lang}.json")
                          for category in self.country.categories}
        self.uses_radio_browser = self.country.streams is not None
        self.cache = Cache(cache_root or root / self.settings.cache_dir)
        lang = self.country.categories[0].lang
        self.source_urls = {"wikipedia": f"https://{lang}.wikipedia.org/w/api.php"}
        self.snapshot_path = root / f".cache/wikipedia-{country_code.lower()}.json"
        self.output_path = root / f".cache/wikipedia-{country_code.lower()}.sqlite"
        self.report_path = root / f".cache/wikipedia-{country_code.lower()}-report.txt"
        self.report = None

    # Pipeline hooks -----------------------------------------------------------------------------

    def fetch_sources(self):
        transport = self.transport or HttpTransport(self.settings)
        today = datetime.now(timezone.utc).date().isoformat()
        result = collect(transport, self.cache, self.settings, self.country.categories, today)
        if not result.records:
            raise ValueError(f"No Wikipedia articles found for {self.country_code}")
        print(f"Wikipedia {self.country_code}: {result.listed} pages listed, {result.downloaded} downloaded, "
              f"{result.from_cache} from cache, {len(result.missing)} missing")
        return {"wikipedia": {"url": self.source_urls["wikipedia"], "retrieved_on": today,
                              "content": json.dumps(manifest(result.records), ensure_ascii=False)}}

    def check_sources(self, snapshot):
        parsed, report = self.parse(snapshot)
        if not any(result.candidates for _, result in parsed):
            raise ValueError(f"No FM table of the {self.country_code} Wikipedia articles could be read\n{report.render()}")

    def populate(self, db, snapshot):
        if self.country.role != "primary":
            raise ValueError(f"{self.country_code}: only the primary role is wired, not {self.country.role}")
        parsed, report = self.parse(snapshot)
        self.report = report
        build = Build(db, self.country, report)
        count = build.run(parsed)
        if self.uses_radio_browser:
            catalogue = snapshot["radio_browser"]
            aliases = self.country.streams.get("programme_aliases", {})
            programmes = {
                entry["id"]: {"name": entry["name"],
                              "aliases": [*entry["aliases"].values(), *aliases.get(entry["name"], [])]}
                for entry in build.programmes.values()
            }
            supplement = self.root / "sources" / f"{self.country_code.lower()}-dab-supplement.json"
            existing = set(programmes)
            if supplement.is_file():
                data = json.loads(supplement.read_text(encoding="utf-8"))
                populate_sid_register(db, self.country_code, programmes, read_sid_supplement(data), self.country.ecc)
            stations = radio_catalogue(catalogue, self.country_code)
            import_streams(db, {key: programmes[key] for key in programmes if key in existing}, catalogue["url"], stations, [],
                           national_ids=self.national_stream_ids(programmes),
                           relaxed_names=self.country.streams.get("relaxed_name"),
                           shared_pi=self.country.streams.get("shared_pi"))
            new = {key: programme for key, programme in programmes.items() if key not in existing}
            if new:
                import_streams(db, new, catalogue["url"], stations, [])
        validate_fm_sources(db, self.country_code, count, FM_SOURCE_FIELDS)
        with temporary_sibling(self.report_path) as temporary:
            temporary.write_text(report.render(), encoding="utf-8")
        return count

    @staticmethod
    def national_stream_ids(programmes):
        return ()

    # Parsing ------------------------------------------------------------------------------------

    def parse(self, snapshot):
        """Parse every article of the manifest; returns ``([(record, PageResult)], Report)``."""
        source = snapshot["wikipedia"]
        records = load_manifest_records(self.cache, read_manifest(source["content"]))
        as_of = date.fromisoformat(source["retrieved_on"])
        report = Report(self.country_code)
        parsed = []
        for record in records:
            if record.lang not in self.languages:
                raise ValueError(f"No language configuration for {record.lang}:{record.title}")
            if not has_fm_numbers(record):
                report.prefiltered.append(f"{record.lang}:{record.title}")
                continue
            result = extract_page(record.info, record.html, self.languages[record.lang], self.country, as_of)
            report.add_page(record, result)
            parsed.append((record, result))
        return parsed, report


class Build:
    """Turn parsed candidate rows into database rows and their sources."""

    def __init__(self, db, country, report):
        self.db, self.country, self.report = db, country, report
        self.cc = country.country_code
        self.prefix = self.cc.lower()
        self.seen_sources = set()
        self.programmes, self.sites = {}, {}

    # Sources ------------------------------------------------------------------------------------

    def source(self, record_type, record_id, field, value, record, locator, evidence_type="reported"):
        if value is None or locator is None:
            return
        key = (record_type, record_id, field, record.permalink, locator)
        if key in self.seen_sources:
            return
        self.seen_sources.add(key)
        add_source(self.db, record_type, record_id, field, value,
                   {"url": record.permalink, "retrieved_on": record.retrieved_on}, locator, "wikipedia", evidence_type)

    def ecc_entry(self, number):
        """The ECC entry of a PI or SId: the country's own for its digit, a listed neighbour's for the neighbour's digit."""
        digit = f"{number:04X}"[0]
        for entry in [self.country.ecc, *self.country.neighbours]:
            if entry and digit in entry["pi_prefix"].upper():
                return entry
        return None

    def ecc_for(self, number):
        """ECC from the first nibble of a PI or SId, only when the country config says which nibble."""
        entry = self.ecc_entry(number)
        return int(entry["value"], 16) if entry else None

    def ecc_source(self, record_type, record_id, number):
        ecc = self.ecc_entry(number)
        add_source(self.db, record_type, record_id, "ecc", ecc["value"],
                   {"url": ecc["url"], "retrieved_on": ecc["retrieved_on"]}, ecc["locator"], "standard", "derived")

    # Registries ---------------------------------------------------------------------------------

    def programme(self, name, link_title=None, region=None):
        key = (name_key(name) or name.casefold(), name_key(region) if region else "")
        entry = self.programmes.get(key)
        if entry is None:
            suffix = f"-{slug(region)}" if region else ""
            programme_id = base = f"{self.prefix}-programme-{slug(name)}{suffix}"
            taken = {entry["id"] for entry in self.programmes.values()}
            number = 1
            while programme_id in taken:  # "Rai Radio 1" in Lombardei and a page's "Rai Radio 1 (Lombardei)" slug alike
                number += 1
                programme_id = f"{base}-{number}"
            entry = self.programmes[key] = {"id": programme_id, "name": name, "region": region, "aliases": {}}
        for variant in (name, link_title):
            if variant and name_key(variant) != name_key(entry["name"]):
                entry["aliases"].setdefault(name_key(variant), variant)
        return entry

    def site(self, candidate, record):
        qid = candidate.wikidata_qid
        lat, lon = candidate.site_lat, candidate.site_lon
        key = ("q", qid) if qid else ("n", name_key(candidate.site_name), None if lat is None else round(lat, 2),
                                      None if lon is None else round(lon, 2))
        entry = self.sites.get(key)
        if entry is None:
            if qid:
                site_id = f"{self.prefix}-site-{qid.lower()}"
            else:
                site_id = f"{self.prefix}-site-{slug(candidate.site_name)}"
                site_id += f"-{lat:.2f}_{lon:.2f}" if lat is not None else ""
            entry = self.sites[key] = {"id": site_id, "name": candidate.site_name, "lat": lat, "lon": lon, "records": []}
        elif entry["lat"] is None and lat is not None:
            entry["lat"], entry["lon"] = lat, lon
        entry["records"].append((record, candidate))
        return entry

    # Run ----------------------------------------------------------------------------------------

    def run(self, parsed):
        fm_groups, dab_rows = defaultdict(list), []
        for record, result in parsed:
            for candidate in result.candidates:
                if candidate.kind == "dab":
                    dab_rows.append((candidate, record))
                elif candidate.frequency_hz is not None:
                    programme = self.programme(candidate.programme_name, candidate.programme_link_title, candidate.region)
                    site = self.site(candidate, record)
                    fm_groups[(candidate.frequency_hz, site["id"], programme["id"])].append((candidate, record))
        units = self.fm_units(fm_groups)
        dab = self.dab_plan(dab_rows)
        self.insert_programmes_and_sites()
        count = self.insert_fm(units)
        self.insert_dab(dab)
        self.report.imported.update({
            "FM transmissions": count, "programmes": len(self.programmes), "sites": len(self.sites),
            "DAB ensembles": len(dab["ensembles"]), "DAB transmitters": len(dab["transmitters"]),
            "DAB services": len(dab["services"])})
        return count

    # FM -----------------------------------------------------------------------------------------

    def fm_units(self, groups):
        """One unit per transmission: the rows of a group, split by PI only when one article lists several."""
        units = []
        for (frequency_hz, site_id, programme_id), entries in groups.items():
            where = f"{frequency_hz} Hz, {site_id}, {programme_id}"
            by_page = defaultdict(set)
            for candidate, record in entries:
                if candidate.pi:
                    by_page[(record.lang, record.pageid)].add(candidate.pi)
            ordered = list(dict.fromkeys(candidate.pi for candidate, _ in entries if candidate.pi))
            base = {"frequency_hz": frequency_hz, "site_id": site_id, "programme_id": programme_id}
            if any(len(pis) > 1 for pis in by_page.values()):
                for candidate, record in entries:
                    if not candidate.pi and not candidate.pi_pattern:
                        self.report.conflicts.append(
                            f"{where}: a row without PI at {record.lang}:{record.title} {candidate.locator} "
                            f"was not attached to any of the PI variants {ordered}")
                for pi in ordered:
                    units.append({**base, "pi": pi, "verification": "unverified", "variant": True,
                                  "entries": [entry for entry in entries if entry[0].pi == pi or
                                              (not entry[0].pi and entry[0].pi_pattern)]})
            elif len(ordered) > 1:
                self.report.conflicts.append(f"{where}: pages disagree on the PI {ordered}; the PI is left empty")
                units.append({**base, "pi": None, "verification": "conflicting", "variant": False, "entries": entries})
            else:
                units.append({**base, "pi": ordered[0] if ordered else None,
                              "verification": "unverified" if ordered else None, "variant": False, "entries": entries})
        names = defaultdict(set)
        for unit in units:
            if unit["pi"]:
                names[(unit["frequency_hz"], unit["site_id"], unit["pi"])].add(unit["programme_id"])
        for (frequency_hz, site_id, pi), programme_ids in names.items():
            if len(programme_ids) > 1:
                self.report.name_variants.append(f"{frequency_hz} Hz, {site_id}, PI {pi}: {sorted(programme_ids)}")
        return units

    def insert_programmes_and_sites(self):
        for entry in self.programmes.values():
            self.db.execute("INSERT INTO programmes (programme_id, name, country_code, region, aliases) VALUES (?, ?, ?, ?, ?)",
                            (entry["id"], entry["name"], self.cc, entry["region"],
                             json.dumps(list(entry["aliases"].values()), ensure_ascii=False)))
        for entry in self.sites.values():
            self.db.execute("""
                INSERT INTO transmitter_sites (site_id, name, country_code, latitude_deg, longitude_deg)
                VALUES (?, ?, ?, ?, ?)
            """, (entry["id"], entry["name"], self.cc, entry["lat"], entry["lon"]))
            for record, candidate in entry["records"]:
                where = f"{record.lang}:{record.title}"
                self.source("transmitter_site", entry["id"], "name", candidate.raw.get("site_id", record.title),
                            record, candidate.locators.get("site_id", f"{where}, article title"))
                if candidate.site_lat is not None:
                    point = f"{candidate.site_lat}, {candidate.site_lon}"
                    for field in ("latitude_deg", "longitude_deg"):
                        self.source("transmitter_site", entry["id"], field, point, record, f"{where}, article coordinates")

    def insert_fm(self, units):
        used, ranges, count = set(), set(), 0
        by_id = {entry["id"]: entry for entry in self.programmes.values()}
        for unit in units:
            entries = unit["entries"]
            transmission_id = f"{self.prefix}-fm-{unit['frequency_hz']}-{unit['site_id'].removeprefix(self.prefix + '-site-')}" \
                              f"-{unit['programme_id'].removeprefix(self.prefix + '-programme-')}"
            if unit["variant"]:
                transmission_id += f"-{unit['pi'].lower()}"
            base_id, number = transmission_id, 1
            while transmission_id in used:
                number += 1
                transmission_id = f"{base_id}-{number}"
            used.add(transmission_id)
            pi = int(unit["pi"], 16) if unit["pi"] else None
            ecc = self.ecc_for(pi) if pi is not None else None
            if pi is not None and ecc is None and self.country.ecc:
                self.report.flags[f"no_ecc_for_pi_digit_{unit['pi'][0].upper()}"] += 1
            chosen = [entry for entry in entries if entry[0].pi == unit["pi"]] if unit["pi"] else entries
            role = next((entry[0].pi_role for entry in chosen if entry[0].pi_role not in {None, "unknown"}), None) \
                or ("unknown" if unit["pi"] else None)
            values = {}
            for field in ("rds_ps", *FIELDS_WITH_VALUES):
                found = list(dict.fromkeys(getattr(candidate, field) for candidate, _ in chosen
                                           if getattr(candidate, field) is not None))
                if len(found) > 1 and field != "rds_ps":
                    self.report.conflicts.append(f"{transmission_id}: {field} differs between rows {found}; the first is used")
                values[field] = found[0] if found else None
            status = combine_statuses(candidate.status for candidate, _ in entries)
            self.db.execute("""
                INSERT INTO fm_transmissions (
                    transmission_id, programme_id, site_id, frequency_hz, pi, ecc, ecc_origin, pi_role,
                    pi_verification, rds_ps, erp_w, erp_max_w, polarization, antenna_height_agl_m, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (transmission_id, unit["programme_id"], unit["site_id"], unit["frequency_hz"], pi, ecc,
                  "derived" if ecc is not None else None, role, unit["verification"], values["rds_ps"],
                  values["erp_w"], values["erp_max_w"], values["polarization"], values["antenna_height_agl_m"], status))
            count += 1
            for candidate, record in entries:
                self.fm_sources(transmission_id, unit, candidate, record)
            if ecc is not None:
                self.ecc_source("fm_transmission", transmission_id, pi)
            for candidate, record in entries:
                if candidate.pi_pattern and (unit["programme_id"], candidate.pi_pattern) not in ranges:
                    ranges.add((unit["programme_id"], candidate.pi_pattern))
                    range_id = f"{self.prefix}-pi-range-{unit['programme_id'].removeprefix(self.prefix + '-programme-')}" \
                               f"-{candidate.pi_pattern.lower()}"
                    self.db.execute("INSERT INTO fm_pi_ranges VALUES (?, ?, ?, ?, ?)",
                                    (range_id, self.cc, by_id[unit["programme_id"]]["name"], candidate.pi_pattern,
                                     unit["programme_id"]))
                    self.source("fm_pi_range", range_id, "pi_pattern", candidate.raw.get("pi") or candidate.raw.get("pi_switched"),
                                record, candidate.locators.get("pi") or candidate.locators.get("pi_switched"))
        return count

    def fm_sources(self, transmission_id, unit, candidate, record):
        where = f"{record.lang}:{record.title}"
        raw, locators = candidate.raw, candidate.locators
        rows = (
            ("frequency_hz", raw.get("frequency_hz"), locators.get("frequency_hz")),
            ("programme_id", raw.get("programme"), locators.get("programme")),
            ("site_id", raw.get("site_id", record.title), locators.get("site_id", f"{where}, article title")),
            ("rds_ps", raw.get("rds_ps"), locators.get("rds_ps")),
            ("erp_w", raw.get("erp_w"), locators.get("erp_w")),
            ("erp_max_w", raw.get("erp_max_w"), locators.get("erp_max_w")),
            ("polarization", raw.get("polarization"), locators.get("polarization")),
            ("antenna_height_agl_m", raw.get("antenna_height_agl_m"), locators.get("antenna_height_agl_m")),
            ("status", raw.get("status"), locators.get("status")),
        )
        for field, value, locator in rows:
            self.source("fm_transmission", transmission_id, field, value, record, locator)
        for column in ("pi", "pi_switched"):
            if column in raw and (candidate.pi or candidate.pi_pattern):
                self.source("fm_transmission", transmission_id, "pi", raw[column],
                            candidate.pi_source or record, locators.get(column))
        self.source("programme", unit["programme_id"], "name", raw.get("programme"), record, locators.get("programme"))
        if candidate.region:
            self.source("programme", unit["programme_id"], "region", raw.get("region"), record, locators.get("region"))

    # DAB (only articles that list a service identifier) -----------------------------------------

    def dab_plan(self, rows):
        plan = {"ensembles": {}, "transmitters": {}, "services": {}}
        for candidate, record in rows:
            skipped = None
            if candidate.sid_kind != "audio":
                skipped = "dab_data_service"
            elif not candidate.programme_name:
                skipped = "dab_no_service_name"
            elif not candidate.ensemble_name:
                skipped = "dab_no_ensemble_name"
            if skipped:
                self.report.rows[f"skipped, {skipped}"] += 1
                continue
            key = f"{candidate.eid:04x}" if candidate.eid else slug(candidate.ensemble_name)
            ensemble_id = f"{self.prefix}-dab-{key}"
            plan["ensembles"].setdefault(ensemble_id, (candidate, record))
            frequency = DAB_CHANNELS.get(candidate.dab_channel or "")
            if frequency:
                site = self.site(candidate, record)
                transmitter_id = f"{ensemble_id}-{site['id'].removeprefix(self.prefix + '-site-')}-{candidate.dab_channel.lower()}"
                plan["transmitters"].setdefault(transmitter_id, (ensemble_id, site, frequency, candidate, record))
            programme = self.programme(candidate.programme_name, candidate.programme_link_title)
            service_id = f"{ensemble_id}-{candidate.sid:04x}"
            plan["services"].setdefault(service_id, (ensemble_id, programme, candidate, record))
        return plan

    def insert_dab(self, plan):
        for ensemble_id, (candidate, record) in plan["ensembles"].items():
            self.db.execute("INSERT INTO dab_ensembles (ensemble_id, country_code, name, eid) VALUES (?, ?, ?, ?)",
                            (ensemble_id, self.cc, candidate.ensemble_name, candidate.eid))
            self.source("dab_ensemble", ensemble_id, "name", candidate.raw.get("ensemble"), record,
                        candidate.locators.get("ensemble"))
            self.source("dab_ensemble", ensemble_id, "eid", candidate.raw.get("eid"), record, candidate.locators.get("eid"))
        for transmitter_id, (ensemble_id, site, frequency, candidate, record) in plan["transmitters"].items():
            self.db.execute("""
                INSERT INTO dab_transmitters (transmitter_id, ensemble_id, site_id, channel, frequency_hz, polarization)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (transmitter_id, ensemble_id, site["id"], candidate.dab_channel, frequency, candidate.polarization))
            locator = candidate.locators.get("dab_channel")
            self.source("dab_transmitter", transmitter_id, "channel", candidate.raw.get("dab_channel"), record, locator)
            self.source("dab_transmitter", transmitter_id, "frequency_hz", candidate.raw.get("dab_channel"), record, locator,
                        "derived")
            self.source("dab_transmitter", transmitter_id, "site_id", record.title, record,
                        f"{record.lang}:{record.title}, article title")
        for service_id, (ensemble_id, programme, candidate, record) in plan["services"].items():
            ecc = self.ecc_for(candidate.sid)
            self.db.execute("""
                INSERT INTO dab_services (service_id, ensemble_id, programme_id, name, service_type, sid, ecc)
                VALUES (?, ?, ?, ?, 'audio', ?, ?)
            """, (service_id, ensemble_id, programme["id"], candidate.programme_name, candidate.sid, ecc))
            for field, value, column in (("name", candidate.programme_name, "programme"), ("sid", candidate.raw.get("sid"), "sid"),
                                         ("programme_id", candidate.raw.get("programme"), "programme")):
                self.source("dab_service", service_id, field, value, record, candidate.locators.get(column))
            if ecc is not None:
                self.ecc_source("dab_service", service_id, candidate.sid)
            self.source("programme", programme["id"], "name", candidate.raw.get("programme"), record,
                        candidate.locators.get("programme"))
