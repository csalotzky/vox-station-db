"""Report possible programme collisions and country discrepancies for manual review."""
import argparse
from collections import defaultdict
import csv
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from station_ingest.identifiers import country_for, derive_ecc
from station_ingest.normalization import name_key


def audit(db):
    assignments = defaultdict(set)
    countries = defaultdict(set)
    problems = defaultdict(set)
    streams = defaultdict(set)
    for pid, station in db.execute("SELECT programme_id,radio_browser_uuid FROM stream_matches WHERE status IN ('candidate','approved')"):
        streams[pid].add(station)
    for mode, pid, name, region, cc, code, ecc, conflict in db.execute("""
        SELECT 'FM',p.programme_id,p.name,p.region,p.country_code,f.pi,f.ecc,f.pi_verification='conflicting'
        FROM fm_transmissions f JOIN programmes p USING(programme_id) WHERE f.pi IS NOT NULL
        UNION ALL
        SELECT 'DAB',p.programme_id,p.name,p.region,p.country_code,d.sid,d.ecc,0
        FROM dab_services d JOIN programmes p USING(programme_id)
        WHERE d.service_type='audio' AND d.sid IS NOT NULL
        UNION ALL
        SELECT 'FM',p.programme_id,p.name,p.region,p.country_code,r.pi_pattern,NULL,0
        FROM fm_pi_ranges r JOIN programmes p USING(programme_id)
        WHERE (r.country_code IN ('RU','SE') OR (r.country_code='ES' AND r.range_id GLOB 'es-wikipedia-rds-*'))
          AND upper(r.pi_pattern) GLOB '[0-9A-F][0-9A-F][0-9A-F][0-9A-F]'
    """):
        if isinstance(code, str):
            code = int(code, 16)
            ecc = derive_ecc(code, cc)
        label = name + (f" ({region})" if region else "")
        owner = country_for(code, ecc)
        item = (mode, cc, label, pid)
        key = (f"{ecc:02X}" if ecc is not None else "", f"{code:04X}")
        if ecc is None or not owner:
            problems["unresolved", *key].add(item)
        elif owner != cc:
            problems["different identifier country", *key].add(item)
        if conflict:
            problems["conflicting assignment", *key].add(item)
        if ecc is not None:
            assignments[key].add(item)
        for station in streams[pid]:
            countries[station].add(item)
    for key, items in assignments.items():
        if len({name_key(label) or label for _, _, label, _ in items}) > 1:
            problems["multiple labels", *key] = items
    for station, items in countries.items():
        if len({item[1] for item in items}) > 1:
            problems["UUID in multiple countries", "", station] = items
    for key, items in sorted(problems.items()):
        yield (*key, " | ".join(sorted({f"{mode} {cc} {label}" for mode, cc, label, _ in items})))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        with args.output.open("w", encoding="utf-8", newline="") as out:
            writer = csv.writer(out, lineterminator="\n")
            writer.writerow(["reason", "ecc", "identifier", "programme labels"])
            writer.writerows(audit(db))
