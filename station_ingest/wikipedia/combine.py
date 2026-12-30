"""Apply Wikipedia rows to an official FM build (role ``fill_fields``).

The official transmissions are never added or removed and an official value is never overwritten.
A Wikipedia row that matches exactly one official transmission (same frequency, site within 2 km, see
``fill``) supplies what the official source lacks:

* the PI and its ECC (``pi_verification`` stays ``unverified``, the article revision is the source),
* ``erp_w``, ``polarization`` and the other fields in ``fill.FILL_FIELDS`` that the official row leaves empty,
* the programme name: the official source may name only the licence holder, so the programme of a matched
  transmission becomes the station named by the article (one programme per name and region).

Unmatched rows, several matches and differing values are listed in the report, nothing else changes.

With the role ``fill_rows`` (official lists without site coordinates) the match is frequency plus PI, and a
Wikipedia row with a PI that no official transmission has is added as a new transmission (``unverified``,
with its own programme, site and sources, ids prefixed ``<cc>w``). Programme names of official rows are kept.
"""

from collections import defaultdict
from dataclasses import dataclass, field
import json
from types import SimpleNamespace

from ..normalization import name_key
from ..snapshots import download, temporary_sibling
from .fill import Official, decide
from .importer import Build, WikipediaImporter


TRANSMISSION_FIELDS = ("erp_w", "erp_max_w", "polarization", "antenna_height_agl_m")


def add_site(db, build, transmission_id, candidate, record, fields):
    """Give an official transmission without a site the article's site, or fill the coordinates of its site."""
    site_id = db.execute("SELECT site_id FROM fm_transmissions WHERE transmission_id = ?", (transmission_id,)).fetchone()[0]
    where = f"{record.lang}:{record.title}"
    if site_id is None:
        if not candidate.site_name:
            return
        entry = build.site(candidate, record)
        if not db.execute("SELECT 1 FROM transmitter_sites WHERE site_id = ?", (entry["id"],)).fetchone():
            db.execute("INSERT INTO transmitter_sites (site_id, name, country_code, latitude_deg, longitude_deg) VALUES (?, ?, ?, ?, ?)",
                       (entry["id"], entry["name"], build.cc, entry["lat"], entry["lon"]))
            build.source("transmitter_site", entry["id"], "name", record.title, record, f"{where}, article title")
            if entry["lat"] is not None:
                point = f"{entry['lat']}, {entry['lon']}"
                for name in ("latitude_deg", "longitude_deg"):
                    build.source("transmitter_site", entry["id"], name, point, record, f"{where}, article coordinates")
        db.execute("UPDATE fm_transmissions SET site_id = ? WHERE transmission_id = ?", (entry["id"], transmission_id))
        build.source("fm_transmission", transmission_id, "site_id", record.title, record, f"{where}, article title")
        build.report.imported["transmissions given a site"] += 1
    elif "latitude_deg" in fields and "longitude_deg" in fields:
        db.execute("UPDATE transmitter_sites SET latitude_deg = ?, longitude_deg = ? WHERE site_id = ?",
                   (fields["latitude_deg"], fields["longitude_deg"], site_id))
        point = f"{fields['latitude_deg']}, {fields['longitude_deg']}"
        for name in ("latitude_deg", "longitude_deg"):
            build.source("transmitter_site", site_id, name, point, record, f"{where}, article coordinates")
        build.report.imported["sites given coordinates"] += 1


def official_rows(db, country_code):
    query = """
        SELECT fm.transmission_id, fm.frequency_hz, fm.pi, site.name, site.locality, site.latitude_deg,
               site.longitude_deg, fm.erp_w, fm.erp_max_w, fm.polarization, fm.antenna_height_agl_m
        FROM fm_transmissions AS fm
        JOIN programmes AS programme USING (programme_id)
        LEFT JOIN transmitter_sites AS site USING (site_id)
        WHERE programme.country_code = ?
        ORDER BY fm.transmission_id
    """
    return [Official(*row) for row in db.execute(query, (country_code,))]


