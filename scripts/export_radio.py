"""Write vox-station-db.bin, the table the radio downloads, from the published database."""

import argparse
import datetime
import gzip
import shutil
import sqlite3
import tempfile
import struct
import uuid
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADER = struct.Struct("<4sHHIII")  # magic, format, reserved, data_version, row_count, crc32
ROW = struct.Struct("<BBH16s")      # ecc, sources, code, uuid
SOURCE_FM = 1
SOURCE_DAB = 2
MAX_SIZE = 524288

# The radio takes the first row of a code: reviewed matches go first, then the candidates found by name
QUERY = """
SELECT fm.ecc, fm.pi, match.radio_browser_uuid,
       CASE match.status WHEN 'approved' THEN 0 ELSE 1 END AS review,
       COALESCE(match.rank, 1000000) AS first_rank
FROM fm_transmissions AS fm
JOIN stream_matches AS match USING (programme_id)
WHERE fm.pi_verification IS NOT 'conflicting' AND fm.pi IS NOT NULL AND fm.pi != 0 AND fm.ecc IS NOT NULL AND match.status IN ('approved', 'candidate')
"""


def exact_register_rows(connection):
    """Export exact FM assignments from registers without transmitter rows."""
    for country, pi, station, review, rank in connection.execute("""
        SELECT registry.country_code, registry.pi_pattern, match.radio_browser_uuid,
               CASE match.status WHEN 'approved' THEN 0 ELSE 1 END,
               COALESCE(match.rank, 1000000)
        FROM fm_pi_ranges AS registry
        JOIN stream_matches AS match USING (programme_id)
        WHERE (
            (registry.country_code = 'RU' AND UPPER(registry.pi_pattern) GLOB '7[0-9A-F][0-9A-F][0-9A-F]')
            OR (registry.country_code = 'SE' AND UPPER(registry.pi_pattern) GLOB 'E[0-9A-F][0-9A-F][0-9A-F]')
            OR (registry.country_code = 'ES' AND registry.range_id GLOB 'es-wikipedia-rds-*'
                AND UPPER(registry.pi_pattern) GLOB 'E[0-9A-F][0-9A-F][0-9A-F]')
        )
          AND match.status IN ('approved', 'candidate')
    """):
        yield {"RU": 0xE0, "SE": 0xE3, "ES": 0xE2}[country], int(pi, 16), station, review, rank


def read_rows(database):
    connection = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        combined = {}
        sources = [(SOURCE_FM, connection.execute(QUERY))]
        if connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'fm_pi_ranges'").fetchone():
            sources.append((SOURCE_FM, exact_register_rows(connection)))
        if connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'dab_services'").fetchone():
            sources.append((SOURCE_DAB, connection.execute("""
                SELECT dab.ecc, dab.sid, match.radio_browser_uuid,
                       CASE match.status WHEN 'approved' THEN 0 ELSE 1 END,
                       COALESCE(match.rank, 1000000)
                FROM dab_services AS dab
                JOIN stream_matches AS match USING (programme_id)
                WHERE dab.service_type = 'audio' AND dab.sid BETWEEN 1 AND 65535
                  AND dab.ecc IS NOT NULL AND match.status IN ('approved', 'candidate')
            """)))
        for flag, matches in sources:
            for ecc, code, station, review, rank in matches:
                flags, old_review, old_rank = combined.get((ecc, code, station), (0, review, rank))
                combined[ecc, code, station] = (flags | flag, *min((review, rank), (old_review, old_rank)))
        ordered = sorted(combined.items(), key=lambda item: (*item[0][:2], *item[1][1:], item[0][2]))
        return [(ecc, flags, code, uuid.UUID(station).bytes)
                for (ecc, code, station), (flags, _, _) in ordered]
    finally:
        connection.close()


def build(rows, version):
    body = b"".join(ROW.pack(*row) for row in rows)
    return HEADER.pack(b"VXDB", 1, 0, version, len(rows), zlib.crc32(body)) + body


def check(data, rows):
    """Read the file back the way the radio does."""
    magic, layout, _, _, count, crc = HEADER.unpack_from(data)
    body = data[HEADER.size:]
    assert magic == b"VXDB" and layout == 1 and len(data) <= MAX_SIZE
    assert len(body) == count * ROW.size and zlib.crc32(body) == crc
    read = list(ROW.iter_unpack(body))
    assert read == rows
    keys = [(ecc, code) for ecc, _, code, _ in read]
    assert keys == sorted(keys)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=ROOT / "docs" / "vox-station-db.sqlite")
    parser.add_argument("--output", type=Path, default=ROOT / "vox-station-db.bin")
    parser.add_argument("--version", type=int, default=int(datetime.date.today().strftime("%Y%m%d")),
                        help="data_version; the radio downloads only a newer one")
    args = parser.parse_args()
    database = args.database
    if not database.exists() and database == ROOT / "docs" / "vox-station-db.sqlite":
        database = database.with_suffix(".sqlite.gz")
    if database.suffix == ".gz":
        with tempfile.TemporaryDirectory() as directory:
            unpacked = Path(directory) / "stations.sqlite"
            with gzip.open(database, "rb") as source, unpacked.open("wb") as target:
                shutil.copyfileobj(source, target)
            rows = read_rows(unpacked)
    else:
        rows = read_rows(database)
    if not rows:
        parser.error("no rows to export")
    data = build(rows, args.version)
    check(data, rows)
    args.output.write_bytes(data)
    print(f"{args.output.name}: version {args.version}, {len(rows)} rows, {len(data)} bytes")


if __name__ == "__main__":
    main()
