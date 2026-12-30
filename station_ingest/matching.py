"""Find stream candidates and carry forward reviewed Radio Browser matches."""

from collections import defaultdict
from decimal import Decimal
import re
from urllib.parse import urlsplit
from uuid import UUID

from .normalization import name_key

FM_LABEL = re.compile(r"(?<![\w.,])((?:8[7-9]|9\d|10[0-8])[.,]\d)(?!\d)(?:\s*mhz\b)?", re.I)
TECH_LABEL = re.compile(r"(?:\s*(?:\|\s*HQ|-\s*HQ)|\s*\((?:\d{2,3}\s*k(?:bps)?(?:\s+(?:HLS|MP3|AAC))?|HQ)\))\s*$", re.I)


def radio_label(label):
    label = TECH_LABEL.sub("", label)
    stripped = FM_LABEL.sub("", label)
    if stripped != label:
        stripped = re.sub(r"^\W*és\b", "", stripped, flags=re.I)
    result = name_key(stripped)
    return name_key(label) if result in {"", "radio", "fm"} else result


def compact(label):
    return label.replace(" ", "")


def label_frequencies(label):
    return {int(Decimal(match[1].replace(",", ".")) * 1_000_000) for match in FM_LABEL.finditer(label)}


def catalogue_labels(label, locations):
    """Keep place qualifiers and expand labels such as 'Hír FM - Eger / Gyöngyös'."""
    yield radio_label(label)
    first, *others = label.split("/")
    if others and all(name_key(other) in locations for other in others):
        prefix = radio_label(first)
        yield prefix
        for location in locations:
            if prefix.endswith(f" {location}"):
                brand = prefix.removesuffix(f" {location}")
                for other in others:
                    yield f"{brand} {name_key(other)}"

    left, dash, right = label.partition("-")
    if dash:
        prefix, suffix = radio_label(left), name_key(right)
        if any(prefix.endswith(f" {site}") and suffix.startswith(f"{site} ") for site in locations):
            yield prefix


def catalogue_candidates(programme, sites, frequencies, stations_by_label):
    candidates = {}
    labels = [programme["name"], *programme["aliases"]]
    states = programme.get("catalogue_states")
    programme_frequencies = frequencies.union(*(label_frequencies(label) for label in labels))
    for label in labels:
        base = radio_label(label)
        names = {compact(base): "Normalized programme name or alias"}
        for site in sites:
            if base.startswith(f"{site} "):
                by_site = [f"{base.removeprefix(site + ' ')} {site}"]
            elif base.endswith(f" {site}"):
                by_site = [f"{site} {base.removesuffix(' ' + site)}"]
            else:
                by_site = [f"{base} {site}", f"{site} {base}"]
            for name in by_site:
                names.setdefault(compact(name), "Programme name and locality")
        for name, reason in names.items():
            for station in stations_by_label[name]:
                # When a directory label names a frequency, require a frequency
                # from the NMHH rows or one of the programme's labels.
                listed = station["label_frequencies"]
                state_matches = states is None or name_key(station.get("state") or "") in states
                if state_matches and (not listed or listed & programme_frequencies):
                    candidates.setdefault(station["stationuuid"], (station, reason, None))
    return candidates


def stream_key(url):
    parts = urlsplit(url)
    host = parts.hostname or ""
    if host.endswith(".rcs.revma.com"):
        return "rcs.revma.com", None, parts.path.rstrip("/")
    return host, parts.port, parts.path.rstrip("/")


def stream_url_candidates(stations, urls, reason, evidence):
    keys = {stream_key(url) for url in urls}
    return {
        station["stationuuid"]: (station, reason, evidence)
        for station in stations
        if any(stream_key(station[field]) in keys for field in ("url", "url_resolved"))
    }


def import_streams(db, programmes, source_url, stations, reviews, *, national_ids=(), country_candidates=None):
    stations_by_name = defaultdict(list)
    stations_by_uuid = {}
    locations = defaultdict(set)
    frequencies = defaultdict(set)
    for programme_id, site, hz in db.execute("""
        SELECT programme_id, name, frequency_hz
        FROM fm_transmissions JOIN transmitter_sites USING (site_id)
    """):
        if programme_id in programmes:
            locations[programme_id].add(name_key(site))
            frequencies[programme_id].add(hz)
    all_sites = sorted(set().union(*locations.values()), key=lambda site: (-len(site), site))
    for station in stations:
        station["label_frequencies"] = label_frequencies(station["name"])
        for label in sorted(set(catalogue_labels(station["name"], all_sites))):
            stations_by_name[compact(label)].append(station)
        stations_by_uuid[station["stationuuid"]] = station

    reviews_by_programme = defaultdict(dict)
    for review in reviews:
        reviews_by_programme[review["programme_id"]][review["radio_browser_uuid"]] = review

    api_root = source_url.split("/json/", 1)[0]
    unmatched = 0
    for programme_id, programme in programmes.items():
        sites = locations[programme_id]
        candidates = country_candidates(programme_id, programme, stations) if country_candidates else None
        if candidates is None:
            localities = sites if programme_id not in national_ids else ()
            candidates = catalogue_candidates(programme, localities, frequencies[programme_id], stations_by_name)
        programme_reviews = reviews_by_programme[programme_id]
        for uuid in programme_reviews:
            if uuid in stations_by_uuid:
                candidates.setdefault(uuid, (stations_by_uuid[uuid], "Previously reviewed UUID", None))
            else:
                print(f"Review needed: {programme['name']} UUID {uuid} is absent from the catalogue")

        if not candidates:
            unmatched += 1
        for uuid, (station, reason, evidence) in sorted(candidates.items()):
            if str(UUID(uuid)) != uuid:
                raise ValueError(f"Invalid Radio Browser UUID: {uuid}")
            review = programme_reviews.get(uuid)
            stream = station["url_resolved"] or station["url"]
            status, rank, reviewed_on = "candidate", None, None
            evidence = evidence or f"{api_root}/json/stations/byuuid/{uuid}"
            notes = f"{reason}. Radio Browser name: {station['name']}"
            if review and review["stream_url"] == stream:
                status, rank = review["status"], int(review["rank"]) if review["rank"] else None
                reviewed_on, evidence, notes = review["reviewed_on"], review["evidence_url"], review["notes"]
            elif review:
                print(f"Review needed: {programme['name']} UUID {uuid} changed URL")
                notes += f". Reviewed URL: {review['stream_url']}"
            db.execute("""
                INSERT INTO stream_matches (
                    programme_id, radio_browser_uuid, rank, status, reviewed_on,
                    evidence_url, stream_url, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (programme_id, uuid, rank, status, reviewed_on, evidence, stream, notes))
    print(f"No Radio Browser candidate for {unmatched} of {len(programmes)} programmes")
