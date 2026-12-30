import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from uuid import UUID

from station_ingest.benchmark import shortlist
from station_ingest.matching import import_streams


CATALOGUE = "https://example.test/json/stations"


def station(number, name, *, votes=0, healthy=1, **metadata):
    return {"stationuuid": str(UUID(int=number)), "name": name, "votes": votes,
            "lastcheckok": healthy, "url": f"https://stream.example/{number}",
            "url_resolved": "", **metadata}


class StreamMatchingTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(closing(sqlite3.connect(":memory:")))
        self.db.executescript(Path("schema.sql").read_text(encoding="utf-8"))
        self.db.execute("""
            INSERT INTO programmes (programme_id, name, country_code, region, website_url)
            VALUES ('p', 'egoFM', 'DE', 'Munich', 'https://www.egofm.example/live')
        """)
        self.db.execute("INSERT INTO transmitter_sites VALUES ('s','Munich','Munich','DE',NULL,NULL,NULL)")
        self.db.execute("""
            INSERT INTO fm_transmissions (transmission_id, programme_id, site_id, frequency_hz, status)
            VALUES ('t','p','s', 104000000,'active')
        """)

    def match(self, stations, reviews=(), **programme):
        import_streams(self.db, {"p": {"name": "egoFM", "aliases": [], **programme}}, CATALOGUE, stations, reviews)
        return list(self.db.execute("SELECT radio_browser_uuid, status, rank FROM stream_matches ORDER BY rank"))

    def test_exact_programme_alternatives_rank_above_failed_stream_and_exclude_spin_offs(self):
        candidates = [
            station(1, "egoFM Jazz", votes=900),
            station(2, "egoFM Berlin", votes=800),
            station(3, "egoFM (128 kbps MP3)", votes=5),
            station(4, "egoFM | HQ AAC", votes=10),
            station(5, "egoFM", votes=999, healthy=0),
            station(6, "egoFM 93.4", votes=800),
        ]
        self.assertEqual(self.match(candidates), [
            (str(UUID(int=n)), "candidate", rank) for rank, n in enumerate((4, 3, 5), 1)
        ])

    def test_wrong_local_variant_yields_no_match_or_model_candidate(self):
        stations = [station(1, "egoFM Berlin"), station(2, "egoFM Jazz")]
        self.assertEqual(self.match(stations, name="egoFM Munich"), [])
        self.assertEqual(shortlist(["egoFM Munich"], {104000000}, stations, 8), [])

    def test_official_url_approves_but_homepage_only_does_not(self):
        stations = [station(1, "egoFM", homepage="https://egofm.example"),
                    station(2, "egoFM (HQ)")]
        official = {"url": stations[1]["url"], "source_url": "https://egofm.example/player"}
        rows = self.match(stations, official_stream=official)
        self.assertEqual([row[1:] for row in rows], [("approved", 1), ("candidate", 2)])

    def test_reviewed_uuid_requires_review_again_after_url_changed(self):
        current = station(2, "egoFM")
        review = {"programme_id": "p", "radio_browser_uuid": current["stationuuid"], "status": "approved",
                  "rank": "1", "stream_url": "https://stream.example/old", "reviewed_on": "2026-12-30",
                  "evidence_url": "https://egofm.example", "notes": "Reviewed"}
        official = {"url": current["url"], "source_url": "https://egofm.example/player"}
        self.assertEqual(self.match([current], [review], official_stream=official)[0][1], "candidate")
