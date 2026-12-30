"""Compatibility entry point for the original Hungarian importer command."""

from pathlib import Path
import sys


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from station_ingest.cli import main

    main()
