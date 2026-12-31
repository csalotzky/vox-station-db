"""Store a service register when it does not identify the carrying ensemble."""

from collections import defaultdict
from dataclasses import dataclass
import re

from .normalization import name_key
from .storage import add_source


@dataclass(frozen=True)
class DabAssignment:
    sid: str
    name: str
    source: dict
    locator: str
    eid: str | None = None
    ensemble_name: str | None = None
    block: str | None = None
    bitrate_kbps: int | None = None
    aliases: tuple[str, ...] = ()
    lineup_url: str | None = None
    lineup_network: str | None = None


def populate_sid_register(db, country, programmes, records, ecc):
    records = [row if isinstance(row, DabAssignment) else DabAssignment(*row) for row in records]
    names = defaultdict(set)
    for programme_id, programme in programmes.items():
        for label in (programme["name"], *programme["aliases"]):
            names[name_key(label)].add(programme_id)
    sid_names = defaultdict(set)
    for record in records:
        sid_names[record.sid].add(name_key(record.name))

    ensembles = set()
    added = set()
    references = set()
    new_programmes = {}
    for record in records:
        sid, name, source, locator = record.sid, record.name, record.source, record.locator
        descriptor = record.ensemble_name or "Ensemble unspecified"
        ensemble_key = record.eid or name_key(descriptor).replace(" ", "-")
        ensemble = f"{country.lower()}-dab-{ensemble_key.lower()}"
        if ensemble not in ensembles:
            db.execute("INSERT INTO dab_ensembles (ensemble_id,country_code,name,eid) VALUES (?,?,?,?)",
                       (ensemble, country, descriptor, int(record.eid, 16) if record.eid else None))
            ensembles.add(ensemble)

        if not re.fullmatch(r"[0-9A-F]{4}", sid) or sid == "0000" or not name_key(name):
            raise ValueError(f"Invalid DAB service ID or name at {locator}")
        normalized = name_key(name)
        matches = names[normalized] or {programme for alias in record.aliases for programme in names[name_key(alias)]}
        if normalized in new_programmes:
            programme_id = new_programmes[normalized]
        elif len(matches) == 1:
            programme_id = next(iter(matches))
        else:
            programme_id = f"{country.lower()}-dab-programme-{normalized.encode().hex()}"
            if programme_id not in programmes:
                # An ambiguous FM name must not transfer its FM candidates to a DAB variant.
                db.execute("INSERT INTO programmes (programme_id,name,country_code) VALUES (?,?,?)",
                           (programme_id, name, country))
                if not matches:
                    programmes[programme_id] = {"name": name, "aliases": list(record.aliases)}
                new_programmes[normalized] = programme_id
                add_source(db, "programme", programme_id, "name", name, source, locator)
        if programme_id in programmes and record.aliases:
            aliases = programmes[programme_id]["aliases"]
            programmes[programme_id]["aliases"] = list(dict.fromkeys([*aliases, *record.aliases]))
        service_id = f"{ensemble}-{sid.lower()}-{programme_id}"
        # The current radio key has no ensemble dimension.
        resolved_ecc = int(ecc["value"], 16) if (
            sid.startswith(ecc["pi_prefix"]) and len(sid_names[sid]) == 1
        ) else None
        if service_id not in added:
            db.execute("""INSERT INTO dab_services
                          (service_id,ensemble_id,programme_id,name,service_type,sid,ecc,bitrate_kbps)
                          VALUES (?,?,?,?,'audio',?,?,?)""",
                       (service_id, ensemble, programme_id, name, int(sid, 16), resolved_ecc, record.bitrate_kbps))
            added.add(service_id)
            if resolved_ecc is not None:
                add_source(db, "dab_service", service_id, "ecc", ecc["value"], ecc, ecc["locator"],
                           "standard", "derived")
        if record.lineup_url:
            key = (service_id, record.lineup_url)
            if key not in references:
                add_source(db, "dab_service", service_id, "name", name,
                           {**source, "url": record.lineup_url}, "Published programme line-up", "broadcaster", "reported")
                if record.lineup_network:
                    add_source(db, "dab_service", service_id, "subsequent_lineup_network", record.lineup_network,
                               {**source, "url": record.lineup_url}, "AKOS 2026, Table 22", "authority", "reported")
                references.add(key)
        for kind, key_id, field, raw in (
            ("dab_service", service_id, "sid", sid), ("dab_service", service_id, "name", name),
            ("dab_service", service_id, "bitrate_kbps", record.bitrate_kbps),
            ("dab_ensemble", ensemble, "eid", record.eid), ("dab_ensemble", ensemble, "listed_blocks", record.block),
        ):
            key = (kind, key_id, field, source["url"], locator)
            if raw is not None and key not in references:
                add_source(db, kind, key_id, field, raw, source, locator)
                references.add(key)


def read_sid_supplement(data):
    for row in data["services"]:
        source = data["source"]
        if "source_url" in row:
            source = {**source, "url": row["source_url"]}
        yield DabAssignment(row["sid"], row["name"], source, row.get("locator", data["locator"]),
                            ensemble_name=row.get("ensemble_name", data.get("ensemble_name")),
                            block=row.get("block"), bitrate_kbps=row.get("bitrate_kbps"),
                            aliases=tuple(row.get("aliases", ())), lineup_url=row.get("lineup_url", data.get("lineup_url")),
                            lineup_network=row.get("lineup_network"))
