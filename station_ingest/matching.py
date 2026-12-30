"""Find stream candidates and carry forward reviewed Radio Browser matches."""

from collections import defaultdict
from decimal import Decimal
import re
from urllib.parse import urlsplit
from uuid import UUID

from .normalization import name_key

FM_LABEL = re.compile(r"(?<![\w.,])((?:8[7-9]|9\d|10[0-8])[.,]\d)(?!\d)(?:\s*mhz\b)?", re.I)
TECH_LABEL = re.compile(
    r'(?:\s+|\s*[|–-]\s*)(?:\((?:HQ|HD|(?:\d{2,3}\s*k(?:bps|bit/s)?(?:\s+(?:HLS|MP3|AAC))?)|MP3|AAC)\)'
    r'|(?:HQ|HD|MP3|AAC|\d{2,3}\s*k(?:bps|bit/s)?(?:\s+(?:HLS|MP3|AAC))?))\s*$', re.I
)


def radio_label(label):
    while suffix := TECH_LABEL.search(label):
        label = label[:suffix.start()]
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


def station_frequencies(station):
    label = station["name"]
    frequency = station.get("frequency")
    return label_frequencies(f"{label} {frequency}" if frequency else label)


def homepage_host(url):
    return (urlsplit(url or "").hostname or "").casefold().removeprefix("www.")


def relevance(programme, station, sites, frequencies):
    station_name = radio_label(station["name"])
    canonical = radio_label(programme["name"])
    aliases = [radio_label(label) for label in programme["aliases"]]
    state = name_key(station.get("state") or "")
    locality = name_key(station.get("locality") or "")
    region = name_key(programme.get("region") or "")
    # Identity evidence precedes endpoint health and popularity.
    name_match = 2 if station_name == canonical else int(station_name in aliases)
    location_match = int(bool((sites | {region}) & ({state, locality} - {""})))
    frequency_match = int(bool(frequencies & station_frequencies(station)))
    homepage = homepage_host(programme.get("website_url"))
    homepage_match = int(bool(homepage and homepage == homepage_host(station.get("homepage"))))
    health = {1: 2, 0: 0}.get(station.get("lastcheckok"), 1)
    return frequency_match, location_match, name_match, homepage_match, health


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


RELAXED_REASON = "relaxed name match"


def relaxed_tokens(label, ignored):
    return set(radio_label(label).split()) - ignored


def relaxed_hits(programme, station_tokens, ignored):
    """Stations whose name words contain every distinctive word of the programme name.

    Used only when the exact tier found nothing. One direction only: the programme's
    words must be a subset of the station's words, with at least one word of four or
    more letters, and the station's state must not contradict the programme's.
    """
    wanted = relaxed_tokens(programme["name"], ignored)
    if not any(len(word) >= 4 and not word.isdigit() for word in wanted):
        return []
    states = programme.get("states")
    hits = []
    for station, tokens in station_tokens:
        state = name_key(station.get("state") or "")
        if wanted <= tokens and not (states and state and state not in states):
            hits.append(station)
    return hits


SHARED_PI_REASON = "carried by shared PI"


def brand_tokens(name, ignored):
    return {word for word in name_key(name).split() if len(word) >= 3 and not word.isdigit() and word not in ignored}


def carry_shared_pi(db, programmes, stations_by_uuid, source_url, generic_words):
    """Give a programme without candidate the candidates of spellings that share its (ECC, PI).

    Two guards must hold for the PI group: every spelling shares a brand word (three or more
    letters, generic words ignored) and the spellings with candidates have one candidate set.
    Returns (candidates added, groups blocked); carried rows are candidates ranked from 1 because
    the programme has none of its own.
    """
    ignored = {word for label in generic_words for word in name_key(label).split()}
    own = defaultdict(list)
    for programme_id, uuid in db.execute("SELECT programme_id, radio_browser_uuid FROM stream_matches ORDER BY rank"):
        own[programme_id].append(uuid)
    groups = defaultdict(set)
    for programme_id, ecc, pi in db.execute(
        "SELECT DISTINCT programme_id, ecc, pi FROM fm_transmissions WHERE pi IS NOT NULL AND pi != 0 AND ecc IS NOT NULL"
    ):
        if programme_id in programmes:
            groups[ecc, pi].add(programme_id)
    sources, blocked = defaultdict(dict), 0
    for members in groups.values():
        if len(members) < 2 or all(own[member] for member in members):
            continue
        sets = {tuple(own[member]) for member in members if own[member]}
        if not sets:
            continue
        tokens = [brand_tokens(programmes[member]["name"], ignored) for member in members]
        if not all(tokens) or not set.intersection(*tokens) or len({frozenset(item) for item in sets}) > 1:
            blocked += 1
            continue
        origin = min((member for member in members if own[member]), key=lambda member: programmes[member]["name"])
        for member in members:
            if not own[member]:
                for uuid in own[origin]:
                    sources[member].setdefault(uuid, programmes[origin]["name"])
    api_root = source_url.split("/json/", 1)[0]
    added = 0
    for programme_id, carried in sources.items():
        for rank, (uuid, spelling) in enumerate(carried.items(), 1):
            station = stations_by_uuid[uuid]
            db.execute("""
                INSERT INTO stream_matches (
                    programme_id, radio_browser_uuid, rank, status, reviewed_on,
                    evidence_url, stream_url, notes
                ) VALUES (?, ?, ?, 'candidate', NULL, ?, ?, ?)
            """, (programme_id, uuid, rank, f"{api_root}/json/stations/byuuid/{uuid}",
                  station.get("url_resolved") or station.get("url"),
                  f"{SHARED_PI_REASON[0].upper()}{SHARED_PI_REASON[1:]} from {spelling}. "
                  f"Radio Browser name: {station['name']}"))
            added += 1
    return added, blocked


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


