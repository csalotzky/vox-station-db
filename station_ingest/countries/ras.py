"""South Tyrol's RAS service tables. The multiplex stays in Italy."""
from collections import defaultdict
import json
import re

from ..html_tables import TableReader
from ..identifiers import STANDARD, derive_ecc
from ..relays import match_by_country
from ..storage import add_source

URL = "https://www.ras.bz.it/de/radio/technik-dab/"
ENSEMBLES = {"RAS1-DAB", "RAS2-DAB", "DABMEDIA"}
# Require both SId and long label. A changed assignment needs another review.
# Short labels are retained as source metadata, never used as fuzzy aliases.
IDENTITIES = {
    "5201": ("Rai Radio1 TAA", "IT", "Rai Radio 1 TAA"),
    "5202": ("Rai Radio2 TAA", "IT", "Rai Radio 2 TAA"),
    "5203": ("Rai Radio3", "IT", "Rai Radio 3"),
    "5404": ("RAI SÜDTIROL", "IT", "Rai Südtirol"),
    "D313": ("RAS BAYERN 3", "DE", "Bayern 3"),
    "D314": ("RAS BR-KLASSIK", "DE", "BR-Klassik"),
    "D315": ("RAS BR24", "DE", "BR24"),
    "DF95": ("RAS die Maus", "DE", "Die Maus"),
    "D220": ("RAS Dlf Kultur", "DE", "Deutschlandfunk Kultur"),
    "42F2": ("RAS SwissClassic", "CH", "Radio Swiss Classic"),
    "42F1": ("RAS Swiss Pop", "CH", "Radio Swiss Pop"),
    "D210": ("RAS Dlf", "DE", "Deutschlandfunk"),
    "A201": ("RAS OE 1", "AT", "Ö1", "ORF Ö1"),
    "AA0A": ("RAS ORF R-Tirol", "AT", "ORF Radio Tirol", "ORF Tirol"),
    "A203": ("RAS OE 3", "AT", "Hitradio Ö3", "ORF Hitradio Ö3"),
    "A213": ("RAS FM 4", "AT", "ORF FM4", "FM4 | ORF"),
    "D411": ("RAS BAYERN 1", "DE", "Bayern 1 Oberbayern"),
    "D312": ("RAS BAYERN 2", "DE", "Bayern 2"),
    "DF16": ("RAS BR Heimat", "DE", "BR Heimat"),
    "43A1": ("RAS R. RUMANTSCH", "CH", "Radio Rumantsch", "Radio RTR"),
    "42F3": ("RAS Swiss Jazz", "CH", "Radio Swiss Jazz"),
    "43E2": ("RAS RSI Rete 2", "CH", "RSI Rete Due"),
    "D230": ("RAS Dlf Nova", "DE", "Deutschlandfunk Nova", "Deutschlandfunk Nova | DLF"),
    "1258": ("RAS Beats Radio", "DE", "Beats Radio"),
    "5F37": ("R. Grüne Welle", "IT", "Radio Grüne Welle"),
    "5F1F": ("Radio 2000", "IT", "Radio 2000"),
    "5400": ("Radio Holiday", "IT", "Radio Holiday"),
    "5388": ("Radio Dolomiti", "IT", "Radio Dolomiti"),
    "5F0B": ("Die Antenne", "IT", "Die Antenne"),
    "5F54": ("ERF Südtirol", "IT", "ERF Südtirol", "ERF Suedtirol"),
    "5FCD": ("R.Maria Südtirol", "IT", "Radio Maria Südtirol"),
    "544B": ("R.Sacra Famiglia", "IT", "Radio Sacra Famiglia"),
    "5F55": ("StadtRadio Meran", "IT", "StadtRadio Meran"),
    "5495": ("R Italia Anni 60", "IT", "Radio Italia Anni 60 Trentino Alto Adige"),
    "5F5F": ("NBC Rete Regione", "IT", "NBC Rete Regione", "Radio NBC Rete Regione", "Radio NBC Rete Regione Bolzano"),
}
DISPUTED = {"5146", "5F51", "5032", "9000"}


