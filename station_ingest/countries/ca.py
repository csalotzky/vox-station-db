"""Import operational Canadian FM transmitters and derive supported ISED PI codes."""

from base64 import b64decode
from collections import defaultdict
from io import BytesIO
import re
import struct
from zipfile import ZipFile

from ..matching import import_streams, label_frequencies, radio_label
from ..normalization import frequency_hz
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources


DATABASE_URL = "https://www.ic.gc.ca/engineering/BC_DBF_FILES/baserad.zip"
PI_URL = "https://ised-isde.canada.ca/site/spectrum-management-telecommunications/en/licences-and-certificates/radio-authorizations/broadcasting-certification/program-information-codes-radio-broadcasting-stations"
ECC_URL = "https://cdn.standards.iteh.ai/samples/100538/ee04406257214dc9bd918fa69ca0f9ef/IEC-62106-4-2018.pdf#page=13"
PROVINCES = set("AB BC MB NB NL NS NT NU ON PE QC SK YT".split())
PREFIXES = ("CF", "CH", "CI", "CJ", "CK")
CATALOGUE_CALL = re.compile(r"\b((?:C[A-Z]{2,3}|VO[A-Z]{2}))(?:[- ]?(FM|AM))?\b")
OTHER_FEED = re.compile(r"\b(?:HD[ -]?[2-9]|AM[ -]?\d{3,4}|\d{3,4}[ -]?AM)\b", re.I)


def callsign_pi(call):
    if not re.fullmatch(r"[A-Z]{3,4}(?:-FM)?", call):
        return None
    base = call.partition("-")[0]
    legacy = {"VOAR": 52932, "VOCM": 52933}
    if base in legacy:
        return legacy[base]
    if not re.fullmatch(r"C[FHIJK][A-Z]{1,2}", base):
        return None
    last = ord(base[3]) - ord("A") + 1 if len(base) == 4 else 0
    index = PREFIXES.index(base[:2]) * 26 * 27 + (ord(base[2]) - ord("A")) * 27 + last
    return 0xC101 + index + index // 255


def fm_rows(source):
    with ZipFile(BytesIO(b64decode(source["content"], validate=True))) as archive:
        data = archive.read("fmstatio.dbf")
    count, header, width = struct.unpack_from("<IHH", data, 4)
    if header + count * width > len(data):
        raise ValueError("Truncated ISED FM station table")
    fields = {}
    offset = 1
    for pos in range(32, header, 32):
        if data[pos] == 0x0D:
            break
        name = data[pos:pos + 11].split(b"\0", 1)[0].decode("ascii")
        length = data[pos + 16]
        fields[name] = slice(offset, offset + length)
        offset += length
    columns = ("BANNER", "PROVINCE", "CALL_SIGN", "CITY", "FREQUENCY", "LATITUDE", "LONGITUDE",
               "ERPVPK", "ERPHPK")
    if offset != width or not set(columns) <= fields.keys():
        raise ValueError("Unexpected ISED FM station table layout")
    seen = set()
    for index in range(count):
        start = header + index * width
        if data[start] != 0x20:
            continue
        record = data[start:start + width]
        row = {name: record[fields[name]].decode("cp1252").strip() for name in columns}
        if row["BANNER"] != "OP" or row["PROVINCE"] not in PROVINCES:
            continue
        call = row["CALL_SIGN"]
        hz = frequency_hz(row["FREQUENCY"])
        key = (call, hz, row["LATITUDE"], row["LONGITUDE"], row["CITY"], row["PROVINCE"])
        if key in seen or not 87_500_000 <= hz <= 108_000_000 or not call:
            continue
        seen.add(key)
        yield row, hz


def coordinate(value):
    if not value.isdecimal() or not int(value):
        return None
    degrees, remainder = divmod(int(value), 10000)
    minutes, seconds = divmod(remainder, 100)
    return degrees + minutes / 60 + seconds / 3600


