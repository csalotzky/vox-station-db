"""Command-line entry point for the station database importer."""

import argparse
from pathlib import Path
import sqlite3
import sys

from .benchmark import benchmark_main
from .countries.at import AustriaImporter
from .countries.au import AustraliaImporter
from .countries.ca import CanadaImporter
from .countries.ch import SwitzerlandImporter
from .countries.cz import CzechiaImporter
from .countries.de import GermanyImporter
from .countries.dk import DenmarkImporter
from .countries.ee import EstoniaImporter
from .countries.es import SpainImporter
from .countries.fi import FinlandImporter
from .countries.fr import FranceImporter
from .countries.gb import UnitedKingdomImporter
from .countries.hu import HungaryImporter
from .countries.ie import IrelandImporter
from .countries.lt import LithuaniaImporter
from .countries.ru import RussiaImporter
from .countries.th import ThailandImporter
from .countries.tr import TurkeyImporter
from .countries.us import UnitedStatesImporter
from .pipeline import build, fetch
from .wikipedia.importer import WikipediaImporter


ROOT = Path(__file__).resolve().parents[1]
IMPORTERS = {
    "HU": HungaryImporter, "AT": AustriaImporter, "CZ": CzechiaImporter,
    "LT": LithuaniaImporter, "FI": FinlandImporter, "IE": IrelandImporter, "CH": SwitzerlandImporter,
    "US": UnitedStatesImporter, "FR": FranceImporter, "DE": GermanyImporter, "EE": EstoniaImporter, "DK": DenmarkImporter,
    "TH": ThailandImporter, "GB": UnitedKingdomImporter, "TR": TurkeyImporter, "ES": SpainImporter,
    "RU": RussiaImporter, "AU": AustraliaImporter, "CA": CanadaImporter,
    **{code: (lambda root, code=code: WikipediaImporter(root, code))
       for code in ("BE", "IT", "LU", "LV", "NL", "PL", "RS", "SI")},
}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["benchmark"]:
        return benchmark_main(argv[1:])
    parser = argparse.ArgumentParser(description="Fetch FM sources and build a station SQLite database")
    parser.epilog = "Run python -m station_ingest benchmark --help for the offline-catalogue LLM benchmark."
    parser.add_argument("command", choices=["fetch", "build"])
    parser.add_argument("--country", type=str.upper, choices=IMPORTERS, action="append",
                        help="country to import; repeat to build one database (default: HU)")
    parser.add_argument("--snapshot", type=Path, help="saved source responses")
    parser.add_argument("--output", type=Path, help="SQLite output for build")
    parser.add_argument("--ofcom-dir", type=Path, help="directory with the two Ofcom CSVs for GB fetch")
    args = parser.parse_args(argv)
    countries = list(dict.fromkeys(args.country or ["HU"]))
    if args.snapshot and len(countries) > 1:
        parser.error("--snapshot is only available for one country at a time")
    if args.ofcom_dir and (args.command != "fetch" or countries != ["GB"]):
        parser.error("--ofcom-dir requires fetch --country GB")
    try:
        importers = [IMPORTERS[country](ROOT) for country in countries]
        if args.ofcom_dir:
            importers[0].source_dir = args.ofcom_dir
        inputs = [(importer, args.snapshot or importer.snapshot_path) for importer in importers]
        if args.command == "fetch":
            for importer, snapshot_path in inputs:
                fetch(importer, snapshot_path)
        else:
            default_output = importers[0].output_path if len(importers) == 1 else ROOT / "docs/vox-station-db.sqlite"
            build(inputs, args.output or default_output, ROOT / "schema.sql")
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")
