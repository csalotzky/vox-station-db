"""Regression golden over the pinned real articles in tests/fixtures/wikipedia.

The golden file is generated from the parser itself and was reviewed by hand against the article
tables (see the README next to the fixtures). A changed number is a behaviour change to look at,
not automatically a bug: regenerate with ``python -m tests.test_wikipedia_corpus --update`` and
review the difference.
"""

from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

from station_ingest.wikipedia.config import load_language
from station_ingest.wikipedia.mediawiki import Cache
from station_ingest.wikipedia.rows import extract_page


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/wikipedia"
GOLDEN = FIXTURES / "golden.json"
AS_OF = date(2026, 12, 30)
ROW_FIELDS = ("frequency_hz", "programme_name", "region", "pi", "pi_pattern", "pi_role", "rds_ps", "erp_w", "erp_max_w",
              "polarization", "antenna_height_agl_m", "status", "pairing", "locator")


def records():
    cache = Cache(FIXTURES)
    return [cache.load(path.parent.name, *map(int, path.stem.split("-")))
            for path in sorted(FIXTURES.glob("*/*.json"))]


def summary(record, language):
    result = extract_page(record.info, record.html, language, None, AS_OF)
    rows = [[getattr(candidate, field) for field in ROW_FIELDS] for candidate in result.candidates + result.quarantine]
    return {
        "tables": [[table.kind, table.accepted, table.reason] for table in result.tables],
        "candidates": len(result.candidates), "quarantined": len(result.quarantine),
        "rows_sha256": sha256(json.dumps(rows, ensure_ascii=False).encode("utf-8")).hexdigest(),
    }


def current():
    languages = {}
    return {f"{record.lang}:{record.title}:{record.revid}":
            summary(record, languages.setdefault(record.lang, load_language(ROOT / f"sources/wikipedia/languages/{record.lang}.json")))
            for record in records()}


class CorpusTests(unittest.TestCase):
    def test_every_pinned_article_parses_as_recorded(self):
        golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
        found = current()
        self.assertEqual(sorted(found), sorted(golden))
        for key in golden:
            with self.subTest(article=key):
                self.assertEqual(found[key], golden[key])

    def test_the_corpus_has_the_shapes_it_is_meant_to_pin(self):
        found = current()
        accepted = sum(table[1] for summary_ in found.values() for table in summary_["tables"] if table[0] == "fm")
        reasons = {table[2] for summary_ in found.values() for table in summary_["tables"] if not table[1]}
        self.assertGreaterEqual(accepted, 20)
        self.assertTrue({"dab_no_sid", "tv", "am", "other_site"} <= reasons)
        self.assertEqual(sum(summary_["quarantined"] for summary_ in found.values()), 0)


if __name__ == "__main__":
    if sys.argv[1:] == ["--update"]:
        GOLDEN.write_text(json.dumps(current(), ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Wrote {GOLDEN}")
    else:
        unittest.main()
