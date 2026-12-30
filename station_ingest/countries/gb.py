"""Import the Ofcom TxParams VHF and DAB CSVs."""

from collections import defaultdict
import csv
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import json
import re
from urllib.error import HTTPError
from urllib.request import urlopen

from ..matching import import_streams
from ..normalization import frequency_hz, name_key
from ..radio_browser import radio_catalogue
from ..storage import add_source, validate_fm_sources


BASE = "https://www.ofcom.org.uk/siteassets/resources/documents/spectrum/tv-transmitter-guidance/tech-parameters/"
FILES = {"vhf": "txparamsvhf.csv", "dab": "txparamsdab.csv"}
# Ofcom uses separate, explicitly published DAB identifiers for the four national BBC simulcasts.
BBC_FM_PI = {0xC221: 0xC201, 0xC222: 0xC202, 0xC223: 0xC203, 0xC224: 0xC204}
ECC_SOURCE = {
    "url": "https://www.etsi.org/deliver/etsi_ts/101700_101799/101756/02.02.01_60/ts_101756v020201p.pdf#page=11",
    "retrieved_on": "2026-12-30",
}
FM_POWER = ("In-UseERP/HP", "In-Use ERP/VP")
LICENSED_POWER = ("Licensed ERP/HP", "Licensed ERP/VP")


def identity(prefix, *fields):
    digest = sha256(json.dumps(fields, ensure_ascii=False).encode("utf-8")).hexdigest()[:20]
    return f"gb-{prefix}-{digest}"


def decode(body):
    try:
        return body.decode("utf-8-sig")
    except UnicodeDecodeError:
        return body.decode("cp1252")


def csv_rows(source, required):
    reader = csv.reader(StringIO(source["content"], newline=""))
    headers = [label.strip() for label in next(reader, [])]
    if not required.issubset(headers):
        raise ValueError(f"Missing Ofcom columns: {', '.join(sorted(required - set(headers)))}")
    rows = []
    for cells in reader:
        if not any(cells):
            continue
        if len(cells) != len(headers):
            raise ValueError(f"Wrong column count in Ofcom CSV line {reader.line_num}")
        # Azimuth fields repeat for each polarization and are not imported.
        rows.append((reader.line_num, {name: cell.strip() for name, cell in zip(headers, cells)
                                       if name and not name.isdigit()}))
    if not rows:
        raise ValueError(f"No data in {source['url']}")
    return rows


def fm_rows(source):
    return csv_rows(source, {"Date", "Station", "Area", "Site", "Licence", "Frequency", "NGR", "Lat", "Long",
                             "RDS PS", "RDS PI", "Switched PI", "Site Ht", "In-Use Aerial Ht",
                             *FM_POWER, *LICENSED_POWER})


def dab_rows(source):
    return csv_rows(source, {"Ensemble", "Licence", "Ensemble Area", "EID", "Site", "Freq.", "Block",
                             "NGR", "Lat", "Long", "Site Height", "In-Use ERP Total", "SId 1 (Hex)"})


def hex_code(text, width):
    if re.fullmatch(rf"[0-9A-Fa-f]{{{width}}}", text) and int(text, 16):
        return int(text, 16)
    return None


def ecc_for(code):
    return 0xE1 if code is not None and code >> 12 == 0xC else None


def numeric(value):
    return float(value) if re.fullmatch(r"-?\d+(?:\.\d+)?", value) else None


def erp_watts(value):
    number = numeric(value.replace(",", ""))
    return round(number * 1000, 3) if number is not None and number >= 0 else None


def max_erp(row, columns):
    return max((value for column in columns if (value := erp_watts(row[column])) is not None), default=None)


def effective_date(row):
    try:
        return datetime.strptime(row["Date"], "%d/%m/%Y")
    except ValueError:
        return datetime.min


def programme_label(label):
    return re.sub(r"\s*\(FM\)$", "", label, flags=re.I)


def evidence(db, kind, key, fields, row, source, locator):
    for field, column in fields.items():
        add_source(db, kind, key, field, row[column] or None, source, f"{locator}, {column}")


