from contextlib import closing, redirect_stdout
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from station_ingest import pipeline
from station_ingest.snapshots import write_snapshot
from station_ingest.wikipedia.importer import DAB_CHANNELS, WikipediaImporter, combine_statuses, slug
from station_ingest.wikipedia.mediawiki import Cache, PageRecord, html_digest, manifest
from tests.test_wikipedia_mediawiki import FakeWiki


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/wikipedia"
SCHEMA = ROOT / "schema.sql"
UKW_HEADER = ["Frequenz (MHz)", "Programm", "RDS PS", "RDS PI", "Regionalisierung", "ERP (kW)", "Polarisation"]
BELGIUM = {
    "Sender Wavre", "Sender Raeren-Petergensfeld", "Sendeturm Bol d’Air", "Sender Egem", "Wasserturm Mechelen-Zuid",
    "Kehrwegstadion", "Sendeturm Sint-Pieters-Leeuw", "Botrange", "Sender Houdeng", "Sender Wolvertem", "Ostend Radio",
    "Sendeturm Namur-Profondeville",
}


def table(headers, rows):
    head = "".join(f"<th>{header}</th>" for header in headers)
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def ukw_page(*rows, sub="Analoger Hörfunk (UKW)"):
    return f"<h2>Frequenzen und Programme</h2><h3>{sub}</h3>" + table(
        UKW_HEADER, [list(row) + [""] * (len(UKW_HEADER) - len(row)) for row in rows])


def radio_snapshot(country):
    stations = [{"stationuuid": "00000000-0000-0000-0000-000000000001", "name": "Qmusic", "countrycode": country,
                 "url": "https://stream.example/qmusic", "url_resolved": ""},
                {"stationuuid": "00000000-0000-0000-0000-000000000002", "name": "Unrelated", "countrycode": country,
                 "url": "https://stream.example/other", "url_resolved": ""},
                {"stationuuid": "00000000-0000-0000-0000-000000000003", "name": "RTBF Musiq 3", "countrycode": country,
                 "url": "https://stream.example/musiq3", "url_resolved": ""}]
    if country == "SI":
        stations = [{"stationuuid": "00000000-0000-0000-0000-000000000001", "name": "Val 202", "countrycode": "SI",
                     "url": "https://stream.example/val202", "url_resolved": ""},
                    {"stationuuid": "00000000-0000-0000-0000-000000000002", "name": "Radio ARS", "countrycode": "SI",
                     "url": "https://stream.example/ars", "url_resolved": ""}]
    return {"url": "https://de1.api.radio-browser.info/json/stations", "retrieved_on": "2026-12-30",
            "content": json.dumps(stations)}


class Wiki:
    """An importer over a temporary cache holding synthetic or pinned article records."""

    def __init__(self, test, country="BE", records=()):
        self.test = test
        self.directory = Path(tempfile.mkdtemp())
        test.addCleanup(lambda: __import__("shutil").rmtree(self.directory, ignore_errors=True))
        self.cache = Cache(self.directory / "cache")
        self.records = []
        self.importer = WikipediaImporter(ROOT, country, cache_root=self.directory / "cache")
        self.importer.report_path = self.directory / "report.txt"
        for record in records:
            self.add_record(record)

    def add_record(self, record):
        self.cache.store(record)
        self.records.append(record)

    def add(self, title, html, pageid=None, qid=None, lat=None, lon=None, lang="de"):
        pageid = pageid or len(self.records) + 1
        self.add_record(PageRecord(lang, title, pageid, pageid * 10, None, lat, lon, qid, html, html_digest(html),
                                   "2026-12-30"))

    def snapshot(self):
        snapshot = {"wikipedia": {"url": self.importer.source_urls["wikipedia"], "retrieved_on": "2026-12-30",
                                  "content": json.dumps(manifest(self.records))}}
        if self.importer.uses_radio_browser:
            snapshot["radio_browser"] = radio_snapshot(self.importer.country_code)
        return snapshot

    def build(self):
        db = sqlite3.connect(":memory:")
        self.test.addCleanup(db.close)
        db.executescript(SCHEMA.read_text(encoding="utf-8"))
        snapshot = self.snapshot()
        self.importer.check_sources(snapshot)
        count = self.importer.populate(db, snapshot)
        return db, count


