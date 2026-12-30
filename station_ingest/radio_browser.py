"""Download and validate country slices of the Radio Browser catalogue."""

import json
import sys

from .snapshots import download


MIRRORS = ("de1.api.radio-browser.info", "de2.api.radio-browser.info")


def radio_catalogue(source, country_code):
    rows = json.loads(source["content"])
    if not isinstance(rows, list) or not rows or any(
        not isinstance(row, dict) or row.get("countrycode") != country_code or not row.get("stationuuid")
        for row in rows
    ):
        raise ValueError(f"Invalid {country_code} catalogue from {source['url']}")
    return rows


def fetch_catalogue(country_code):
    for mirror in MIRRORS:
        url = f"https://{mirror}/json/stations/bycountrycodeexact/{country_code}?limit=100000"
        try:
            source = download(url)
            return source, len(radio_catalogue(source, country_code))
        except (OSError, ValueError) as error:
            print(f"{url}: {error}", file=sys.stderr)
    raise ValueError(f"No Radio Browser mirror returned the {country_code} catalogue")