class UnitedKingdomImporter:
    country_code = "GB"
    source_urls = {name: BASE + filename for name, filename in FILES.items()}

    def __init__(self, root, source_dir=None):
        self.source_dir = source_dir
        self.snapshot_path = root / ".cache/gb-ofcom.json"
        self.output_path = root / ".cache/gb-ofcom.sqlite"

    def fetch_sources(self):
        snapshot = {}
        for name, url in self.source_urls.items():
            try:
                if self.source_dir:
                    body = (self.source_dir / FILES[name]).read_bytes()
                else:
                    with urlopen(url, timeout=30) as reply:
                        body = reply.read()
            except HTTPError as error:
                if error.code == 403:
                    raise ValueError("Ofcom denied the direct download. Save both TxParams CSVs "
                                     "from the Ofcom website and retry fetch with --ofcom-dir.") from error
                raise
            snapshot[name] = {"url": url, "content": decode(body),
                              "retrieved_on": datetime.now(timezone.utc).date().isoformat()}
        return snapshot

    def check_sources(self, snapshot):
        fm_rows(snapshot["vhf"])
        dab_rows(snapshot["dab"])

    def populate(self, db, snapshot):
        programmes = {}
        known_sites = set()
        fm_services = defaultdict(set)

        def add_programme(key, name, region, aliases, source, locator):
            if key not in programmes:
                programmes[key] = {"name": name, "aliases": aliases}
                db.execute("""
                    INSERT INTO programmes (programme_id, name, country_code, region, aliases)
                    VALUES (?, ?, 'GB', ?, ?)
                """, (key, name, region, json.dumps(aliases, ensure_ascii=False)))
                add_source(db, "programme", key, "name", name, source, locator)

        def add_site(row, height_field, source, locator):
            key = identity("site", name_key(row["Site"]), row["NGR"] or (row["Lat"], row["Long"]))
            if key not in known_sites:
                lat, lon = numeric(row["Lat"]), numeric(row["Long"])
                if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    lat = lon = None
                db.execute("""
                    INSERT INTO transmitter_sites (site_id, name, country_code, latitude_deg, longitude_deg, elevation_m)
                    VALUES (?, ?, 'GB', ?, ?, ?)
                """, (key, row["Site"], lat, lon, numeric(row[height_field])))
                known_sites.add(key)
            evidence(db, "transmitter_site", key, {"name": "Site", "latitude_deg": "Lat",
                     "longitude_deg": "Long", "elevation_m": height_field, "grid_reference": "NGR"}, row, source, locator)
            return key

        source = snapshot["vhf"]
        rows = fm_rows(source)
        name_licences = defaultdict(set)
        regional_areas = defaultdict(set)
        for _, row in rows:
            name = programme_label(row["Station"])
            name_licences[name_key(name)].add(row["Licence"])
            if row["Area"]:
                regional_areas[name_key(name), row["Licence"], row["RDS PI"]].add(row["Area"])
        fm_count = 0
        for line, row in sorted(rows, key=lambda item: effective_date(item[1]), reverse=True):
            locator = f"VHF CSV line {line}"
            name = programme_label(row["Station"])
            repeated_brand = len(name_licences[name_key(name)]) > 1
            licence = row["Licence"]
            areas = sorted(regional_areas[name_key(name), licence, row["RDS PI"]]) if repeated_brand else []
            region = areas[0] if areas else None
            label = f"{name} {region}" if region else name
            aliases = [f"{name} {area}" for area in areas[1:]]
            scope = (row["RDS PI"] or row["Area"]) if repeated_brand else None
            programme = identity("fm-programme", licence, name_key(name), scope)
            add_programme(programme, label, region, aliases, source, f"{locator}, Station and Area")
            site = add_site(row, "Site Ht", source, locator)
            hz = frequency_hz(row["Frequency"])
            transmission = identity("fm", programme, site, hz)
            pi = hex_code(row["RDS PI"], 4)
            ecc = ecc_for(pi)
            if pi is not None:
                fm_services[pi, name_key(name)].add(programme)
            hp, vp = (erp_watts(row[column]) for column in FM_POWER)
            polarization = "M" if hp and vp else "H" if hp else "V" if vp else None
            inserted = db.execute("""
                INSERT OR IGNORE INTO fm_transmissions (
                    transmission_id, programme_id, site_id, frequency_hz, pi, ecc, ecc_origin,
                    pi_verification, rds_ps, erp_w, erp_max_w, polarization, antenna_height_agl_m, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
            """, (transmission, programme, site, hz, pi, ecc, "derived" if ecc else None,
                  "verified" if pi else None, row["RDS PS"] or None, max_erp(row, FM_POWER),
                  max_erp(row, LICENSED_POWER), polarization, numeric(row["In-Use Aerial Ht"])))
            fm_count += inserted.rowcount
            evidence(db, "fm_transmission", transmission, {
                "programme_id": "Station", "site_id": "Site", "frequency_hz": "Frequency", "pi": "RDS PI",
                "switched_pi": "Switched PI", "rds_ps": "RDS PS", "erp_horizontal_kw": FM_POWER[0],
                "erp_vertical_kw": FM_POWER[1], "erp_licensed_horizontal_kw": LICENSED_POWER[0],
                "erp_licensed_vertical_kw": LICENSED_POWER[1], "antenna_height_agl_m": "In-Use Aerial Ht",
            }, row, source, locator)
            if ecc and inserted.rowcount:
                add_source(db, "fm_transmission", transmission, "ecc", "E1", ECC_SOURCE,
                           "Table 3: United Kingdom, Country Id C", "standard", "derived")

        self.populate_dab(db, snapshot["dab"], add_programme, add_site, fm_services)
        catalogue = snapshot["radio_browser"]
        import_streams(db, programmes, catalogue["url"], radio_catalogue(catalogue, self.country_code), [])
        validate_fm_sources(db, self.country_code, fm_count, ("programme_id", "site_id", "frequency_hz", "pi"))
        return fm_count

    def populate_dab(self, db, source, add_programme, add_site, fm_services):
        ensembles, assignments, services = set(), set(), set()
        for line, row in dab_rows(source):
            locator = f"DAB CSV line {line}"
            eid = hex_code(row["EID"], 4)
            ensemble = identity("ensemble", row["Licence"], eid)
            if ensemble not in ensembles:
                db.execute("INSERT INTO dab_ensembles (ensemble_id, country_code, name, eid) VALUES (?, 'GB', ?, ?)",
                           (ensemble, row["Ensemble"] or row["Licence"], eid))
                evidence(db, "dab_ensemble", ensemble, {"name": "Ensemble", "eid": "EID", "licence": "Licence"},
                         row, source, locator)
                ensembles.add(ensemble)
            site = add_site(row, "Site Height", source, locator)
            channel = row["Block"]
            hz = int(Decimal(row["Freq."]) * 1_000_000)
            assignment = identity("dab-transmitter", ensemble, site, channel)
            if assignment not in assignments:
                db.execute("INSERT INTO dab_transmitters VALUES (?, ?, ?, ?, ?, ?, 'V')",
                           (assignment, ensemble, site, channel, hz, erp_watts(row["In-Use ERP Total"])))
                evidence(db, "dab_transmitter", assignment, {"frequency_hz": "Freq.", "channel": "Block",
                         "erp_max_w": "In-Use ERP Total", "antenna_height_agl_m": "In-Use Ae Ht",
                         "tii_main": "TII Main Id (Hex)", "tii_sub": "TII Sub Id (Hex)"}, row, source, locator)
                assignments.add(assignment)
            for audio, size, prefix in ((True, 32, ""), (False, 15, "Data ")):
                for index in range(1, size + 1):
                    name_column, sid_column = f"{prefix}Serv Label{index}", f"{prefix}SId {index} (Hex)"
                    name = row.get(name_column, "")
                    sid = hex_code(row.get(sid_column, ""), 4 if audio else 8)
                    if sid is None:
                        continue
                    service = identity("service", ensemble, sid, name_key(name))
                    if service in services:
                        continue
                    services.add(service)
                    programme = None
                    if audio:
                        matches = fm_services.get((BBC_FM_PI.get(sid, sid), name_key(programme_label(name))), set())
                        if len(matches) == 1:
                            programme = next(iter(matches))
                        else:
                            programme = identity("dab-programme", sid, name_key(name))
                            add_programme(programme, name or f"{sid:04X}", None, [],
                                          source, f"{locator}, {name_column}")
                    ecc = ecc_for(sid) if audio else sid >> 24
                    db.execute("""
                        INSERT INTO dab_services (service_id, ensemble_id, programme_id, name, service_type, sid, ecc)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (service, ensemble, programme, name or f"{sid:X}", "audio" if audio else "data", sid, ecc))
                    evidence(db, "dab_service", service, {"name": name_column, "sid": sid_column}, row, source, locator)
                    if ecc is not None:
                        add_source(db, "dab_service", service, "ecc", f"{ecc:02X}",
                                   ECC_SOURCE if audio else source,
                                   "Table 3: United Kingdom, Country Id C" if audio else f"{locator}, upper byte of {sid_column}",
                                   "standard" if audio else "authority", "derived")
