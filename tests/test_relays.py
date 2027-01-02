import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from uuid import UUID
from unittest.mock import patch
from types import SimpleNamespace

from station_ingest.pipeline import fetch

from scripts.export_radio import read_rows
from station_ingest.countries import ras
from station_ingest.identifiers import country_for, derive_ecc
from station_ingest.relays import resolve_relays


def catalogue(cc, name, number):
    return {"url": "https://example.org/json/stations", "content": json.dumps([
        {"countrycode": cc, "stationuuid": str(UUID(int=number)), "name": name, "url": "https://example.org/live"}
    ])}


def table(name, rows):
    header = ["Label", "Short Label", "Subch.ID", "Serv.ID", "kbit/s", "Standard"]
    body = [header] + [[label, short, "1", sid, "96", "DAB+"] for label, short, sid in rows]
    return f"<h2>{name}</h2><table>" + "".join(
        "<tr>" + "".join(f"<td>{value}</td>" for value in row) + "</tr>" for row in body) + "</table>"


class RelayTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "db.sqlite"
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.executescript((Path(__file__).parents[1] / "schema.sql").read_text(encoding="utf-8"))
        self.db.execute("INSERT INTO transmitter_sites(site_id,name,country_code,latitude_deg) VALUES ('s','Mut','IT',46.7)")
        self.cats = {"AT": catalogue("AT", "ORF Radio Tirol", 1), "IT": catalogue("IT", "Radio Tirol", 2),
                     "GB": catalogue("GB", "BBC World Service", 3)}

    def fm(self, pid, name, pi, ecc=None, origin=None):
        self.db.execute("INSERT OR IGNORE INTO programmes(programme_id,name,country_code) VALUES (?,?,'IT')", (pid, name))
        self.db.execute("""INSERT INTO fm_transmissions
            (transmission_id,programme_id,site_id,frequency_hz,pi,ecc,ecc_origin,status)
            VALUES (?,?,'s',94500000,?,?,?,'active')""", (pid+str(pi), pid, pi, ecc, origin))

    def test_tirol_split_preserves_site_and_separates_catalogues(self):
        self.fm("t", "Radio Tirol", 0xAA0A, 224, "derived")
        self.fm("t", "Radio Tirol", 0x5146, 224, "derived")
        self.db.execute("INSERT INTO stream_matches(programme_id,radio_browser_uuid,status) VALUES ('t',?,'candidate')",
                        (str(UUID(int=2)),))
        resolve_relays(self.db, self.cats)
        self.db.commit()
        self.assertEqual(read_rows(self.path), [(224, 1, 0x5146, UUID(int=2).bytes), (224, 1, 0xAA0A, UUID(int=1).bytes)])
        self.assertEqual(self.db.execute("""SELECT p.country_code,s.country_code,s.latitude_deg FROM fm_transmissions
            JOIN programmes p USING(programme_id) JOIN transmitter_sites s USING(site_id) WHERE pi=0xAA0A""").fetchone(),
                         ("AT", "IT", 46.7))

    def test_bbc_requires_identity_and_respects_reported_ecc(self):
        self.fm("bbc", "BBC World Service", 0xC238)
        self.fm("other", "Other", 0xC238)
        self.fm("reported", "BBC World Service", 0xC238, 161, "reported")
        resolve_relays(self.db, self.cats)
        self.assertEqual(self.db.execute("SELECT programme_id,ecc,ecc_origin FROM fm_transmissions ORDER BY 1").fetchall(),
                         [("bbc", 225, "derived"), ("other", None, None), ("reported", 161, "reported")])
        self.assertEqual(self.db.execute("SELECT programme_id FROM stream_matches").fetchall(), [("bbc",)])
        self.assertEqual(country_for(0xC238, 161), "CA")
        self.assertEqual(country_for(0xC238, 225), "GB")
        self.assertIsNone(derive_ecc(0xC238, "IT"))

    def test_missing_foreign_catalogue_does_not_keep_local_match(self):
        self.fm("t", "RAS Ö2 Tirol", 0xAA0A, 224, "derived")
        self.db.execute("INSERT INTO stream_matches(programme_id,radio_browser_uuid,status) VALUES ('t',?,'candidate')",
                        (str(UUID(int=2)),))
        resolve_relays(self.db, {"IT": self.cats["IT"]})
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM stream_matches").fetchone(), (0,))

    def test_local_bbc_assignment_keeps_local_identifier(self):
        self.fm("bbc", "BBC World Service", 0x91BC, 0xE3, "derived")
        self.db.execute("UPDATE programmes SET country_code='LV'")
        self.db.execute("UPDATE transmitter_sites SET country_code='LV'")
        resolve_relays(self.db, self.cats)
        self.assertEqual(self.db.execute("""SELECT country_code,site_country_code,ecc,pi
            FROM fm_overview""").fetchone(), ("GB", "LV", 0xE3, 0x91BC))
        self.assertEqual(self.db.execute("SELECT radio_browser_uuid FROM stream_matches").fetchone(),
                         (str(UUID(int=3)),))

    def test_unrecognized_foreign_digit_and_conflicting_assignments(self):
        self.fm("unknown", "Unidentified", 0xA203, 224, "derived")
        self.fm("br", "BR24", 0xD312, 224, "derived")
        self.db.execute("UPDATE programmes SET country_code='DE' WHERE programme_id='br'")
        self.db.execute("INSERT INTO stream_matches(programme_id,radio_browser_uuid,status) VALUES ('br',?,'candidate')",
                        (str(UUID(int=2)),))
        resolve_relays(self.db, self.cats)
        self.db.commit()
        self.assertIsNone(self.db.execute("SELECT ecc FROM fm_transmissions WHERE programme_id='unknown'").fetchone()[0])
        self.assertEqual(read_rows(self.path), [])

    def test_ras_flags_and_short_labels(self):
        html = (table("RAS1-DAB", [("RAS BAYERN 3", "RAS BAY3", "D313")])
                + table("RAS2-DAB", [("RAS ORF R-Tirol", "RAS Tir", "AA0A")]*2)
                + table("DABMEDIA", [("Radio Tirol", "RTirol", "5F51"), ("SÜDTIROL1", "STIROL1", "5146"),
                                     ("Radio Edelweiss", "Edelweis", "9000"), ("Radio Gherdeina", "Gherdein", "5032"),
                                     ("Changed label", "New", "5400")]))
        source = {"url": ras.URL, "content": html, "retrieved_on": "2027-01-02"}
        importer = SimpleNamespace(country_code="IT", fetch_sources=lambda: {}, check_sources=lambda data: None)
        snapshot = self.path.with_suffix(".json")
        with patch("station_ingest.pipeline.download", return_value=source) as get, patch(
            "station_ingest.pipeline.fetch_catalogue", side_effect=lambda cc: (catalogue(cc, "Name", 1), 1)
        ):
            fetch(importer, snapshot)
            get.assert_called_once_with(ras.URL)
        saved = json.loads(snapshot.read_text(encoding="utf-8"))
        self.assertEqual(set(saved), {"radio_browser", "radio_browser_AT", "radio_browser_DE", "radio_browser_CH", "ras"})
        ras.populate(self.db, saved["ras"], self.cats)
        self.assertEqual(self.db.execute("""SELECT country_code,programme_country_code,short_label,ecc_origin
            FROM dab_overview WHERE sid=0xAA0A""").fetchone(), ("IT", "AT", "RAS Tir", "derived"))
        self.db.execute("""INSERT INTO stream_matches(programme_id,radio_browser_uuid,status)
            SELECT programme_id,?,'candidate' FROM dab_services WHERE ecc IS NULL""", (str(UUID(int=2)),))
        self.db.commit()
        self.assertEqual(read_rows(self.path), [(224, 2, 0xAA0A, UUID(int=1).bytes)])
        self.assertEqual(self.db.execute("SELECT count(*),count(ecc) FROM dab_services").fetchone(), (7, 2))
        self.assertEqual(self.db.execute("""SELECT source_value FROM record_sources
            WHERE field_name='short_label' AND record_id LIKE '%aa0a'""").fetchone(), ("RAS Tir",))
        with self.assertRaises(ValueError):
            ras.parse(html.replace("RAS Tir", "Other", 1))
