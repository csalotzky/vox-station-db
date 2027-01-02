"""Route identified relays after all adapters finish their local validation."""
from collections import defaultdict

from .identifiers import STANDARD, country_for, derive_ecc
from .matching import import_streams
from .radio_browser import radio_catalogue
from .storage import add_source

# Programme identity evidence, independent of transmitter location. Only exact
# labels qualify. The same code may also be assigned in another ECC area.
# (country, source labels, catalogue spellings)
RELAYS = {
    0xAA0A: ("AT", ("Radio Tirol", "ORF Radio Tirol", "RAS Ö2 Tirol"), ("ORF Radio Tirol", "ORF Tirol")),
    0xA201: ("AT", ("Ö1", "Österreich 1", "RAS Ö1"), ("Ö1", "ORF Ö1")),
    0xA203: ("AT", ("Hitradio Ö3", "RAS Hitradio Ö3"), ("Hitradio Ö3", "ORF Hitradio Ö3")),
    0xA213: ("AT", ("FM4",), ("ORF FM4", "FM4 | ORF")),
    0xA3DD: ("AT", ("Radio Maria Österreich",), ("Radio Maria Austria",)),
    0x43A1: ("CH", ("RAS – Radio Rumantsch", "Radio Rumantsch"), ("Radio Rumantsch", "Radio RTR")),
    0x4F2B: ("CH", ("Radio Argovia",), ("Radio Argovia",)),
    0x43B1: ("CH", ("Radio SRF 1", "SRF 1 AG"), ()),
    0x46B1: ("CH", ("Radio SRF 1", "SRF 1 AG"), ("Radio SRF 1 Aargau Solothurn",)),
    0x49B1: ("CH", ("Radio SRF 1",), ("Radio SRF 1 Ostschweiz",)),
    0x43B2: ("CH", ("Radio SRF 2 Kultur",), ("Radio SRF 2 Kultur",)),
    0x43B3: ("CH", ("Radio SRF 3",), ("Radio SRF 3",)),
    0xD301: ("DE", ("SWR1 Baden-Württemberg",), ("SWR1 Baden-Württemberg",)),
    0xD3A2: ("DE", ("SWR Kultur",), ("SWR Kultur",)),
    0xD3A3: ("DE", ("SWR3",), ("SWR3",)),
    0xDB04: ("DE", ("SWR4 Baden-Württemberg",), ("SWR4 Freiburg",)),
    0x9201: ("DK", ("DR P1 / DR P2",), ()),
    0x9203: ("DK", ("DR P3",), ("DR P3",)),
    0x9C02: ("DK", ("DR P4",), ("DR P4 Syd",)),
    0xC238: ("GB", ("BBC World Service", "BBC WorldService"), ("BBC World Service",)),
}

# Extra catalogues to save with each source snapshot.
CATALOGUES = {"IT": ("AT", "CH", "DE"), "CH": ("DE",), "DE": ("AT", "CH", "DK"),
              "LV": ("GB",), "LT": ("GB",)}


def relay(code, name, country, reported=None):
    owner = country_for(code, reported)
    if code in RELAYS:
        target, labels, aliases = RELAYS[code]
        if name.casefold() in {label.casefold() for label in labels}:
            if reported is not None and owner != target:
                return None
            if target != country and derive_ecc(code, target) is not None:
                return target, aliases
    if owner and owner != country:
        return owner, (name,)
    return None


def match_by_country(db, groups, catalogues):
    for country, programmes in groups.items():
        source = catalogues.get(country)
        if source:
            programmes = programmes.copy()
            retained = defaultdict(set)
            for pid, uuid in db.execute("SELECT programme_id, radio_browser_uuid FROM stream_matches"):
                retained[pid].add(uuid)
            stations = radio_catalogue(source, country)
            for pid in list(programmes):
                if retained[pid]:
                    programme = programmes.pop(pid)
                    import_streams(db, {pid: programme}, source["url"],
                                   [s for s in stations if s["stationuuid"] not in retained[pid]], [])
            if programmes:
                import_streams(db, programmes, source["url"], stations, [])
        else:
            print(f"No cached {country} catalogue for {len(programmes)} relay programmes")