@dataclass
class FillResult:
    used: dict = field(default_factory=dict)  # programme entries named from Wikipedia (fill_fields)
    added: int = 0  # FM transmissions added from Wikipedia rows (fill_rows)


def apply_fill(db, build, parsed):
    """Fill the official rows of ``build.country`` from the parsed Wikipedia rows; returns a ``FillResult``."""
    country, report = build.country, build.report
    if country.role not in {"fill_fields", "fill_rows"}:
        raise ValueError(f"{country.country_code}: apply_fill needs the fill_fields or fill_rows role, not {country.role}")
    fill_rows = country.role == "fill_rows"
    officials = official_rows(db, country.country_code)
    plans, additions = defaultdict(list), []
    for record, result in parsed:
        for candidate in result.candidates:
            if candidate.kind != "fm" or candidate.frequency_hz is None:
                continue
            decision = decide(country.role, candidate, officials, fill_pi=True)
            where = f"{record.lang}:{record.title} {candidate.locator}"
            if decision.action == "add_row":
                additions.append((record, candidate))
                if decision.reason == "other_pi":
                    report.conflicts.append(f"{where}: {candidate.programme_name} {candidate.frequency_hz} Hz PI {candidate.pi} "
                                            "is added, an official row has this frequency with another PI or none")
                continue
            if decision.official is None:
                report.unmatched.append(f"{where}: {candidate.programme_name} {candidate.frequency_hz} Hz ({decision.reason})")
                continue
            for name, (official_value, wiki_value) in (decision.disagreements or {}).items():
                report.disagreements.append(f"{decision.official.transmission_id} {name}: official {official_value}, {where} {wiki_value}")
            plans[decision.official.transmission_id].append((candidate, record, decision))

    used, replaced, site_work = {}, set(), []
    for transmission_id, entries in plans.items():
        names = {name_key(candidate.programme_name or "") for candidate, _, _ in entries}
        pis = {candidate.pi for candidate, _, _ in entries if candidate.pi}
        if len(entries) > 1 and (len(names) > 1 or len(pis) > 1):
            report.conflicts.append(f"{transmission_id}: {len(entries)} Wikipedia rows match and differ in name or PI "
                                    f"({sorted(names)}, {sorted(pis)}); nothing is filled")
            continue
        candidate, record, decision = entries[0]
        fields = dict(decision.fields or {})
        pi = fields.pop("pi", None)
        for name in TRANSMISSION_FIELDS:
            if name in fields:
                db.execute(f"UPDATE fm_transmissions SET {name} = ? WHERE transmission_id = ?", (fields[name], transmission_id))
                build.source("fm_transmission", transmission_id, name, candidate.raw.get(name), record,
                             candidate.locators.get(name))
                report.imported[f"values filled: {name}"] += 1
        if fill_rows or "latitude_deg" in fields or "longitude_deg" in fields:
            site_work.append((transmission_id, candidate, record, fields))
        if pi is not None:
            ecc = build.ecc_for(pi)
            role = candidate.pi_role if candidate.pi_role not in {None, "unknown"} else "unknown"
            db.execute("""
                UPDATE fm_transmissions SET pi = ?, ecc = ?, ecc_origin = ?, pi_role = ?, pi_verification = 'unverified'
                WHERE transmission_id = ?
            """, (pi, ecc, "derived" if ecc is not None else None, role, transmission_id))
            column = "pi" if "pi" in candidate.raw else "pi_switched"
            build.source("fm_transmission", transmission_id, "pi", candidate.raw.get(column), record,
                         candidate.locators.get(column))
            if ecc is not None:
                build.ecc_source("fm_transmission", transmission_id, pi)
            report.imported["PI filled"] += 1
        if candidate.programme_name and not fill_rows:
            entry = build.programme(candidate.programme_name, candidate.programme_link_title, candidate.region)
            old = db.execute("SELECT programme_id FROM fm_transmissions WHERE transmission_id = ?",
                             (transmission_id,)).fetchone()[0]
            if entry["id"] not in used:
                db.execute("INSERT INTO programmes (programme_id, name, country_code, region) VALUES (?, ?, ?, ?)",
                           (entry["id"], entry["name"], country.country_code, entry["region"]))
            db.execute("UPDATE fm_transmissions SET programme_id = ? WHERE transmission_id = ?", (entry["id"], transmission_id))
            db.execute("UPDATE fm_pi_ranges SET programme_id = ? WHERE programme_id = ?", (entry["id"], old))
            used[entry["id"]] = entry
            replaced.add(old)
            build.source("programme", entry["id"], "name", candidate.raw.get("programme"), record,
                         candidate.locators.get("programme"))
            if candidate.region:
                build.source("programme", entry["id"], "region", candidate.raw.get("region"), record,
                             candidate.locators.get("region"))
            report.imported["transmissions named from Wikipedia"] += 1

    if fill_rows:
        build.prefix = f"{country.country_code.lower()}w"
    added = 0
    if additions:
        added = build.run([(record, SimpleNamespace(candidates=[candidate])) for record, candidate in additions])
        report.imported["transmissions added from Wikipedia rows"] = added
    for transmission_id, candidate, record, fields in site_work:
        add_site(db, build, transmission_id, candidate, record, fields)
    for entry in used.values():
        db.execute("UPDATE programmes SET aliases = ? WHERE programme_id = ?",
                   (json.dumps(list(entry["aliases"].values()), ensure_ascii=False), entry["id"]))
    for programme_id in replaced:
        if not db.execute("SELECT 1 FROM fm_transmissions WHERE programme_id = ?", (programme_id,)).fetchone():
            db.execute("DELETE FROM record_sources WHERE record_type = 'programme' AND record_id = ?", (programme_id,))
            db.execute("DELETE FROM programmes WHERE programme_id = ?", (programme_id,))
    report.imported["Wikipedia rows matched"] = len(plans)
    report.imported["programmes named from Wikipedia"] = len(used)
    if fill_rows:
        used = {entry["id"]: entry for entry in build.programmes.values()}
    return FillResult(used, added)


