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
