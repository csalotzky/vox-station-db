"""Import current Austrian DAB multiplex assignments and services from RTR."""

from collections import defaultdict
from hashlib import sha256
from html.parser import HTMLParser
import json
import re
from urllib.parse import quote

from ..normalization import name_key
from ..storage import add_source


API = "https://data.rtr.at/api/v2/mux/"
PAGES = "https://www.rtr.at/medien/service/verzeichnisse/mux/MUXII/"
MUXES = {
    "MUX I": None,
    "MUX III": None,
    "MUX II - Kärnten, Steiermark und Südburgenland": "MUX_II_-_Kaernten-_Steiermark_und_Suedburgenland",
    "MUX II - Niederösterreich und Nordburgenland": "MUX_II_-_Niederoesterreich_und_Nordburgenland",
    "MUX II - Salzburg und Oberösterreich": "MUX_II_-_Salzburg_und_Oberoesterreich",
    "MUX II - Tirol": "MUX_II_-_Tirol",
    "MUX II - Vorarlberg": "MUX_II_-_Vorarlberg",
    "MUX II - Wien": "MUXIIWien",
}


def source_urls():
    urls = {f"dab_{index}": API + quote(mux + " ") for index, mux in enumerate(MUXES)}
    urls.update({f"dab_table_{index}": f"{PAGES}{page}.de.html"
                 for index, page in enumerate(MUXES.values()) if page})
    return urls


class TableRows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.row = self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag == "td" and self.row is not None:
            self.cell = []
        elif tag in {"p", "br"} and self.cell is not None:
            self.cell.append(" ")

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == "td" and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr":
            if self.row:
                self.rows.append(self.row)
            self.row = self.cell = None


def service_rows(source, mux, html):
    if html:
        parser = TableRows()
        parser.feed(source["content"])
        rows = []
        for index, cells in enumerate(parser.rows, 1):
            if len(cells) < 3 or cells[2] not in {"HF", "ZD"}:
                continue
            if len(cells) != 9:
                raise ValueError(f"{mux}: unexpected RTR service row {index}: {cells!r}")
            name, operator, kind, rate, sls, dls, jl, non_pad, sid = cells
            extra = dict(zip(("sls", "dls", "jl", "non_pad"), (sls, dls, jl, non_pad)))
            rows.append((name, operator, kind == "HF", rate, extra, sid, f"Programme table row {index}: {name}"))
    else:
        document = json.loads(source["content"])
        if document["pkt_name"].strip() != mux:
            raise ValueError(f"Unexpected RTR multiplex: {document['pkt_name']}")
        rows = [
            (p["name"], p["operator"], kind == "Hörfunk", p["data_rate"],
             p["additional_service"], p["service_id"], f"programs.{kind}, RTR ID {p['id']}")
            for kind in ("Hörfunk", "Zusatzdienst")
            for p in document["programs"].get(kind, [])
        ]
    if not any(row[2] for row in rows):
        raise ValueError(f"No audio services in {source['url']}")
    return rows


def parse_sid(raw, audio):
    if raw in (None, "", "-", "–"):
        return None
    digits = str(raw).upper().removeprefix("0X")
    width = 4 if audio else 8
    if not re.fullmatch(rf"[0-9A-F]{{{width}}}", digits) or int(digits, 16) == 0:
        raise ValueError(f"Invalid RTR {'audio' if audio else 'data'} SId: {raw!r}")
    return int(digits, 16)


def parse_bitrate(raw):
    if raw in (None, "", "-", "–"):
        return None
    match = re.fullmatch(r"(\d+)(?:\s*k(?:bit/s|bps))?(?:\(\*+\))?", str(raw), re.I)
    if not match:
        raise ValueError(f"Invalid RTR data rate: {raw!r}")
    return int(match[1])


def read_muxes(snapshot):
    grouped = defaultdict(list)
    for index, row in snapshot["register_rows"]:
        if row["programm_typ"] == "Digitaler Hörfunk":
            grouped[row["gebiet_name"]].append((index, row))
    if grouped.keys() != MUXES.keys():
        raise ValueError(f"RTR multiplexes differ from configuration: {grouped.keys() ^ MUXES.keys()}")
    for index, (mux, page) in enumerate(MUXES.items()):
        source = snapshot[f"dab_{index}"]
        rows = [(row, source) for row in service_rows(source, mux, False)]
        if page:
            table = snapshot[f"dab_table_{index}"]
            extra = service_rows(table, mux, True)
            technical = {}
            for row in extra:
                if row[2]:
                    technical.setdefault(identity_key(row[0], row[1]), []).append(row)
                else:
                    rows.append((row, table))
            for position, (row, _) in enumerate(rows):
                if not row[2]:
                    continue
                names = TABLE_NAMES.get(row[0], row[0])
                if names.startswith("Radio MediaMarkt ("):
                    names = "Radio MediaMarkt"
                matches = technical.get(identity_key(names, row[1]), [])
                if len(matches) == 1:
                    tech = matches[0]
                    rows[position] = ((row[0], row[1], True, *tech[3:]), (source, table))
        for (_, _, audio, rate, _, sid, _), _ in rows:
            parse_bitrate(rate)
            parse_sid(sid, audio)
        yield mux, grouped[mux], rows