def pinned(titles):
    cache = Cache(FIXTURES)
    records = []
    for path in sorted((FIXTURES / "de").glob("*.json")):
        pageid, revid = map(int, path.stem.split("-"))
        record = cache.load("de", pageid, revid)
        if record.title in titles:
            records.append(record)
    return records


class HelperTests(unittest.TestCase):
    def test_slug_and_status_rules(self):
        self.assertEqual(slug("Radio Contact – Ostbelgien NOW"), "radio-contact-ostbelgien-now")
        self.assertEqual(len(slug("???")), 10)
        self.assertEqual(combine_statuses(["active", "unknown"]), "active")
        self.assertEqual(combine_statuses(["active", "former"]), "unknown")
        self.assertEqual(combine_statuses(["unknown"]), "unknown")

    def test_dab_channel_table(self):
        self.assertEqual(DAB_CHANNELS["5A"], 174_928_000)
        self.assertEqual(DAB_CHANNELS["11D"], 222_064_000)
        self.assertEqual(DAB_CHANNELS["12D"], 229_072_000)
        self.assertEqual(DAB_CHANNELS["13F"], 239_200_000)
        self.assertEqual(len(DAB_CHANNELS), 38)


class SyntheticTests(unittest.TestCase):
    def wiki(self, *pages, **kwargs):
        wiki = Wiki(self)
        for number, html in enumerate(pages, 1):
            wiki.add(f"Sender Test {number}", html, qid=f"Q{number}", lat=50.5, lon=6.25 + number, **kwargs)
        return wiki

    def rows(self, db, query="SELECT * FROM fm_transmissions ORDER BY frequency_hz, pi"):
        cursor = db.execute(query)
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row)) for row in cursor]

    def test_plain_row_with_pi_derives_ecc_and_stays_unverified(self):
        db, count = self.wiki(ukw_page(["100,5", "Radio Test", "TEST", "6369", "", "20", "V"])).build()
        self.assertEqual(count, 1)
        row = self.rows(db)[0]
        self.assertEqual((row["frequency_hz"], row["pi"], row["ecc"], row["ecc_origin"], row["pi_verification"],
                          row["pi_role"], row["rds_ps"], row["erp_w"], row["polarization"], row["status"]),
                         (100_500_000, 0x6369, 0xE0, "derived", "unverified", "unknown", "TEST", 20_000.0, "vertical",
                          "active"))
        sources = {(r[0], r[1]) for r in db.execute("SELECT record_type, field_name FROM record_sources")}
        self.assertTrue({("fm_transmission", "frequency_hz"), ("fm_transmission", "pi"), ("fm_transmission", "ecc"),
                         ("programme", "name"), ("transmitter_site", "name")} <= sources)
        types = set(db.execute("SELECT DISTINCT source_type, evidence_type FROM record_sources WHERE field_name <> 'ecc'"))
        self.assertEqual(types, {("wikipedia", "reported")})
        url = db.execute("SELECT DISTINCT source_url FROM record_sources WHERE field_name = 'pi'").fetchone()[0]
        self.assertEqual(url, "https://de.wikipedia.org/w/index.php?title=Sender_Test_1&oldid=10")

    def test_foreign_pi_nibble_gets_no_ecc_and_a_row_without_pi_is_still_imported(self):
        db, count = self.wiki(ukw_page(["98,5", "Radio A", "", "D311"], ["99,5", "Radio B"])).build()
        self.assertEqual(count, 2)
        a, b = self.rows(db)
        self.assertEqual((a["pi"], a["ecc"], a["ecc_origin"]), (0xD311, None, None))
        self.assertEqual((b["pi"], b["ecc"], b["pi_verification"], b["pi_role"]), (None, None, None, None))

    def test_regional_pi_variants_stay_separate_transmissions(self):
        db, count = self.wiki(ukw_page(["98,5", "Radio A", "", "6311 (regional), 6312"])).build()
        self.assertEqual(count, 2)
        by_pi = {row["pi"]: row for row in self.rows(db)}
        self.assertEqual((by_pi[0x6311]["pi_role"], by_pi[0x6312]["pi_role"]), ("switched", "main"))
        self.assertEqual(len({row["transmission_id"] for row in by_pi.values()}), 2)

    def test_pages_that_disagree_on_pi_give_a_conflict_and_no_pi(self):
        wiki = Wiki(self)
        wiki.add("Sender Test A", ukw_page(["98,5", "Radio A", "", "6311"]), qid="Q7", lat=50.5, lon=6.25)
        wiki.add("Sender Test B", ukw_page(["98,5", "Radio A", "", "6312"]), qid="Q7", lat=50.5, lon=6.25)
        db, count = wiki.build()
        self.assertEqual(count, 1)
        row = self.rows(db)[0]
        self.assertEqual((row["pi"], row["ecc"], row["pi_verification"]), (None, None, "conflicting"))
        values = {r[0] for r in db.execute("SELECT source_value FROM record_sources WHERE field_name = 'pi'")}
        self.assertEqual(values, {"6311", "6312"})
        self.assertEqual(len(wiki.importer.report.conflicts), 1)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM transmitter_sites").fetchone()[0], 1)

    def test_pages_that_agree_merge_into_one_transmission_with_both_sources(self):
        wiki = Wiki(self)
        wiki.add("Sender Test A", ukw_page(["98,5", "Radio A", "", "6311"]), qid="Q7", lat=50.5, lon=6.25)
        wiki.add("Sender Test B", ukw_page(["98,5", "Radio A", "", "6311"]), qid="Q7", lat=50.5, lon=6.25)
        db, count = wiki.build()
        self.assertEqual(count, 1)
        urls = {r[0] for r in db.execute("SELECT source_url FROM record_sources WHERE field_name = 'frequency_hz'")}
        self.assertEqual(len(urls), 2)

    def test_status_disagreement_is_unknown_and_agreement_is_kept(self):
        wiki = Wiki(self)
        wiki.add("Sender Test A", ukw_page(["98,5", "Radio A"]), qid="Q7", lat=50.5, lon=6.25)
        wiki.add("Sender Test B", ukw_page(["98,5", "Radio A (bis 2019)"]), qid="Q7", lat=50.5, lon=6.25)
        db, _ = wiki.build()
        self.assertEqual(self.rows(db)[0]["status"], "unknown")
        wiki = Wiki(self)
        wiki.add("Sender Test C", ukw_page(["98,5", "Radio A (bis 2019)"]), qid="Q8", lat=50.5, lon=6.25)
        db, _ = wiki.build()
        self.assertEqual(self.rows(db)[0]["status"], "former")

    def test_different_programme_names_with_the_same_pi_are_reported(self):
        wiki = self.wiki(ukw_page(["98,5", "Radio Eins", "", "6311"], ["98,5", "Radio 1", "", "6311"]))
        db, count = wiki.build()
        self.assertEqual(count, 2)
        self.assertEqual(len(wiki.importer.report.name_variants), 1)

    def test_ambiguous_row_is_quarantined_and_creates_no_transmission(self):
        wiki = self.wiki(ukw_page(["98,5<br>99,5", "Radio A", "", "6311<br>6312<br>6313"], ["100,5", "Radio B"]))
        db, count = wiki.build()
        self.assertEqual(count, 1)
        self.assertEqual(self.rows(db)[0]["frequency_hz"], 100_500_000)
        self.assertEqual(len(wiki.importer.report.quarantine), 1)
        self.assertIn("Quarantined rows", wiki.importer.report.render())
        self.assertEqual(db.execute("SELECT COUNT(*) FROM programmes").fetchone()[0], 1)

    def test_wildcard_pi_becomes_a_range_and_not_a_transmission_pi(self):
        db, count = self.wiki(ukw_page(["98,5", "Radio A", "", "D3xx"])).build()
        self.assertEqual(count, 1)
        row = self.rows(db)[0]
        self.assertEqual((row["pi"], row["pi_verification"]), (None, None))
        ranges = db.execute("SELECT country_code, network_name, pi_pattern FROM fm_pi_ranges").fetchall()
        self.assertEqual(ranges, [("BE", "Radio A", "D3xx")])

    def test_region_makes_a_separate_programme_and_aliases_collect_variants(self):
        db, _ = self.wiki(ukw_page(["98,5", "Radio A", "", "", "Nord"], ["99,5", "Radio A", "", "", "Süd"],
                                   ["100,5", "Radio-A", "", "", "Nord"])).build()
        programmes = db.execute("SELECT programme_id, region, aliases FROM programmes ORDER BY region").fetchall()
        self.assertEqual([p[1] for p in programmes], ["Nord", "Süd"])
        self.assertEqual(programmes[0][0], "be-programme-radio-a-nord")
        self.assertEqual(json.loads(programmes[0][2]), [])

    def test_two_programme_spellings_with_the_same_slug_get_different_ids(self):
        db, _ = self.wiki(ukw_page(["98,5", "Radio A", "", "", "Nord"], ["99,5", "Radio A (Nord)", "", "", ""])).build()
        ids = [row[0] for row in db.execute("SELECT programme_id FROM programmes ORDER BY programme_id")]
        self.assertEqual(ids, ["be-programme-radio-a-nord", "be-programme-radio-a-nord-2"])

    def test_dab_table_with_service_ids_is_imported(self):
        html = ("<h2>Frequenzen und Programme</h2><h3>Digitaler Hörfunk (DAB)</h3>" + table(
            ["Multiplex", "EId", "Block", "Programm", "SId", "Polarisation"],
            [["DAB+ Test", "1234", "11D", "Radio A", "6A01", "V"], ["DAB+ Test", "1234", "11D", "Radio B", "6A02", "V"],
             ["DAB+ Test", "1234", "11D", "Daten", "12345678", "V"], ["DAB+ Test", "1234", "11D", "Radio X", "D3F1", "V"]])
                + ukw_page(["98,5", "Radio A"]).split("</h3>", 1)[1])
        wiki = self.wiki(html)
        db, count = wiki.build()
        self.assertEqual(count, 1)
        self.assertEqual(db.execute("SELECT ensemble_id, eid, name FROM dab_ensembles").fetchall(),
                         [("be-dab-1234", 0x1234, "DAB+ Test")])
        self.assertEqual(db.execute("SELECT channel, frequency_hz, polarization FROM dab_transmitters").fetchall(),
                         [("11D", 222_064_000, "vertical")])
        services = db.execute("SELECT name, sid, ecc, service_type FROM dab_services ORDER BY sid").fetchall()
        self.assertEqual(services, [("Radio A", 0x6A01, 0xE0, "audio"), ("Radio B", 0x6A02, 0xE0, "audio"),
                                    ("Radio X", 0xD3F1, None, "audio")])
        self.assertEqual(wiki.importer.report.rows["skipped, dab_data_service"], 1)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM programmes WHERE name = 'Radio A'").fetchone()[0], 1)
        self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_only_the_primary_role_is_wired(self):
        wiki = self.wiki(ukw_page(["98,5", "Radio A"]))
        wiki.importer.country.role = "fill_rows"
        with self.assertRaises(ValueError):
            wiki.build()

    def test_a_snapshot_without_a_readable_fm_table_is_rejected(self):
        wiki = self.wiki("<h2>Geschichte</h2><p>Nichts.</p>")
        with self.assertRaises(ValueError):
            wiki.importer.check_sources(wiki.snapshot())

    def test_a_changed_cache_file_is_detected(self):
        wiki = self.wiki(ukw_page(["98,5", "Radio A"]))
        snapshot = wiki.snapshot()
        record = wiki.records[0]
        wiki.cache.store(PageRecord(**{**record.__dict__, "html": record.html + " ", "sha256": html_digest(record.html + " ")}))
        with self.assertRaises(ValueError):
            wiki.importer.check_sources(snapshot)

    def test_unknown_article_language_is_an_error(self):
        wiki = Wiki(self)
        wiki.add("Sender Test", ukw_page(["98,5", "Radio A"]), lang="nl")
        with self.assertRaises(ValueError):
            wiki.importer.check_sources(wiki.snapshot())


