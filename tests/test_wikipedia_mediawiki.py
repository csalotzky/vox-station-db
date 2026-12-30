from email.message import Message
import json
from pathlib import Path
import tempfile
import unittest
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

from station_ingest.wikipedia.config import Category, Settings, parse_settings
from station_ingest.wikipedia.mediawiki import (
    Cache, HttpTransport, MediaWikiError, MissingPage, category_pages, collect, has_fm_numbers, load_manifest_records,
    manifest, page_meta, read_manifest,
)


ROOT = Path(__file__).resolve().parents[1]
SETTINGS = Settings(min_interval_seconds=2.0, maxlag=5, user_agent="test-agent (example.test)", batch_size=2,
                    max_retries=3, timeout_seconds=5.0, cache_dir=".cache/wikipedia", default_depth=1)
TABLE = "<h2>Frequenzen und Programme</h2><table><tr><th>Frequenz</th><th>Programm</th></tr><tr><td>98,5</td><td>A</td></tr></table>"


class FakeWiki:
    """A tiny MediaWiki: category tree, pages with revisions, redirects, and call logging."""

    def __init__(self, page_size=2):
        self.categories, self.pages, self.page_size, self.calls = {}, {}, page_size, []

    def category(self, title, *members):
        self.categories[title] = list(members)

    def page(self, title, pageid, revid=1, html=TABLE, lat=None, lon=None, qid=None, redirect_to=None, missing=False):
        self.pages[title] = dict(pageid=pageid, revid=revid, html=html, lat=lat, lon=lon, qid=qid,
                                 redirect_to=redirect_to, missing=missing)

    def get(self, lang, params):
        self.calls.append(dict(params, lang=lang))
        if params["action"] == "parse":
            return self.parse(params)
        if params.get("list") == "categorymembers":
            return self.members(params)
        return self.meta(params)

    def members(self, params):
        members = self.categories[params["cmtitle"]]
        start = int(params.get("cmcontinue", 0))
        chunk = members[start:start + self.page_size]
        result = {"query": {"categorymembers": [
            {"pageid": self.pages[name]["pageid"] if kind == "page" else 0, "ns": 0 if kind == "page" else 14, "title": name}
            for kind, name in chunk]}}
        if start + self.page_size < len(members):
            result["continue"] = {"cmcontinue": str(start + self.page_size), "continue": "-||"}
        return result

    def meta(self, params):
        pages, redirects = [], []
        for title in params["titles"].split("|"):
            page = self.pages.get(title)
            if page is None or page["missing"]:
                pages.append({"title": title, "missing": True})
                continue
            if page["redirect_to"]:
                redirects.append({"from": title, "to": page["redirect_to"]})
                title, page = page["redirect_to"], self.pages[page["redirect_to"]]
            entry = {"pageid": page["pageid"], "ns": 0, "title": title,
                     "revisions": [{"revid": page["revid"], "parentid": 0, "timestamp": "2026-12-01T00:00:00Z"}]}
            if page["lat"] is not None:
                entry["coordinates"] = [{"lat": page["lat"], "lon": page["lon"], "primary": True}]
            if page["qid"]:
                entry["pageprops"] = {"wikibase_item": page["qid"]}
            pages.append(entry)
        query = {"pages": pages}
        if redirects:
            query["redirects"] = redirects
        return {"query": query}

    def parse(self, params):
        page = self.pages.get(params["page"])
        if page is None or page["missing"]:
            raise MissingPage("missingtitle")
        title = params["page"]
        if page["redirect_to"]:
            title, page = page["redirect_to"], self.pages[page["redirect_to"]]
        return {"parse": {"title": title, "pageid": page["pageid"], "revid": page["revid"], "text": page["html"]}}

    def actions(self):
        return [call.get("list") or call["action"] for call in self.calls]