TABLE_NAMES = {
    "Radio Soundportal (MUX)": "Radio Soundportal",
    "Antenne Salzburg MUX": "Antenne Salzburg",
    "kronehit EurodanceXPress": "Eurodance X-Press",
}


def identity_key(name, operator):
    return name_key(name), name_key(operator or "")


def populate(db, snapshot, add_site, programmes, fm_programmes, config):
    register = snapshot["rtr"]
    for mux, assignments, services in read_muxes(snapshot):
        index, first = assignments[0]
        code = first["gebiet_code"]
        ensemble_id = f"at-mux-{code}"
        db.execute("INSERT INTO dab_ensembles (ensemble_id, country_code, name, operator) VALUES (?, 'AT', ?, ?)",
                   (ensemble_id, mux, first["veranstalter_name"]))
        for field, column in (("name", "gebiet_name"), ("operator", "veranstalter_name")):
            add_source(db, "dab_ensemble", ensemble_id, field, first[column], register, f"data[{index}], {column}")
        for index, row in assignments:
            if row["gebiet_code"] != code:
                raise ValueError(f"Inconsistent RTR area code for {mux}")
            locator = f"data[{index}], {row['funkst_name']}, {row['funkst_channel']}"
            site_id = add_site(row, locator)
            channel = row["funkst_channel"]
            hz = row["funkst_frequenz"] * 1_000_000
            if not re.fullmatch(r"(?:[5-9]|1[0-3])[A-F]", channel) or hz != int(hz) or not 174e6 <= hz <= 240e6:
                raise ValueError(f"Invalid DAB channel/frequency: {channel}, {hz}")
            transmitter_id = f"{ensemble_id}-{site_id}-{channel}"
            erp = row["funkst_leistung_kw"]
            db.execute("""
                INSERT INTO dab_transmitters VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (transmitter_id, ensemble_id, site_id, channel, int(hz),
                      float(erp * 1000) if erp is not None else None, row["funkst_polarisation"]))
            for field, column in (("ensemble_id", "gebiet_name"), ("site_id", "funkst_name"),
                                  ("channel", "funkst_channel"), ("frequency_hz", "funkst_frequenz"),
                                  ("erp_max_w", "funkst_leistung_kw"), ("polarization", "funkst_polarisation")):
                unit = {"frequency_hz": " MHz", "erp_max_w": " kW"}.get(field, "")
                value = row[column]
                add_source(db, "dab_transmitter", transmitter_id, field,
                           f"{value}{unit}" if value is not None else None, register, f"{locator}, {column}")

        seen = set()
        for (name, operator, audio, rate, extra, raw_sid, locator), evidence in services:
            source, technical = evidence if isinstance(evidence, tuple) else (evidence, evidence)
            identity_locator = f"Current RTR programme list: {name}" if source is not technical else locator
            sid = parse_sid(raw_sid, audio)
            bitrate = parse_bitrate(rate)
            identity = identity_key(name, operator)
            dedup_key = (identity, audio, sid, bitrate, json.dumps(extra, sort_keys=True))
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            programme_id = None
            if audio:
                fm_identity = identity
                mapping = config.get("dab_fm_names", {}).get(name)
                if mapping and identity[1] == name_key(mapping[0]):
                    fm_identity = identity_key(*mapping[1:])
                programme_id = fm_programmes.get(fm_identity)
                if programme_id is None:
                    # An unconfirmed regional service gets its own programme within its multiplex.
                    programme_id = f"{ensemble_id}-programme-{'-'.join('-'.join(part.split()) for part in identity)}"
                    if programme_id not in programmes:
                        aliases = config["aliases"].get(name, [])
                        programmes[programme_id] = {"name": name, "aliases": aliases}
                        db.execute("INSERT INTO programmes (programme_id, name, country_code, region, aliases) VALUES (?, ?, 'AT', ?, ?)",
                                   (programme_id, name, mux if mux.startswith("MUX II -") else None, json.dumps(aliases)))
                        add_source(db, "programme", programme_id, "name", name, source, identity_locator)
            identity_hash = sha256(json.dumps((name, operator, audio, sid)).encode("utf-8")).hexdigest()[:20]
            service_id = f"{ensemble_id}-service-{identity_hash}"
            ecc_config = config["ecc"]
            ecc = int(ecc_config["value"], 16) if audio and sid and f"{sid:04X}"[0] == ecc_config["pi_prefix"] else None
            extra_json = json.dumps(extra, ensure_ascii=False, sort_keys=True)
            db.execute("INSERT INTO dab_services VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (service_id, ensemble_id, programme_id, name, operator, "audio" if audio else "data",
                        sid, ecc, bitrate, extra_json))
            for field, value in (("name", name), ("operator", operator), ("service_type", "audio" if audio else "data"),
                                 ("sid", raw_sid), ("bitrate_kbps", rate), ("additional_services", extra_json),
                                 ("programme_id", name if programme_id else None)):
                if field in {"sid", "bitrate_kbps", "additional_services"}:
                    add_source(db, "dab_service", service_id, field, value, technical, locator)
                else:
                    add_source(db, "dab_service", service_id, field, value, source, identity_locator)
            if ecc is not None:
                add_source(db, "dab_service", service_id, "ecc", ecc_config["value"],
                           ecc_config, ecc_config["locator"], "standard", "derived")
