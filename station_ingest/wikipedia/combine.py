"""Apply Wikipedia rows to an official FM build (role ``fill_fields``).

The official transmissions are never added or removed and an official value is never overwritten.
A Wikipedia row that matches exactly one official transmission (same frequency, site within 2 km, see
``fill``) supplies what the official source lacks:

* the PI and its ECC (``pi_verification`` stays ``unverified``, the article revision is the source),
* ``erp_w``, ``polarization`` and the other fields in ``fill.FILL_FIELDS`` that the official row leaves empty,
* the programme name: the official source may name only the licence holder, so the programme of a matched
  transmission becomes the station named by the article (one programme per name and region).

Unmatched rows, several matches and differing values are listed in the report, nothing else changes.
"""

from collections import defaultdict
import json

from ..normalization import name_key
from .fill import Official, decide


TRANSMISSION_FIELDS = ("erp_w", "erp_max_w", "polarization", "antenna_height_agl_m")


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


def apply_fill(db, build, parsed):
    """Fill the official rows of ``build.country`` from the parsed Wikipedia rows; returns the programme entries used."""
    country, report = build.country, build.report
    if country.role != "fill_fields":
        raise ValueError(f"{country.country_code}: apply_fill needs the fill_fields role, not {country.role}")
    officials = official_rows(db, country.country_code)
    plans = defaultdict(list)
    for record, result in parsed:
        for candidate in result.candidates:
            if candidate.kind != "fm" or candidate.frequency_hz is None:
                continue
            decision = decide(country.role, candidate, officials, fill_pi=True)
            where = f"{record.lang}:{record.title} {candidate.locator}"
            if decision.official is None:
                report.unmatched.append(f"{where}: {candidate.programme_name} {candidate.frequency_hz} Hz ({decision.reason})")
                continue
            for name, (official_value, wiki_value) in (decision.disagreements or {}).items():
                report.disagreements.append(f"{decision.official.transmission_id} {name}: official {official_value}, {where} {wiki_value}")
            plans[decision.official.transmission_id].append((candidate, record, decision))

    used, replaced = {}, set()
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
                build.ecc_source("fm_transmission", transmission_id)
            report.imported["PI filled"] += 1
        if candidate.programme_name:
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

    for entry in used.values():
        db.execute("UPDATE programmes SET aliases = ? WHERE programme_id = ?",
                   (json.dumps(list(entry["aliases"].values()), ensure_ascii=False), entry["id"]))
    for programme_id in replaced:
        if not db.execute("SELECT 1 FROM fm_transmissions WHERE programme_id = ?", (programme_id,)).fetchone():
            db.execute("DELETE FROM record_sources WHERE record_type = 'programme' AND record_id = ?", (programme_id,))
            db.execute("DELETE FROM programmes WHERE programme_id = ?", (programme_id,))
    report.imported["Wikipedia rows matched"] = len(plans)
    report.imported["programmes named from Wikipedia"] = len(used)
    return used