class CategoryTests(unittest.TestCase):
    def wiki(self):
        wiki = FakeWiki(page_size=2)
        for number in range(1, 8):
            wiki.page(f"P{number}", number)
        return wiki

    def titles(self, wiki, **kwargs):
        return [member.title for member in category_pages(wiki, Category("de", "Root", **kwargs))]

    def test_continue_tokens_are_followed(self):
        wiki = self.wiki()
        wiki.category("Root", *[("page", f"P{number}") for number in range(1, 6)])
        self.assertEqual(self.titles(wiki), ["P1", "P2", "P3", "P4", "P5"])
        self.assertEqual(len(wiki.calls), 3)
        self.assertEqual(wiki.calls[1]["cmcontinue"], "2")
        self.assertEqual(wiki.calls[0]["cmtype"], "page|subcat")
        self.assertEqual(wiki.calls[0]["cmlimit"], "500")

    def test_category_cycle_is_visited_once(self):
        wiki = self.wiki()
        wiki.category("Root", ("page", "P1"), ("subcat", "A"))
        wiki.category("A", ("page", "P2"), ("subcat", "B"), ("subcat", "Root"))
        wiki.category("B", ("page", "P3"), ("subcat", "A"))
        self.assertEqual(sorted(self.titles(wiki, depth=5)), ["P1", "P2", "P3"])
        # "A" has three members, so it takes two requests with a page size of two; no category is walked twice.
        self.assertEqual(sorted(call["cmtitle"] for call in wiki.calls), ["A", "A", "B", "Root"])

    def test_depth_limit(self):
        wiki = self.wiki()
        wiki.category("Root", ("page", "P1"), ("subcat", "A"))
        wiki.category("A", ("page", "P2"), ("subcat", "B"))
        wiki.category("B", ("page", "P3"))
        self.assertEqual(self.titles(wiki, depth=0), ["P1"])
        self.assertEqual(self.titles(wiki, depth=1), ["P1", "P2"])
        self.assertEqual(self.titles(wiki, depth=2), ["P1", "P2", "P3"])

    def test_exclude_patterns_drop_pages_and_subcategories(self):
        wiki = self.wiki()
        wiki.page("Liste der Sender", 8)
        wiki.category("Root", ("page", "P1"), ("page", "Liste der Sender"), ("subcat", "Kategorie:Ruinen"), ("subcat", "A"))
        wiki.category("A", ("page", "P2"))
        wiki.category("Kategorie:Ruinen", ("page", "P3"))
        self.assertEqual(self.titles(wiki, depth=2, exclude_title_patterns=("^Liste ", "Ruinen")), ["P1", "P2"])

    def test_page_in_two_categories_is_listed_once(self):
        wiki = self.wiki()
        wiki.category("Root", ("page", "P1"), ("subcat", "A"))
        wiki.category("A", ("page", "P1"), ("page", "P2"))
        self.assertEqual(self.titles(wiki, depth=1), ["P1", "P2"])


class MetaTests(unittest.TestCase):
    def test_batches_missing_pages_redirects_coordinates_and_wikidata(self):
        wiki = FakeWiki()
        wiki.page("A", 1, revid=11, lat=50.5, lon=6.25, qid="Q1")
        wiki.page("B", 2, revid=12)
        wiki.page("Old name", 3, redirect_to="A")
        wiki.page("Gone", 4, missing=True)
        result = page_meta(wiki, "de", ["A", "B", "Old name", "Gone", "Never existed"], batch_size=2)
        self.assertEqual(wiki.actions(), ["query"] * 3)
        self.assertEqual(wiki.calls[0]["titles"], "A|B")
        self.assertEqual((result["A"].revid, result["A"].lat, result["A"].lon, result["A"].wikidata_qid),
                         (11, 50.5, 6.25, "Q1"))
        self.assertEqual((result["B"].lat, result["B"].wikidata_qid, result["B"].missing), (None, None, False))
        self.assertEqual((result["Old name"].title, result["Old name"].pageid), ("A", 1))
        self.assertTrue(result["Gone"].missing)
        self.assertTrue(result["Never existed"].missing)
        self.assertEqual(wiki.calls[0]["rvprop"], "ids|timestamp")
        self.assertEqual(wiki.calls[0]["coprimary"], "primary")


class CollectTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.cache = Cache(Path(self.directory.name) / "wikipedia")
        self.wiki = FakeWiki(page_size=10)
        self.wiki.page("A", 1, revid=11, lat=50.5, lon=6.25, qid="Q1")
        self.wiki.page("B", 2, revid=12)
        self.wiki.category("Root", ("page", "A"), ("page", "B"))
        self.categories = [Category("de", "Root")]

    def collect(self):
        return collect(self.wiki, self.cache, SETTINGS, self.categories, today="2026-12-30")

    def parse_calls(self):
        return [call["page"] for call in self.wiki.calls if call["action"] == "parse"]

    def test_first_run_downloads_and_stores_everything(self):
        result = self.collect()
        self.assertEqual((result.listed, result.downloaded, result.from_cache), (2, 2, 0))
        record = result.records[0]
        self.assertEqual((record.lang, record.title, record.pageid, record.revid, record.wikidata_qid, record.lat, record.lon),
                         ("de", "A", 1, 11, "Q1", 50.5, 6.25))
        self.assertEqual(record.retrieved_on, "2026-12-30")
        self.assertEqual(record.permalink, "https://de.wikipedia.org/w/index.php?title=A&oldid=11")
        self.assertTrue(self.cache.has("de", 1, 11))
        self.assertEqual(self.parse_calls(), ["A", "B"])
        self.assertEqual(self.wiki.calls[2]["prop"], "text|revid|displaytitle")
        self.assertEqual(self.wiki.calls[2]["redirects"], "1")

    def test_unchanged_revisions_are_not_downloaded_again(self):
        self.collect()
        self.wiki.calls.clear()
        result = self.collect()
        self.assertEqual((result.downloaded, result.from_cache), (0, 2))
        self.assertEqual(self.parse_calls(), [])
        self.assertEqual([record.title for record in result.records], ["A", "B"])

    def test_only_the_changed_revision_is_downloaded(self):
        self.collect()
        self.wiki.calls.clear()
        self.wiki.page("B", 2, revid=13, html=TABLE.replace("98,5", "99,5"))
        result = self.collect()
        self.assertEqual((result.downloaded, result.from_cache), (1, 1))
        self.assertEqual(self.parse_calls(), ["B"])
        self.assertIn("99,5", result.records[1].html)
        self.assertTrue(self.cache.has("de", 2, 12), "the older revision stays in the cache")

    def test_redirect_and_missing_pages(self):
        self.wiki.page("Old name", 3, redirect_to="A")
        self.wiki.page("Vanished", 4, revid=1)
        self.wiki.category("Root", ("page", "B"), ("page", "Old name"), ("page", "Vanished"))
        self.wiki.pages["Vanished"]["missing"] = True
        result = self.collect()
        self.assertEqual([record.title for record in result.records], ["B", "A"])
        self.assertEqual(result.redirected, [("Old name", "A")])
        self.assertEqual(result.missing, [("de", "Vanished")])

    def test_parse_of_a_vanished_page_is_a_missing_page_not_a_crash(self):
        original = self.wiki.parse

        def parse(params):
            if params["page"] == "B":
                raise MissingPage("missingtitle")
            return original(params)

        self.wiki.parse = parse
        result = self.collect()
        self.assertEqual(result.missing, [("de", "B")])
        self.assertEqual([record.title for record in result.records], ["A"])

    def test_pages_found_by_two_categories_are_downloaded_once(self):
        self.wiki.category("Other", ("page", "B"))
        self.categories.append(Category("de", "Other"))
        result = self.collect()
        self.assertEqual((result.listed, result.downloaded), (2, 2))

    def test_damaged_cache_file_is_an_error(self):
        self.collect()
        path = self.cache.path("de", 1, 11)
        value = json.loads(path.read_text(encoding="utf-8"))
        value["html"] = value["html"].replace("98,5", "98,6")
        path.write_text(json.dumps(value), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.cache.load("de", 1, 11)
        path.write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Unreadable"):
            self.cache.load("de", 1, 11)

    def test_manifest_round_trip_and_checksum_binding(self):
        records = self.collect().records
        entries = read_manifest(json.dumps(manifest(records)))
        self.assertEqual(entries[0], {"lang": "de", "title": "A", "pageid": 1, "revid": 11, "sha256": records[0].sha256})
        self.assertEqual([record.title for record in load_manifest_records(self.cache, entries)], ["A", "B"])
        entries[0]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "differs from the snapshot"):
            load_manifest_records(self.cache, entries)
        for bad in ["{", "{}", json.dumps([{"lang": "de"}]), json.dumps([{"lang": "de", "title": "A", "pageid": "1",
                                                                          "revid": 1, "sha256": "x"}])]:
            with self.assertRaises(ValueError):
                read_manifest(bad)

    def test_prefilter_needs_a_number_in_the_fm_band_in_a_table(self):
        records = self.collect().records
        self.assertTrue(has_fm_numbers(records[0]))
        self.wiki.page("C", 3, html="<p>98,5 MHz in prose</p><table><tr><th>Kanal</th></tr><tr><td>482,000</td></tr></table>")
        self.wiki.category("Root", ("page", "C"))
        self.assertFalse(has_fm_numbers(self.collect().records[0]))


class FakeResponse:
    def __init__(self, body, headers=None):
        self.body, self.headers = json.dumps(body).encode("utf-8"), headers or {}

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def http_error(code, retry_after=None):
    headers = Message()
    if retry_after is not None:
        headers["Retry-After"] = str(retry_after)
    return HTTPError("https://example.test", code, "error", headers, None)


