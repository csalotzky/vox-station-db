"""Fetch a country snapshot and turn it into a validated SQLite database."""

from contextlib import closing
from pathlib import Path
import sqlite3
from typing import Protocol

from .countries import ras
from .radio_browser import fetch_catalogue
from .relays import CATALOGUES, resolve_relays
from .snapshots import download, read_snapshot, temporary_sibling, write_snapshot
from .storage import compare_streams, keep_changed_urls_pending, report_matching, validate_database


class CountryImporter(Protocol):
    country_code: str
    source_urls: dict[str, str]
    snapshot_path: Path
    output_path: Path

    def check_sources(self, snapshot: dict) -> None:
        """Check that the configured broadcast inputs can be parsed before saving them."""
        ...

    def populate(self, db: sqlite3.Connection, snapshot: dict) -> int:
        """Import the cached responses and return the expected FM transmission count."""
        ...


def fetch(importer: CountryImporter, snapshot_path: Path):
    custom_fetch = getattr(importer, "fetch_sources", None)
    snapshot = custom_fetch() if custom_fetch else {name: download(url) for name, url in importer.source_urls.items()}
    catalogue_size = 0
    if getattr(importer, "uses_radio_browser", True):
        snapshot["radio_browser"], catalogue_size = fetch_catalogue(importer.country_code)
        for country in CATALOGUES.get(importer.country_code, ()):
            snapshot["radio_browser_" + country], _ = fetch_catalogue(country)
    if importer.country_code == "IT":
        snapshot["ras"] = download(ras.URL)
        ras.parse(snapshot["ras"]["content"])
    importer.check_sources(snapshot)
    write_snapshot(snapshot_path, snapshot)
    print(f"Cached {len(snapshot)} responses including {catalogue_size} local Radio Browser records in {snapshot_path}")


def build(inputs: list[tuple[CountryImporter, Path]], output: Path, schema: Path):
    with temporary_sibling(output) as temporary:
        with closing(sqlite3.connect(temporary)) as db:
            db.executescript(schema.read_text(encoding="utf-8"))
            with db:
                expected_count = 0
                catalogues = {}
                ras_source = None
                for importer, snapshot_path in inputs:
                    read_csv = getattr(importer, "read_csv", None)
                    if read_csv and snapshot_path.suffix.lower() == ".csv":
                        snapshot = read_csv(snapshot_path)
                    else:
                        required = tuple(importer.source_urls)
                        if getattr(importer, "uses_radio_browser", True):
                            required += ("radio_browser",)
                        snapshot = read_snapshot(snapshot_path, required)
                    expected_count += importer.populate(db, snapshot)
                    local = getattr(importer, "country_code", None)
                    if local and "radio_browser" in snapshot:
                        catalogues[local] = snapshot["radio_browser"]
                    for country in CATALOGUES.get(local, ()):
                        if "radio_browser_" + country in snapshot:
                            catalogues.setdefault(country, snapshot["radio_browser_" + country])
                    if local == "IT":
                        ras_source = snapshot.get("ras")
                resolve_relays(db, catalogues)
                if ras_source:
                    ras.populate(db, ras_source, catalogues)
                keep_changed_urls_pending(db, output)
                report_matching(db)
                transmissions = validate_database(db, expected_count)
                compare_streams(db, output)
                matches = db.execute("SELECT COUNT(*) FROM stream_matches").fetchone()[0]
    print(f"Built {transmissions} transmissions and {matches} programme/UUID pairs in {output}")
