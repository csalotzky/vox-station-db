"""Join NRSC's FM PI allocations to the FCC's active FM facility directory."""

from collections import Counter, defaultdict
import json
import re

from ..html_tables import TableReader
from ..matching import import_streams, label_frequencies, radio_label
from ..normalization import frequency_hz
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources


HEADER = ["Call Sign", "Active PI Code", "Frequency", "Facility ID", "City of License",
          "State", "Location", "Date Allocated", "Edit"]
TERRITORIES = {"AS", "GU", "MP", "PR", "VI"}
COORDINATE = re.compile(r"""(\d+)° (\d+)' ([\d.]+)" ([NSEW])""")
CALL_SIGN = re.compile(r"[KW][A-Z]{2,3}(?:-FM|-LP)?")
CATALOGUE_CALL = re.compile(r"\b([KW][A-Z]{2,3})(?:[- ]?(FM|LP))?\b")
OTHER_FEED = re.compile(r"\b(?:HD[ -]?[2-9]|[KW][A-Z]{2,3}-AM|AM[ -]?\d{3,4}|\d{3,4}[ -]?AM)\b", re.I)


def directory_rows(source):
    payload = json.loads(source["content"])
    if payload.get("status") != "OK" or not payload.get("results", {}).get("facilityList"):
        raise ValueError("Invalid FCC FM facility directory response")
    facilities = {}
    for row in payload["results"]["facilityList"]:
        facility = row["id"]
        if facility in facilities:
            raise ValueError(f"Duplicate FCC FM facility {facility}")
        facilities[facility] = row
    return facilities


def allocations(snapshot):
    facilities = directory_rows(snapshot["fcc"])
    reader = TableReader()
    reader.feed(snapshot["nrsc"]["content"])
    tables = [rows[1:] for _, rows in reader.tables if rows and rows[0] == HEADER]
    if len(tables) != 1:
        raise ValueError("Expected one NRSC FM PI allocation table")
    result = []
    seen = set()
    for cells in tables[0]:
        if len(cells) != len(HEADER):
            raise ValueError("Incomplete NRSC FM PI allocation row")
        call, pi, mhz, facility, city, state, location, date, _ = cells
        if facility in seen:
            raise ValueError(f"Duplicate NRSC FM facility {facility}")
        seen.add(facility)
        fcc = facilities.get(facility)
        if not fcc or fcc["activeInd"] != "Y" or not fcc["frequency"] or state in TERRITORIES:
            continue
        if (call, city, state) != (fcc["callSign"], fcc["communityCity"], fcc["communityState"]):
            continue
        hz = frequency_hz(mhz)
        if hz != frequency_hz(fcc["frequency"]):
            continue
        if not re.fullmatch(r"[0-9A-F]{4}", pi) or pi == "0000":
            raise ValueError(f"Invalid NRSC PI for FCC facility {facility}")
        result.append((facility, call, pi, hz, mhz, city, state, location, date))
    if not result:
        raise ValueError("No matching NRSC and FCC FM facilities")
    return result


def site_position(location):
    parts = COORDINATE.findall(location)
    if len(parts) != 2 or parts[0][3] not in "NS" or parts[1][3] not in "EW":
        raise ValueError(f"Invalid NRSC coordinates: {location}")
    return tuple((int(deg) + int(minutes) / 60 + float(seconds) / 3600) * (-1 if axis in "SW" else 1)
                 for deg, minutes, seconds, axis in parts)


def call_sign_candidates(rows, stations):
    # Treat explicit AM and HD multicast labels as different services.
    stations_by_call = defaultdict(list)
    for station in stations:
        label = station["name"]
        if OTHER_FEED.search(label):
            continue
        frequencies = label_frequencies(label)
        for base, suffix in set(CATALOGUE_CALL.findall(label.upper())):
            stations_by_call[base].append((station, suffix, frequencies))

    bases = Counter(call.split("-")[0] for _, call, *_ in rows)
    results = {}
    for facility, call, _, hz, *_ in rows:
        if not CALL_SIGN.fullmatch(call):
            continue
        base, _, suffix = call.partition("-")
        candidates = {}
        for station, given_suffix, frequencies in stations_by_call[base]:
            if given_suffix and suffix and given_suffix != suffix:
                continue
            if frequencies and hz not in frequencies:
                continue
            exact = radio_label(station["name"]).replace(" ", "") in {base.lower(), call.lower().replace("-", "")}
            if hz not in frequencies and (bases[base] != 1 or (not exact and not given_suffix)):
                continue
            reason = "Call sign and FM frequency" if hz in frequencies else "Call sign in Radio Browser label"
            candidates[station["stationuuid"]] = (station, reason, None)
        results[f"us-programme-{facility}"] = candidates
    return results