def resolve_relays(db, catalogues):
    """Split homonyms by assignment, never by site or name alone."""
    groups = defaultdict(dict)
    rows = db.execute("""
        SELECT 'fm_transmission', f.transmission_id, p.programme_id, p.name, p.country_code,
               f.pi, f.ecc, f.ecc_origin
        FROM fm_transmissions f JOIN programmes p USING(programme_id)
        WHERE f.pi IS NOT NULL
        UNION ALL
        SELECT 'dab_service', d.service_id, p.programme_id, p.name, p.country_code,
               d.sid, d.ecc, CASE WHEN EXISTS (
                   SELECT 1 FROM record_sources r WHERE r.record_type='dab_service' AND r.record_id=d.service_id
                   AND r.field_name='ecc' AND r.evidence_type='reported'
               ) THEN 'reported' ELSE 'derived' END
        FROM dab_services d JOIN programmes p USING(programme_id)
        WHERE d.sid IS NOT NULL AND d.service_type='audio'
    """).fetchall()
    moves = defaultdict(list)
    for kind, record, pid, name, country, code, ecc, origin in rows:
        if kind == "fm_transmission" and country == "DE" and code == 0xD312 and name in {"BR Klassik", "BR24"}:
            # RAS and German DAB identify D312 as Bayern 2. Retain the conflicting FM evidence.
            db.execute("UPDATE fm_transmissions SET pi_verification='conflicting' WHERE transmission_id=?", (record,))
            continue
        reported = ecc if origin != "derived" else None
        identity = relay(code, name, country, reported)
        local_bbc = name.casefold() == "bbc world service" and (country, code) in {("LT", 0xCBBC), ("LV", 0x91BC)}
        if local_bbc:
            # British content, a locally assigned PI. Keep the local identifier.
            identity = ("GB", ("BBC World Service",))
        if identity and reported is not None:
            origin = "reported"
        if identity:
            target, aliases = identity
            moves[pid, target, aliases].append((kind, record, code, origin, local_bbc))
        elif origin == "derived" and ecc is not None and derive_ecc(code, country) != ecc:
            if name.casefold() == "bbc world service" and (code, ecc) in {(0xCBBC, 0xE2), (0x91BC, 0xE3)}:
                continue
            set_ecc(db, kind, record, None, code, name)

    for (pid, target, aliases), records in moves.items():
        total = db.execute("""SELECT (SELECT COUNT(*) FROM fm_transmissions WHERE programme_id=?)
                           + (SELECT COUNT(*) FROM dab_services WHERE programme_id=?)
                           + (SELECT COUNT(*) FROM fm_pi_ranges WHERE programme_id=?)""", (pid, pid, pid)).fetchone()[0]
        if total != len(records):
            dest = f"{pid}-relay-{target.lower()}-{records[0][2]:04x}"
            db.execute("""INSERT INTO programmes(programme_id,name,country_code,region,aliases)
                          SELECT ?,name,?,region,aliases FROM programmes WHERE programme_id=?""", (dest, target, pid))
            copy_labels(db, pid, dest, records)
        else:
            dest = pid
            db.execute("UPDATE programmes SET country_code=? WHERE programme_id=?", (target, pid))
            db.execute("DELETE FROM stream_matches WHERE programme_id=? AND status='candidate'", (pid,))
        if aliases:
            groups[target][dest] = {"name": aliases[0], "aliases": list(aliases[1:])}
        for kind, record, code, origin, local_bbc in records:
            table, key = TABLES[kind]
            db.execute(f"UPDATE {table} SET programme_id=? WHERE {key}=?", (dest, record))
            if (origin == "derived" or origin is None) and not local_bbc:
                set_ecc(db, kind, record, target, code, aliases[0] if aliases else pid)
    match_by_country(db, groups, catalogues)


TABLES = {"fm_transmission": ("fm_transmissions", "transmission_id"), "dab_service": ("dab_services", "service_id")}


def copy_labels(db, pid, dest, records):
    urls = {row[0] for kind, record, *_ in records for row in db.execute(
        "SELECT source_url FROM record_sources WHERE record_type=? AND record_id=? AND field_name IN ('pi','sid')", (kind, record))}
    for value, url, date, locator, kind in db.execute("""
        SELECT DISTINCT source_value,source_url,retrieved_on,locator,source_type
        FROM record_sources WHERE record_type='programme' AND record_id=? AND field_name='name'
    """, (pid,)).fetchall():
        if not urls or url in urls:
            add_source(db, "programme", dest, "name", value, {"url": url, "retrieved_on": date},
                       locator, kind, "reported")


def set_ecc(db, kind, record, country, code, label):
    value = derive_ecc(code, country)
    if kind == "fm_transmission":
        db.execute("UPDATE fm_transmissions SET ecc=?,ecc_origin=? WHERE transmission_id=?",
                   (value, "derived" if value is not None else None, record))
    else:
        db.execute("UPDATE dab_services SET ecc=? WHERE service_id=?", (value, record))
    db.execute("DELETE FROM record_sources WHERE record_type=? AND record_id=? AND field_name='ecc' AND evidence_type='derived'", (kind, record))
    if value is not None:
        add_source(db, kind, record, "ecc", f"{value:02X}", STANDARD,
                   f"Table 3, {country}, {code:04X}, {label}", "standard", "derived")