class HttpTransportTests(unittest.TestCase):
    def transport(self, *answers):
        self.requests, self.sleeps, self.now = [], [], [0.0]
        queue = list(answers)

        def opener(request, timeout):
            self.requests.append((request, timeout))
            answer = queue.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        def sleep(seconds):
            self.sleeps.append(seconds)
            self.now[0] += seconds

        return HttpTransport(SETTINGS, opener, sleep, lambda: self.now[0])

    def test_request_carries_user_agent_maxlag_and_format(self):
        transport = self.transport(FakeResponse({"query": {}}))
        transport.get("de", {"action": "query", "titles": "A|B"})
        request, timeout = self.requests[0]
        query = parse_qs(urlparse(request.full_url).query)
        self.assertEqual(urlparse(request.full_url).netloc, "de.wikipedia.org")
        self.assertEqual((query["maxlag"], query["format"], query["formatversion"], query["titles"]),
                         (["5"], ["json"], ["2"], ["A|B"]))
        self.assertEqual(request.get_header("User-agent"), "test-agent (example.test)")
        self.assertEqual(timeout, 5.0)

    def test_requests_are_spaced(self):
        transport = self.transport(FakeResponse({}), FakeResponse({}), FakeResponse({}))
        for _ in range(3):
            transport.get("de", {"action": "query"})
        self.assertEqual(self.sleeps, [2.0, 2.0])

    def test_maxlag_answer_is_retried_after_retry_after(self):
        transport = self.transport(FakeResponse({"error": {"code": "maxlag", "info": "lagged"}}, {"Retry-After": "7"}),
                                   FakeResponse({"query": {"ok": 1}}))
        self.assertEqual(transport.get("de", {"action": "query"}), {"query": {"ok": 1}})
        self.assertIn(7.0, self.sleeps)
        self.assertEqual(len(self.requests), 2)

    def test_throttling_and_server_errors_are_retried_then_given_up(self):
        transport = self.transport(http_error(429, 10), http_error(503), FakeResponse({"ok": 1}))
        self.assertEqual(transport.get("de", {"action": "query"}), {"ok": 1})
        self.assertEqual(self.sleeps[0], 10.0)
        transport = self.transport(http_error(429), http_error(429), http_error(429))
        with self.assertRaisesRegex(MediaWikiError, "HTTP 429"):
            transport.get("de", {"action": "query"})
        self.assertEqual(len(self.requests), 3)

    def test_network_errors_are_retried(self):
        transport = self.transport(URLError("down"), FakeResponse({"ok": 1}))
        self.assertEqual(transport.get("de", {"action": "query"}), {"ok": 1})

    def test_other_http_errors_and_api_errors_are_not_retried(self):
        transport = self.transport(http_error(404))
        with self.assertRaisesRegex(MediaWikiError, "HTTP 404"):
            transport.get("de", {"action": "query"})
        self.assertEqual(len(self.requests), 1)
        transport = self.transport(FakeResponse({"error": {"code": "missingtitle", "info": "x"}}))
        with self.assertRaises(MissingPage):
            transport.get("de", {"action": "parse"})
        transport = self.transport(FakeResponse({"error": {"code": "badvalue", "info": "x"}}))
        with self.assertRaisesRegex(MediaWikiError, "badvalue"):
            transport.get("de", {"action": "query"})

    def test_permanent_maxlag_gives_up(self):
        lagged = {"error": {"code": "maxlag", "info": "lagged"}}
        transport = self.transport(*[FakeResponse(lagged)] * 3)
        with self.assertRaisesRegex(MediaWikiError, "maxlag"):
            transport.get("de", {"action": "query"})


class SettingsTests(unittest.TestCase):
    def test_shipped_settings_load_and_follow_the_etiquette(self):
        from station_ingest.wikipedia.config import load_settings
        settings = load_settings(ROOT / "sources/wikipedia/wikipedia.json")
        self.assertEqual(settings.user_agent, "vox-station-db (github.com/csalotzky/vox-station-db)")
        self.assertEqual((settings.maxlag, settings.batch_size), (5, 50))
        self.assertGreaterEqual(settings.min_interval_seconds, 2.0)

    def test_invalid_settings_fail(self):
        good = json.loads((ROOT / "sources/wikipedia/wikipedia.json").read_text(encoding="utf-8"))
        for change, message in [({"cache": 1}, "unknown keys"), ({"default_depth": -1}, "default_depth")]:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                parse_settings({**good, **change})
        for api_change, message in [({"batch_size": 51}, "at most 50"), ({"maxlag": 0}, "positive integers"),
                                    ({"min_interval_seconds": 0}, "positive"), ({"user_agent": ""}, "user_agent"),
                                    ({"extra": 1}, "unknown keys")]:
            with self.subTest(api_change=api_change), self.assertRaisesRegex(ValueError, message):
                parse_settings({**good, "api": {**good["api"], **api_change}})


if __name__ == "__main__":
    unittest.main()