class UnitedStatesImporter:
    country_code = "US"

    def __init__(self, root):
        self.config = json.loads((root / "sources/us-fcc-nrsc.json").read_text(encoding="utf-8"))
        self.source_urls = {"fcc": self.config["fcc_url"], "nrsc": self.config["nrsc_url"]}
        self.snapshot_path = root / ".cache/us-fcc-nrsc.json"
        self.output_path = root / ".cache/us-fcc-nrsc.sqlite"

    def check_sources(self, snapshot):
        allocations(snapshot)

    def populate(self, db, snapshot):
        rows = allocations(snapshot)
        catalogue = snapshot["radio_browser"]
        stations = radio_catalogue(catalogue, self.country_code)
        candidates = call_sign_candidates(rows, stations)
        ecc = self.config["ecc"]
        programmes = {}

        for facility, call, pi, hz, mhz, city, state, location, date in rows:
            programme_id = f"us-programme-{facility}"
            site_id = f"us-site-{facility}"
            transmission_id = f"us-fm-{facility}"
            locator = f"FCC facility {facility}, {call}"
            allocation = f"{locator}, NRSC allocation date {date}"
            programmes[programme_id] = {"name": call, "aliases": []}
            db.execute("INSERT INTO programmes (programme_id, name, country_code, region) VALUES (?, ?, 'US', ?)",
                       (programme_id, call, f"{city}, {state}"))
            add_source(db, "programme", programme_id, "name", call, snapshot["fcc"], locator)
            add_source(db, "programme", programme_id, "region", f"{city}, {state}", snapshot["fcc"],
                       f"{locator}, community of licence")

            db.execute("""
                INSERT INTO transmitter_sites (site_id, name, country_code, latitude_deg, longitude_deg)
                VALUES (?, ?, 'US', ?, ?)
            """, (site_id, call, *site_position(location)))
            for field, raw in (("name", call), ("latitude_deg", location), ("longitude_deg", location)):
                add_source(db, "transmitter_site", site_id, field, raw, snapshot["nrsc"], allocation)

            ecc_value = int(ecc["value"], 16) if pi[0] in ecc["pi_prefixes"] else None
            db.execute("""
                INSERT INTO fm_transmissions (
                    transmission_id, programme_id, site_id, frequency_hz, pi, ecc,
                    ecc_origin, pi_verification, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'unverified', 'active')
            """, (transmission_id, programme_id, site_id, hz, int(pi, 16), ecc_value,
                  "derived" if ecc_value is not None else None))
            for field, raw, source, ref in (
                ("frequency_hz", f"{mhz} MHz", "nrsc", allocation), ("pi", pi, "nrsc", allocation),
                ("programme_id", call, "fcc", locator), ("site_id", location, "nrsc", allocation),
            ):
                add_source(db, "fm_transmission", transmission_id, field, raw, snapshot[source], ref)
            if ecc_value is not None:
                add_source(db, "fm_transmission", transmission_id, "ecc", ecc["value"],
                           ecc, ecc["locator"], "standard", "derived")
            add_source(db, "fm_transmission", transmission_id, "status", "Y", snapshot["fcc"],
                       f"{locator}, activeInd", evidence_type="reported")

        import_streams(db, programmes, catalogue["url"], stations, [],
                       country_candidates=lambda programme_id, *_: candidates.get(programme_id, {}))
        validate_fm_sources(db, self.country_code, len(rows), ("frequency_hz", "pi", "programme_id", "site_id", "status"))
        return len(rows)