def import_streams(db, programmes, source_url, stations, reviews, *, national_ids=(), country_candidates=None,
                   relaxed_names=None, shared_pi=None):
    """Store stream candidates; return the programmes with several relaxed name hits.

    relaxed_names enables the relaxed name tier for programmes without an exact
    candidate: {"generic_words": [...], "state_names": [...]} are ignored name words.
    shared_pi ({"generic_words": [...]}) enables the shared-PI carry after both tiers.
    """
    stations_by_name = defaultdict(list)
    stations_by_uuid = {}
    locations = defaultdict(set)
    frequencies = defaultdict(set)
    for programme_id, site, locality, hz in db.execute("""
        SELECT programme_id, name, locality, frequency_hz
        FROM fm_transmissions LEFT JOIN transmitter_sites USING (site_id)
    """):
        if programme_id in programmes:
            locations[programme_id].update(name_key(value) for value in (site, locality) if value)
            frequencies[programme_id].add(hz)
    all_sites = sorted(set().union(*locations.values()), key=lambda site: (-len(site), site))
    for station in stations:
        station["label_frequencies"] = station_frequencies(station)
        for label in sorted(set(catalogue_labels(station["name"], all_sites))):
            stations_by_name[compact(label)].append(station)
        stations_by_uuid[station["stationuuid"]] = station

    ignored = set()
    station_tokens = []
    if relaxed_names:
        for label in relaxed_names.get("generic_words", []) + relaxed_names.get("state_names", []):
            ignored.update(name_key(label).split())
        station_tokens = [(station, relaxed_tokens(station["name"], ignored)) for station in stations]
    relaxed_unique, ambiguous = 0, []

    reviews_by_programme = defaultdict(dict)
    for review in reviews:
        reviews_by_programme[review["programme_id"]][review["radio_browser_uuid"]] = review

    for programme_id, website, region in db.execute("SELECT programme_id, website_url, region FROM programmes"):
        if programme_id in programmes:
            programmes[programme_id].update(website_url=website, region=region)
    api_root = source_url.split("/json/", 1)[0]
    for programme_id, programme in programmes.items():
        sites = locations[programme_id]
        candidates = country_candidates(programme_id, programme, stations) if country_candidates else None
        if candidates is None:
            localities = sites if programme_id not in national_ids else set()
            candidates = catalogue_candidates(programme, localities, frequencies[programme_id], stations_by_name)
            if relaxed_names and not candidates:
                hits = relaxed_hits(programme, station_tokens, ignored)
                if len(hits) == 1:
                    candidates[hits[0]["stationuuid"]] = (hits[0], RELAXED_REASON, None)
                    relaxed_unique += 1
                elif hits:
                    ambiguous.append((programme_id, [hit["stationuuid"] for hit in hits]))
        programme_reviews = reviews_by_programme[programme_id]
        for uuid in programme_reviews:
            if uuid in stations_by_uuid:
                candidates.setdefault(uuid, (stations_by_uuid[uuid], "Previously reviewed UUID", None))
            else:
                print(f"Review needed: {programme['name']} UUID {uuid} is absent from the catalogue")

        accepted_frequencies = frequencies[programme_id].union(
            *(label_frequencies(label) for label in [programme["name"], *programme["aliases"]])
        )
        official = programme.get("official_stream")
        if official:
            for station in stations:
                if (station.get("url_resolved") or station.get("url")) == official["url"]:
                    candidates[station["stationuuid"]] = (station, "Official programme stream", official["source_url"])

        def ordered_candidate(item):
            uuid, (station, reason, _) = item
            score = relevance(programme, station, sites, accepted_frequencies)
            exact_stream = bool(official and (station.get("url_resolved") or station.get("url")) == official["url"])
            return (-int(exact_stream), int(reason == RELAXED_REASON), *(-value for value in score),
                    -(station.get("votes") or 0), uuid)

        for candidate_rank, (uuid, (station, reason, evidence)) in enumerate(
            sorted(candidates.items(), key=ordered_candidate), 1
        ):
            if str(UUID(uuid)) != uuid:
                raise ValueError(f"Invalid Radio Browser UUID: {uuid}")
            review = programme_reviews.get(uuid)
            stream = station.get("url_resolved") or station.get("url")
            if not stream:
                continue
            status, rank, reviewed_on = "candidate", candidate_rank, None
            evidence = evidence or f"{api_root}/json/stations/byuuid/{uuid}"
            notes = f"{reason}. Radio Browser name: {station['name']}"
            if review and review["stream_url"] == stream:
                status, rank = review["status"], int(review["rank"]) if review["rank"] else candidate_rank
                reviewed_on, evidence, notes = review["reviewed_on"], review["evidence_url"], review["notes"]
            elif review:
                print(f"Review needed: {programme['name']} UUID {uuid} changed URL")
                notes += f". Reviewed URL: {review['stream_url']}"
            elif official and official["url"] == stream:
                status, evidence = "approved", official["source_url"]
                reviewed_on = official.get("retrieved_on")
                notes = "Exact stream URL published by the broadcaster for this programme"
            db.execute("""
                INSERT INTO stream_matches (
                    programme_id, radio_browser_uuid, rank, status, reviewed_on,
                    evidence_url, stream_url, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (programme_id, uuid, rank, status, reviewed_on, evidence, stream, notes))
    if relaxed_names:
        print(f"Relaxed name match: {relaxed_unique} candidates added, "
              f"{len(ambiguous)} ambiguous programmes without candidate")
    if shared_pi is not None:
        added, blocked = carry_shared_pi(db, programmes, stations_by_uuid, source_url, shared_pi.get("generic_words", []))
        print(f"Shared-PI carry: {added} candidates added, {blocked} groups blocked")
    return ambiguous