class FetchTests(unittest.TestCase):
    def test_fetch_sources_builds_a_manifest_snapshot_and_nothing_else_is_needed(self):
        wiki = FakeWiki()
        wiki.category("Kategorie:Sendeanlage in Belgien", ("page", "Sender Test"))
        wiki.page("Sender Test", 5, revid=50, html=ukw_page(["98,5", "Radio A", "", "6311"]), lat=50.5, lon=6.25, qid="Q5")
        holder = Wiki(self)
        importer = WikipediaImporter(ROOT, "BE", transport=wiki, cache_root=holder.directory / "cache")
        importer.report_path = holder.directory / "report.txt"
        with redirect_stdout(io.StringIO()):
            snapshot = importer.fetch_sources()
        self.assertEqual(set(snapshot), {"wikipedia"})
        self.assertEqual(json.loads(snapshot["wikipedia"]["content"])[0]["revid"], 50)
        self.assertTrue(importer.uses_radio_browser)
        importer.check_sources(snapshot)
        snapshot["radio_browser"] = radio_snapshot("BE")
        # The snapshot works through the unchanged pipeline.
        snapshot_path, output = holder.directory / "be.json", holder.directory / "be.sqlite"
        write_snapshot(snapshot_path, snapshot)
        with redirect_stdout(io.StringIO()):
            pipeline.build([(importer, snapshot_path)], output, SCHEMA)
        with closing(sqlite3.connect(output)) as db:
            self.assertEqual(db.execute("SELECT pi, ecc FROM fm_transmissions").fetchall(), [(0x6311, 0xE0)])

    def test_nothing_found_is_an_error(self):
        wiki = FakeWiki()
        wiki.category("Kategorie:Sendeanlage in Belgien")
        holder = Wiki(self)
        importer = WikipediaImporter(ROOT, "BE", transport=wiki, cache_root=holder.directory / "cache")
        with redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
            importer.fetch_sources()


