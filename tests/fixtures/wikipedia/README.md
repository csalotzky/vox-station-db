# Pinned Wikipedia articles

These files are real article revisions used as a regression corpus for the Wikipedia parser. They
use the same layout as the download cache (`<lang>/<pageid>-<revid>.json`, one `PageRecord` each),
so the importer tests read them as a cache.

- Content comes from de, fr and en Wikipedia and is licensed CC BY-SA 4.0. Each file names the page
  title, page id and revision id; the permanent link is
  `https://<lang>.wikipedia.org/w/index.php?title=<title>&oldid=<revid>`. The authors are listed in
  the page history of that revision.
- The HTML is trimmed to the headings and the `wikitable` tables, which is everything the parser reads.
  The checksum in each file covers the trimmed HTML.
- Coordinates and Wikidata ids exist only for the Belgian articles that were fetched through the
  MediaWiki API client; the other articles have none.
- `golden.json` records, per article, the table kinds and verdicts, the row counts and a hash of the
  extracted rows. It was generated from the parser and the Belgian examples were checked by hand against
  the article tables. Regenerate it with `python -m tests.test_wikipedia_corpus --update`, then review
  the difference before accepting it.
