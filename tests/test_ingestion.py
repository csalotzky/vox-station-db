from contextlib import closing
from base64 import b64encode
from io import BytesIO
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from station_ingest.countries.at import coordinate, register_rows
from station_ingest.benchmark import choose
from station_ingest.countries.cz import pi_codes
from station_ingest.countries.fi import HEADER, register_rows as finland_rows
from station_ingest.countries.fr import ARCOM_DETAIL, ARCOM_HEADER, programme_transmitters
from station_ingest.countries.lt import erp_watts
from station_ingest.matching import radio_label
from station_ingest.pipeline import build


ROOT = Path(__file__).resolve().parents[1]


class FixtureImporter:
    source_urls = {"register": "https://example.test/register"}

    def populate(self, db, snapshot):
        if snapshot["register"]["content"] == "broken":
            db.execute("INSERT INTO programmes VALUES ('fixture', 'Fixture', 'AT', NULL, '[]', NULL)")
            raise ValueError("Invalid fixture")
        return 0


class IngestionTests(unittest.TestCase):
    def test_build_reuses_saved_responses_and_preserves_output_on_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = {"url": "https://example.test/source", "retrieved_on": "2026-01-01", "content": "valid"}
            snapshot = root / "snapshot.json"
            snapshot.write_text(json.dumps({"register": source, "radio_browser": source}), encoding="utf-8")
            output = root / "stations.sqlite"
            inputs = [(FixtureImporter(), snapshot)]
            with patch("station_ingest.pipeline.download", side_effect=AssertionError("network used")):
                build(inputs, output, ROOT / "schema.sql")
                original = output.read_bytes()
                with closing(sqlite3.connect(output)) as db:
                    self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
                snapshot.write_text(json.dumps({
                    "register": {**source, "content": "broken"}, "radio_browser": source,
                }), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Invalid fixture"):
                    build(inputs, output, ROOT / "schema.sql")
                self.assertEqual(output.read_bytes(), original)
                self.assertEqual(sorted(path.name for path in root.iterdir()), ["snapshot.json", "stations.sqlite"])

    def test_rtr_filters_analogue_radio_to_the_fm_band(self):
        rows = [
            {"programm_typ": "Analoger Hörfunk", "funkst_frequenz": 1.476},
            {"programm_typ": "Analoger Hörfunk", "funkst_frequenz": 98.6},
            {"programm_typ": "Digitaler Hörfunk", "funkst_frequenz": 225.648},
        ]
        source = {
            "url": "https://example.test/rtr",
            "content": json.dumps({"status": 200, "data": rows, "version": {"total_rows": 3}}),
        }
        selected = register_rows(source)
        self.assertEqual([index for index, _ in selected], [1])
        self.assertAlmostEqual(coordinate("012E50 25", "EW", 180), 12.8402777778)
        with self.assertRaisesRegex(ValueError, "Invalid RTR coordinate"):
            coordinate("012E60 25", "EW", 180)

    def test_stream_labels_preserve_programme_qualifiers(self):
        self.assertEqual(radio_label("ORF Hitradio Ö3 (128k HLS)"), "orf hitradio o3")
        self.assertEqual(radio_label("ORF Ö1 Campus | HQ"), "orf o1 campus")
        self.assertEqual(radio_label("radio 88.6"), "radio 88 6")
        self.assertEqual(radio_label("Chérie FM HD"), "cherie fm")
        self.assertEqual(radio_label("Chérie FM HD2"), "cherie fm hd2")

    def test_benchmark_checks_returned_uuid_against_the_shortlist(self):
        uuid = "00000000-0000-4000-8000-000000000001"
        candidates = [{"uuid": uuid}]
        for answer, expected in ((uuid, ("candidate", uuid)), (None, ("abstained", None)),
                                 ("other", ("invalid", None))):
            payload = {"choices": [{"message": {"content": json.dumps({"uuid": answer})}}]}
            with patch("station_ingest.benchmark.build_opener") as opener:
                opener.return_value.open.return_value = BytesIO(json.dumps(payload).encode())
                actual = choose("http://example.test/v1/chat/completions", "model", "test-key", {}, candidates, 5)
                self.assertEqual(actual, expected)
                request = opener.return_value.open.call_args.args[0]
                self.assertEqual(json.loads(request.data)["reasoning_effort"], "off")

    def test_ctu_keeps_exact_pi_alternatives_and_missing_codes(self):
        self.assertEqual(pi_codes("2A3C/ 233C"), ("2A3C", "233C"))
        self.assertEqual(pi_codes("2431/2431"), ("2431",))
        self.assertEqual(pi_codes(""), (None,))
        self.assertEqual(pi_codes("2Av33C"), (None,))

    def test_rrt_converts_scalar_dbw_values(self):
        self.assertEqual(erp_watts("30,0"), 1000)
        self.assertAlmostEqual(erp_watts("21,7"), 147.9108388)
        self.assertIsNone(erp_watts("10–14,0"))

    def test_arcom_matches_the_programme_and_scope_on_fm_only(self):
        detail = ARCOM_DETAIL + "fixture"
        link = b64encode(detail.encode()).decode()
        header = "".join(f"<th>{label}</th>" for label in ARCOM_HEADER[:-1])
        rows = [
            ("FM", "88.0MHz", "Fixture (nationale)"),
            ("FM", "88.1MHz", "Fixture (locale)"),
            ("FM", "88.2MHz", "Fixture Nord (nationale)"),
            ("DAB+", "190.640MHz (7B)", "Fixture (nationale)"),
        ]
        body = "".join(
            f'<tr><td>{mode}</td><td>{frequency}</td><td>{label}</td>'
            f'<td><a data-action-url="{link}" href="#">Fixture site</a></td></tr>'
            for mode, frequency, label in rows
        )
        source = {"url": "https://example.test/fixture", "content": f"<table><tr>{header}</tr>{body}</table>"}
        self.assertEqual(programme_transmitters(source, "Fixture", "nationale"),
                         [(88_000_000, "88.0MHz", "Fixture", "Fixture site", detail)])

    def test_digita_uses_the_regional_pi_for_its_frequency(self):
        labels = ["OHJELMAVERKKO", "I Yle Radio 1"] + [""] * 12
        ps = ["RDS-tunnus PS", "YLE YKSI", "", "YLESUOMI"] + [""] * 10
        pi = ["RDS PI koodi", "6201", "", "6203"] + [""] * 10
        station = ["Fixture", "87,9", "", "94,7", "Yle Radio Suomi Kemi", "YLESUOMI", "6C03"] + [""] * 7
        with patch("station_ingest.countries.fi.read_grid",
                   return_value=([labels, ps, pi, HEADER, station], "Tilanne 7.1.2025")):
            edition, rows = finland_rows({})
        self.assertEqual(edition, "2025-01-07")
        self.assertEqual([(row["hz"], row["pi"], row["network_pi"]) for row in rows],
                         [(87_900_000, "6201", "6201"), (94_700_000, "6C03", "6203")])