class PinnedCorpusTests(unittest.TestCase):
    def test_belgian_articles_build_through_the_pipeline(self):
        wiki = Wiki(self, "BE", pinned(BELGIUM))
        self.assertEqual(len(wiki.records), 12)
        db, count = wiki.build()
        self.assertEqual(count, 28)
        row = db.execute("""
            SELECT pi, ecc, pi_verification, programme_name, site_name, erp_w FROM fm_overview
            WHERE frequency_hz = 105900000 AND site_name = 'Raeren-Petergensfeld'
        """).fetchone()
        self.assertEqual(row, (0x6367, 0xE0, "unverified", "BRF2", "Raeren-Petergensfeld", 100.0))
        self.assertEqual(wiki.importer.report.imported["FM transmissions"], 28)
        self.assertIn("skipped without a number in the FM band", wiki.importer.report.render())
        directory = wiki.directory
        snapshot_path, output = directory / "be.json", directory / "be.sqlite"
        write_snapshot(snapshot_path, wiki.snapshot())
        with redirect_stdout(io.StringIO()):
            pipeline.build([(wiki.importer, snapshot_path)], output, SCHEMA)
        with closing(sqlite3.connect(output)) as built:
            self.assertEqual(built.execute("SELECT COUNT(*) FROM fm_overview").fetchone()[0], 28)

    def test_belgian_programmes_get_stream_candidates_from_the_catalogue(self):
        wiki = Wiki(self, "BE", pinned(BELGIUM))
        db, _ = wiki.build()
        matches = db.execute("""
            SELECT programme.name, match.radio_browser_uuid, match.notes FROM stream_matches match
            JOIN programmes programme USING (programme_id) ORDER BY programme.name
        """).fetchall()
        self.assertEqual([(name, uuid) for name, uuid, _ in matches],
                         [("Musiq'3", "00000000-0000-0000-0000-000000000003"),
                          ("Qmusic", "00000000-0000-0000-0000-000000000001")])
        self.assertTrue(matches[0][2].startswith("relaxed name match"))
        self.assertFalse(matches[1][2].startswith("relaxed name match"))

    def test_slovenian_articles_build_with_their_own_ecc_prefix(self):
        wiki = Wiki(self, "SI", pinned(SLOVENIA))
        self.assertEqual(len(wiki.records), 14)
        db, count = wiki.build()
        self.assertGreater(count, 40)
        pis = [(pi, ecc) for pi, ecc in db.execute("SELECT pi, ecc FROM fm_transmissions WHERE pi IS NOT NULL")]
        self.assertTrue(any(pi >> 12 == 9 for pi, _ in pis))
        for pi, ecc in pis:
            self.assertEqual(ecc, 0xE4 if pi >> 12 == 9 else None)
        self.assertIn((0x9202, 0xE4), pis)
        self.assertEqual(set(db.execute("""
            SELECT pi, match.status FROM stream_matches AS match
            JOIN fm_transmissions USING (programme_id) WHERE pi IN (0x9202, 0x9203)
        """)), {(0x9202, "candidate"), (0x9203, "candidate")})


SLOVENIA = {"Sender Krvavec", "Sender Pohorje", "Sender Kum", "Sender Trdinov Vrh", "Sender Brvogi", "Sender Cerovec",
            "Sender Goli Vrh", "Sender Golovec", "Sender Jelovice", "Sender Nanos", "Sender Peč", "Sender Svetina",
            "Sender Trebni Vrh", "Sender Trstelj"}


if __name__ == "__main__":
    unittest.main()