def parse(html):
    tables = {}
    for part in re.split(r"<h2\b[^>]*>", html, flags=re.I)[1:]:
        heading, _, body = part.partition("</h2>")
        ensemble = next((name for name in ENSEMBLES if name in heading), None)
        if not ensemble:
            continue
        reader = TableReader()
        reader.feed(body)
        if ensemble in tables or len(reader.tables) != 1:
            raise ValueError(f"Ambiguous RAS table: {ensemble}")
        rows = reader.tables[0][1]
        if len(rows) < 2 or rows[0][:5] != ["Label", "Short Label", "Subch.ID", "Serv.ID", "kbit/s"]:
            raise ValueError(f"Unexpected RAS columns: {ensemble}")
        services = tables[ensemble] = {}
        for row in rows[1:]:
            if len(row) < 6 or row[-1] != "DAB+" or not all(row[:5]):
                raise ValueError(f"Invalid RAS service: {row}")
            label, short, sub, sid, rate = row[:5]
            sid = sid.upper()
            if not re.fullmatch("[0-9A-F]{4}", sid) or sid == "0000" or int(rate) <= 0:
                raise ValueError(f"Invalid RAS code or bitrate: {row}")
            value = (label, short, sub, int(rate))
            if services.setdefault(sid, value) != value:
                raise ValueError(f"Conflicting RAS rows for {ensemble} {sid}")
    if tables.keys() != ENSEMBLES:
        raise ValueError("Missing RAS ensemble")
    return tables


def populate(db, source, catalogues):
    groups = defaultdict(dict)
    for ensemble, services in parse(source["content"]).items():
        eid = "it-ras-" + ensemble.lower()
        db.execute("INSERT INTO dab_ensembles(ensemble_id,country_code,name) VALUES (?,'IT',?)", (eid, ensemble))
        add_source(db, "dab_ensemble", eid, "name", ensemble, source, ensemble, "broadcaster", "reported")
        for sid, (label, short, sub, rate) in services.items():
            service = f"{eid}-{sid.lower()}"
            locator = f"{ensemble}, Subch.ID {sub}, Serv.ID {sid}"
            identity = IDENTITIES.get(sid)
            verified = identity and identity[0] == label and sid not in DISPUTED
            country, name, *aliases = identity[1:] if verified else ("IT", label)
            code = int(sid, 16)
            ecc = derive_ecc(code, country) if verified else None
            # Reuse an unambiguous exact FM identity, including its existing matches.
            existing = db.execute("""
                SELECT DISTINCT p.programme_id FROM programmes p JOIN fm_transmissions f USING(programme_id)
                WHERE f.transmission_id LIKE 'it-%' AND p.country_code=? AND p.name=?
                  AND f.pi=? AND f.ecc=? AND p.region IS NULL
            """, (country, name, code, ecc)).fetchall()
            if len(existing) == 1:
                pid = existing[0][0]
            else:
                pid = service + "-programme"
                db.execute("INSERT INTO programmes(programme_id,name,country_code,aliases) VALUES (?,?,?,?)",
                           (pid, name, country, json.dumps([label, short, *aliases], ensure_ascii=False)))
            add_source(db, "programme", pid, "name", label, source, locator, "broadcaster", "reported")
            db.execute("""INSERT INTO dab_services
                (service_id,ensemble_id,programme_id,name,service_type,sid,ecc,bitrate_kbps)
                VALUES (?,?,?,?,'audio',?,?,?)""", (service, eid, pid, label, code, ecc, rate))
            for field, value in (("name", label), ("short_label", short), ("sid", sid), ("bitrate_kbps", rate)):
                add_source(db, "dab_service", service, field, value, source, locator, "broadcaster", "reported")
            if ecc is None:
                continue
            add_source(db, "dab_service", service, "ecc", f"{ecc:02X}", STANDARD,
                       f"Table 3, {country}, {label}, {sid}", "standard", "derived")
            if not db.execute("SELECT 1 FROM stream_matches WHERE programme_id=?", (pid,)).fetchone():
                groups[country][pid] = {"name": name, "aliases": aliases}
    match_by_country(db, groups, catalogues)