def labelled_fm_candidates(stations, frequencies):
    candidates = defaultdict(dict)
    for station in stations:
        label = station["name"]
        if OTHER_FEED.search(label):
            continue
        listed = label_frequencies(label)
        for base, suffix in set(CATALOGUE_CALL.findall(label.upper())):
            programme_id = f"ca-programme-{base.lower()}-fm"
            if programme_id not in frequencies or suffix == "AM":
                continue
            exact = radio_label(label).replace(" ", "") in {base.lower(), base.lower() + "fm"}
            if (listed and not listed & frequencies[programme_id]) or (not listed and not (suffix or exact)):
                continue
            candidates[programme_id][station["stationuuid"]] = (station, "Canadian FM call sign in catalogue", None)
    return candidates


class CanadaImporter:
    country_code = "CA"

    def __init__(self, root):
        self.source_urls = {"ised": DATABASE_URL}
        self.snapshot_path = root / ".cache/ca-ised.json"
        self.output_path = root / ".cache/ca-ised.sqlite"

    def check_sources(self, snapshot):
        if not any(fm_rows(snapshot["ised"])):
            raise ValueError("No operational Canadian FM stations in ISED source")

    def populate(self, db, snapshot):
        source = snapshot["ised"]
        rows = list(fm_rows(source))
        programmes = {}
        frequencies = defaultdict(set)
        main_calls = {row["CALL_SIGN"] for row, _ in rows}
        for index, (row, hz) in enumerate(rows, 1):
            call, city, province = (row[field] for field in ("CALL_SIGN", "CITY", "PROVINCE"))
            parent = re.fullmatch(r"(.+-FM)-\d+", call)
            network = parent[1] if parent and parent[1] in main_calls else call
            pi = callsign_pi(network)
            programme_id = f"ca-programme-{network.lower()}"
            frequencies[programme_id].add(hz)
            site_id, transmission_id = f"ca-site-{index}", f"ca-fm-{index}"
            locator = f"fmstatio.dbf: {call}, {city}, {province}, {row['FREQUENCY']} MHz, OP"
            region = f"{city}, {province}"
            if programme_id not in programmes:
                programmes[programme_id] = {"name": network, "aliases": [network.removesuffix("-FM")]}
                db.execute("INSERT INTO programmes (programme_id, name, country_code) VALUES (?, ?, 'CA')",
                           (programme_id, network))
                add_source(db, "programme", programme_id, "name", network, source, locator)
            lat, lon = coordinate(row["LATITUDE"]), coordinate(row["LONGITUDE"])
            db.execute("""
                INSERT INTO transmitter_sites (site_id, name, country_code, latitude_deg, longitude_deg, locality)
                VALUES (?, ?, 'CA', ?, ?, ?)
            """, (site_id, region, lat, -lon if lon is not None else None, city))
            for field, value in (("name", region), ("latitude_deg", row["LATITUDE"]), ("longitude_deg", row["LONGITUDE"])):
                if value:
                    add_source(db, "transmitter_site", site_id, field, value, source, locator)
            erp = max(int(row["ERPVPK"] or 0), int(row["ERPHPK"] or 0)) or None
            db.execute("""
                INSERT INTO fm_transmissions (transmission_id, programme_id, site_id, frequency_hz, pi, ecc,
                                              ecc_origin, pi_verification, erp_max_w, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
            """, (transmission_id, programme_id, site_id, hz, pi, 0xA1 if pi else None,
                  "derived" if pi else None, "unverified" if pi else None, erp))
            for field, value in (("programme_id", call), ("site_id", region), ("frequency_hz", row["FREQUENCY"]),
                                 ("status", "OP"), ("erp_max_w", erp)):
                if value is not None:
                    add_source(db, "fm_transmission", transmission_id, field, value, source, locator)
            if pi is not None:
                add_source(db, "fm_transmission", transmission_id, "pi", f"{pi:04X}",
                           {**source, "url": PI_URL}, f"ISED workbook, Algorithm: {network}", "authority", "derived")
                add_source(db, "fm_transmission", transmission_id, "ecc", "A1",
                           {**source, "url": ECC_URL}, "IEC 62106-4 Table 2, Canada", "standard", "derived")
        catalogue = snapshot["radio_browser"]
        stations = radio_catalogue(catalogue, "CA")
        candidates = labelled_fm_candidates(stations, frequencies)
        import_streams(db, programmes, catalogue["url"], stations, [],
                       country_candidates=lambda programme_id, *_: candidates.get(programme_id))
        validate_fm_sources(db, "CA", len(rows), ("frequency_hz", "programme_id", "site_id", "status"))
        return len(rows)
