"""Layer 1: expand categories, download article HTML and revisions, keep a revision-keyed cache.

All network access goes through a ``Transport`` object, so the tests run with a fake one. The
real transport sends one request at a time with ``maxlag``, a project User-Agent and a minimum
spacing, and retries throttling answers.
"""

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ..snapshots import temporary_sibling
from .classify import FM_BAND
from .tables import PageInfo, parse_tables
from .values import parse_mhz


class MediaWikiError(Exception):
    """An API error that retrying will not fix."""


class MissingPage(MediaWikiError):
    """The article does not exist (any more)."""


class HttpTransport:
    """One request at a time against ``https://<lang>.wikipedia.org/w/api.php``."""

    def __init__(self, settings, opener=urlopen, sleep=time.sleep, clock=time.monotonic):
        self.settings, self.opener, self.sleep, self.clock = settings, opener, sleep, clock
        self.last_request = None
        self.requests = 0

    def get(self, lang, params):
        query = {**params, "format": "json", "formatversion": "2", "maxlag": str(self.settings.maxlag)}
        url = f"https://{lang}.wikipedia.org/w/api.php?{urlencode(query)}"
        for attempt in range(1, self.settings.max_retries + 1):
            self.wait()
            request = Request(url, headers={"User-Agent": self.settings.user_agent})
            try:
                self.requests += 1
                with self.opener(request, timeout=self.settings.timeout_seconds) as response:
                    data = json.loads(response.read().decode("utf-8"))
                    retry_after = response.headers.get("Retry-After")
            except HTTPError as error:
                if error.code not in {429, 500, 502, 503, 504} or attempt == self.settings.max_retries:
                    raise MediaWikiError(f"HTTP {error.code} for {lang}: {params.get('action')}") from error
                self.backoff(error.headers.get("Retry-After") if error.headers else None, attempt)
                continue
            except (URLError, TimeoutError, json.JSONDecodeError) as error:
                if attempt == self.settings.max_retries:
                    raise MediaWikiError(f"Request failed for {lang}: {error}") from error
                self.backoff(None, attempt)
                continue
            finally:
                self.last_request = self.clock()
            error = data.get("error") if isinstance(data, dict) else None
            if error and error.get("code") == "maxlag":
                if attempt == self.settings.max_retries:
                    raise MediaWikiError("The wiki stayed lagged (maxlag)")
                self.backoff(retry_after, attempt)
                continue
            if error:
                code = error.get("code", "")
                exception = MissingPage if code in {"missingtitle", "nosuchpageid"} else MediaWikiError
                raise exception(f"{code}: {error.get('info', '')}")
            return data
        raise MediaWikiError("Retries exhausted")

    def wait(self):
        if self.last_request is not None:
            remaining = self.settings.min_interval_seconds - (self.clock() - self.last_request)
            if remaining > 0:
                self.sleep(remaining)

    def backoff(self, retry_after, attempt):
        try:
            delay = float(retry_after)
        except (TypeError, ValueError):
            delay = 5.0 * attempt
        self.sleep(min(max(delay, self.settings.min_interval_seconds), 120.0))


@dataclass(frozen=True)
class Member:
    lang: str
    pageid: int
    title: str


def excluded(title, patterns):
    return any(re.search(pattern, title, re.IGNORECASE) for pattern in patterns)


def category_pages(transport, category):
    """Breadth-first walk of a category tree; ``category`` is a ``config.Category``.

    Each subcategory is visited once (cycles are harmless), the walk stops ``category.depth``
    levels below the start category, and ``exclude_title_patterns`` drop pages and subcategories.
    """
    lang = category.lang
    queue = deque([(category.title, 0)])
    visited = {category.title}
    pages = {}
    while queue:
        title, level = queue.popleft()
        params = {"action": "query", "list": "categorymembers", "cmtitle": title, "cmlimit": "500",
                  "cmtype": "page|subcat"}
        while True:
            data = transport.get(lang, params)
            for item in data.get("query", {}).get("categorymembers", []):
                name = item["title"]
                if excluded(name, category.exclude_title_patterns):
                    continue
                if item.get("ns") == 14:
                    if level < category.depth and name not in visited:
                        visited.add(name)
                        queue.append((name, level + 1))
                elif item.get("ns") == 0 or (lang == "es" and item.get("ns") == 104):
                    pages.setdefault(item["pageid"], Member(lang, item["pageid"], name))
            if "continue" not in data:
                break
            params = {**params, **data["continue"]}
    return list(pages.values())


