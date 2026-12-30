"""Command-line entry point for the station database importer."""

import argparse
from pathlib import Path
import sqlite3

from .countries.at import AustriaImporter
from .countries.ch import SwitzerlandImporter
from .countries.cz import CzechiaImporter
from .countries.fi import FinlandImporter
from .countries.fr import FranceImporter
from .countries.hu import HungaryImporter
from .countries.ie import IrelandImporter
from .countries.lt import LithuaniaImporter
from .countries.us import UnitedStatesImporter
from .pipeline import build, fetch


ROOT = Path(__file__).resolve().parents[1]
IMPORTERS = {
    "HU": HungaryImporter, "AT": AustriaImporter, "CZ": CzechiaImporter,
    "LT": LithuaniaImporter, "FI": FinlandImporter, "IE": IrelandImporter, "CH": SwitzerlandImporter,
    "US": UnitedStatesImporter, "FR": FranceImporter,
}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Fetch FM sources and build a station SQLite database")
    parser.add_argument("command", choices=["fetch", "build"])
    parser.add_argument("--country", type=str.upper, choices=IMPORTERS, action="append",
                        help="country to import; repeat to build one database (default: HU)")
    parser.add_argument("--pilot-only", action="store_true", help="limit the Hungarian run to the original seven transmissions")
    parser.add_argument("--snapshot", type=Path, help="saved source responses")
    parser.add_argument("--output", type=Path, help="SQLite output for build")
    args = parser.parse_args(argv)
    countries = list(dict.fromkeys(args.country or ["HU"]))
    if args.pilot_only and countries != ["HU"]:
        parser.error("--pilot-only is only available for HU")
    if args.snapshot and len(countries) > 1:
        parser.error("--snapshot is only available for one country at a time")
    try:
        importers = [HungaryImporter(ROOT, pilot_only=True)] if args.pilot_only else [
            IMPORTERS[country](ROOT) for country in countries
        ]
        inputs = [(importer, args.snapshot or importer.snapshot_path) for importer in importers]
        if args.command == "fetch":
            for importer, snapshot_path in inputs:
                fetch(importer, snapshot_path)
        else:
            default_output = importers[0].output_path if len(importers) == 1 else ROOT / "docs/vox-station-db.sqlite"
            build(inputs, args.output or default_output, ROOT / "schema.sql")
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")
