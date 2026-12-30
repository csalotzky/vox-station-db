"""Write and validate SQLite output, then replace the previous build atomically."""

from contextlib import closing
from hashlib import sha256
import json
import sqlite3


def add_source(db, record_type, record_id, field, value, source, locator,
               source_type="authority", evidence_type="assignment"):
    identity = (record_type, record_id, field, source["url"], locator)
    source_id = sha256(json.dumps(identity, ensure_ascii=False).encode("utf-8")).hexdigest()
    db.execute("""
        INSERT INTO record_sources (
            source_ref_id, record_type, record_id, field_name, source_value, source_type,
            evidence_type, source_url, retrieved_on, locator
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (source_id, record_type, record_id, field, value, source_type,
          evidence_type, source["url"], source["retrieved_on"], locator))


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


def validate_fm_sources(db, country_code, expected_count, transmission_fields, *, require_site=True):
    parameters = ", ".join("?" for _ in transmission_fields)
    has_missing_sources = db.execute(f"""
        SELECT transmission_id FROM fm_transmission_sources
        WHERE country_code = ?
        GROUP BY transmission_id
        HAVING COUNT(DISTINCT CASE WHEN record_type = 'fm_transmission'
            AND field_name IN ({parameters}) THEN field_name END) <> ?
        OR COUNT(CASE WHEN record_type = 'programme' AND field_name = 'name' THEN 1 END) = 0
        OR (? AND COUNT(CASE WHEN record_type = 'transmitter_site' AND field_name = 'name' THEN 1 END) = 0)
    """, (country_code, *transmission_fields, len(transmission_fields), require_site)).fetchone()
    sourced_transmissions = db.execute("""
        SELECT COUNT(DISTINCT transmission_id) FROM fm_transmission_sources WHERE country_code = ?
    """, (country_code,)).fetchone()[0]
    if sourced_transmissions != expected_count or has_missing_sources:
        transmission_id = has_missing_sources[0] if has_missing_sources else ""
        raise ValueError(f"Missing field sources for FM output: {transmission_id}".rstrip(": "))


def validate_database(db, expected_count):
    transmissions = db.execute("SELECT COUNT(*) FROM fm_overview").fetchone()[0]
    if transmissions != expected_count or db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError(f"Invalid FM database (expected {expected_count} transmissions, found {transmissions})")
    return transmissions


def keep_changed_urls_pending(db, output):
    if not output.is_file():
        return
    prefix = "Previously approved URL changed: "
    with closing(sqlite3.connect(output.resolve().as_uri() + "?mode=ro", uri=True)) as prior:
        approvals = list(prior.execute("""
            SELECT CASE WHEN status = 'approved' THEN stream_url ELSE substr(notes, ?) END,
                   programme_id, radio_browser_uuid
            FROM stream_matches
            WHERE status = 'approved' OR notes LIKE ?
        """, (len(prefix) + 1, prefix + "%")))
    db.executemany("""
        UPDATE stream_matches SET status = 'candidate', reviewed_on = NULL, notes = ?
        WHERE programme_id = ? AND radio_browser_uuid = ?
          AND stream_url IS NOT ? AND (
              status = 'candidate' OR
              (status = 'approved' AND notes = 'Exact stream URL published by the broadcaster for this programme')
          )
    """, [(prefix + url, programme, station, url) for url, programme, station in approvals if url])


def report_matching(db):
    print("Radio Browser coverage by country (distinct programmes)")
    for country, total, matched, approved in db.execute("""
        WITH coverage AS (
            SELECT p.country_code, p.programme_id,
                   MAX(CASE WHEN m.status IN ('approved', 'candidate') THEN 1 ELSE 0 END) AS matched,
                   MAX(CASE WHEN m.status = 'approved' THEN 1 ELSE 0 END) AS approved
            FROM programmes AS p LEFT JOIN stream_matches AS m USING (programme_id)
            GROUP BY p.country_code, p.programme_id
        )
        SELECT country_code, COUNT(*), SUM(matched), SUM(approved)
        FROM coverage GROUP BY country_code ORDER BY country_code
    """):
        print(f"  {country}: {matched}/{total} matched ({matched / total:.1%}), "
              f"{approved}/{total} approved ({approved / total:.1%}), {matched - approved} pending")