@dataclass
class Meta:
    lang: str
    pageid: int
    title: str
    revid: int | None
    timestamp: str | None
    lat: float | None
    lon: float | None
    wikidata_qid: str | None
    missing: bool = False


def page_meta(transport, lang, titles, batch_size=50):
    """Revision, primary coordinates and Wikidata item of each title, in batches.

    The result is keyed by the requested title; a redirect or a normalized title resolves to the
    page it points at.
    """
    result = {}
    for start in range(0, len(titles), batch_size):
        batch = titles[start:start + batch_size]
        params = {"action": "query", "prop": "revisions|coordinates|pageprops", "titles": "|".join(batch),
                  "rvprop": "ids|timestamp", "coprimary": "primary", "colimit": "max", "ppprop": "wikibase_item",
                  "redirects": "1"}
        merged, alias = {}, {}
        while True:
            data = transport.get(lang, params)
            query = data.get("query", {})
            for key in ("normalized", "redirects"):
                for item in query.get(key, []):
                    alias[item["from"]] = item["to"]
            for page in query.get("pages", []):
                entry = merged.setdefault(page["title"], {"title": page["title"]})
                for key, value in page.items():
                    if key in {"revisions", "coordinates"}:
                        entry.setdefault(key, []).extend(value)
                    else:
                        entry[key] = value
            if "continue" not in data:
                break
            params = {**params, **data["continue"]}
        for requested in batch:
            title = requested
            for _ in range(4):
                title = alias.get(title, title)
            page = merged.get(title)
            if page is None:
                continue
            revisions = page.get("revisions") or []
            coordinates = next(iter(page.get("coordinates") or []), {})
            result[requested] = Meta(
                lang, page.get("pageid", 0), title, revisions[0]["revid"] if revisions else None,
                revisions[0].get("timestamp") if revisions else None, coordinates.get("lat"), coordinates.get("lon"),
                (page.get("pageprops") or {}).get("wikibase_item"), missing=bool(page.get("missing")) or not revisions)
    return result


@dataclass
class PageRecord:
    lang: str
    title: str
    pageid: int
    revid: int
    timestamp: str | None
    lat: float | None
    lon: float | None
    wikidata_qid: str | None
    html: str
    sha256: str
    retrieved_on: str

    @property
    def info(self):
        return PageInfo(self.lang, self.title, self.pageid, self.revid, self.wikidata_qid, self.lat, self.lon)

    @property
    def permalink(self):
        return self.info.permalink


def html_digest(html):
    return sha256(html.encode("utf-8")).hexdigest()


class Cache:
    """One JSON file per ``(lang, pageid, revid)`` under ``<root>/<lang>/``."""

    def __init__(self, root):
        self.root = Path(root)

    def path(self, lang, pageid, revid):
        return self.root / lang / f"{pageid}-{revid}.json"

    def has(self, lang, pageid, revid):
        return self.path(lang, pageid, revid).is_file()

    def load(self, lang, pageid, revid):
        path = self.path(lang, pageid, revid)
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            record = PageRecord(**value)
        except (OSError, ValueError, TypeError) as error:
            raise ValueError(f"Unreadable cache file {path}: {error}") from error
        if record.sha256 != html_digest(record.html):
            raise ValueError(f"Cache file {path} does not match its checksum")
        return record

    def store(self, record):
        path = self.path(record.lang, record.pageid, record.revid)
        with temporary_sibling(path) as temporary:
            temporary.write_text(json.dumps(record.__dict__, ensure_ascii=False) + "\n", encoding="utf-8")
        return path