class WikipediaFill:
    """The Wikipedia half of an official country importer (the pattern of ``countries.dk``).

    The importer lists ``source_urls`` (its official sources plus the Wikipedia manifest), fetches through
    ``fetch_sources``, and calls ``apply`` after it has inserted its official rows and before it matches streams.
    A snapshot without the Wikipedia source (an old snapshot) builds the official data only.
    """

    def __init__(self, root, country_code):
        self.importer = WikipediaImporter(root, country_code)
        self.source_urls = self.importer.source_urls

    def fetch_sources(self, official_urls):
        snapshot = {name: download(url) for name, url in official_urls.items()}
        snapshot.update(self.importer.fetch_sources())
        return snapshot

    def check_sources(self, snapshot):
        if "wikipedia" in snapshot:
            self.importer.check_sources(snapshot)

    def apply(self, db, snapshot, programmes):
        """Fill the official rows; add the new programmes to ``programmes`` for stream matching; return the added FM count."""
        if "wikipedia" not in snapshot:
            return 0
        parsed, report = self.importer.parse(snapshot)
        build = Build(db, self.importer.country, report)
        result = apply_fill(db, build, parsed)
        for entry in result.used.values():
            programmes[entry["id"]] = {"name": entry["name"], "aliases": list(entry["aliases"].values())}
        with temporary_sibling(self.importer.report_path) as temporary:
            temporary.write_text(report.render(), encoding="utf-8")
        print(f"Wikipedia {self.importer.country_code}: {report.imported['Wikipedia rows matched']} official transmissions "
              f"enriched, {result.added} added, {len(report.conflicts)} listed for review")
        return result.added