def fetch_record(transport, meta, today):
    """Download one article revision with ``action=parse``; raises ``MissingPage`` if it is gone."""
    data = transport.get(meta.lang, {"action": "parse", "page": meta.title, "prop": "text|revid|displaytitle",
                                     "redirects": "1", "disableeditsection": "1"})
    parsed = data.get("parse")
    if not parsed:
        raise MissingPage(f"No parse result for {meta.title}")
    html = parsed["text"]
    return PageRecord(meta.lang, parsed["title"], parsed["pageid"], parsed["revid"], meta.timestamp, meta.lat, meta.lon,
                      meta.wikidata_qid, html, html_digest(html), today)


@dataclass
class CollectResult:
    records: list = field(default_factory=list)
    listed: int = 0
    downloaded: int = 0
    from_cache: int = 0
    missing: list = field(default_factory=list)
    redirected: list = field(default_factory=list)


def collect(transport, cache, settings, categories, today=None):
    """Expand the categories and make sure every page revision is in the cache.

    A page whose revision is already cached is not downloaded again. The returned records are in
    category order without duplicates.
    """
    today = today or datetime.now(timezone.utc).date().isoformat()
    result = CollectResult()
    seen = set()
    for category in categories:
        members = [member for member in category_pages(transport, category) if (member.lang, member.pageid) not in seen]
        seen.update((member.lang, member.pageid) for member in members)
        result.listed += len(members)
        metas = page_meta(transport, category.lang, [member.title for member in members], settings.batch_size)
        for member in members:
            meta = metas.get(member.title)
            if meta is None or meta.missing:
                result.missing.append((member.lang, member.title))
                continue
            if member.title != meta.title:
                result.redirected.append((member.title, meta.title))
            if cache.has(meta.lang, meta.pageid, meta.revid):
                result.records.append(cache.load(meta.lang, meta.pageid, meta.revid))
                result.from_cache += 1
                continue
            try:
                record = fetch_record(transport, meta, today)
            except MissingPage:
                result.missing.append((member.lang, member.title))
                continue
            cache.store(record)
            result.records.append(record)
            result.downloaded += 1
    return result


def has_fm_numbers(record):
    """Prefilter: does any table cell of the article hold a number in the FM band?"""
    low, high = FM_BAND
    for table in parse_tables(record.html, record.info):
        for row in table.body_rows:
            for cell in row.cells:
                if any(low <= value <= high for value in parse_mhz(cell.text)):
                    return True
    return False


def manifest(records):
    """The small snapshot content: which revisions a build used, with their checksums."""
    return [{"lang": record.lang, "title": record.title, "pageid": record.pageid, "revid": record.revid,
             "sha256": record.sha256} for record in records]


def read_manifest(content):
    """Parse and validate the manifest string stored in a snapshot."""
    try:
        entries = json.loads(content)
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid Wikipedia manifest: {error}") from error
    if not isinstance(entries, list):
        raise ValueError("Invalid Wikipedia manifest: expected a list")
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"lang", "title", "pageid", "revid", "sha256"} \
                or not all(isinstance(entry[key], str) for key in ("lang", "title", "sha256")) \
                or not all(isinstance(entry[key], int) for key in ("pageid", "revid")):
            raise ValueError(f"Invalid Wikipedia manifest entry: {entry!r}")
    return entries


def load_manifest_records(cache, entries):
    """Load the cached records named by a manifest and check their checksums against it."""
    records = []
    for entry in entries:
        record = cache.load(entry["lang"], entry["pageid"], entry["revid"])
        if record.sha256 != entry["sha256"]:
            raise ValueError(f"Cached {entry['title']} (rev {entry['revid']}) differs from the snapshot")
        records.append(record)
    return records
