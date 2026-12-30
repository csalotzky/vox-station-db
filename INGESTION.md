# Python ingestion pilot

The Python pilot rebuilds seven Hungarian FM rows and discovers Radio Browser candidates from cached inputs. It uses the existing SQLite schema and viewer. The hand-checked sample provides reference cases for comparing the Python output.

## Run the pilot

Use Python 3.10 or later. The script uses the standard library.

```sh
python scripts/hu_pilot.py fetch
python scripts/hu_pilot.py build
```

`fetch` saves the four HTML responses and the catalogue JSON in `.cache/hu-pilot.json`. Run `build` by itself to reuse the snapshot offline. Both commands accept `--snapshot PATH`. The build writes to `docs/vox-station-db.sqlite` by default. Use `--output PATH` for a separate database, which can be opened in the [local file viewer](https://csalotzky.github.io/vox-station-db/?local=1).

The pilot configuration in [hu-pilot.json](sources/hu-pilot.json) contains the register URLs, column mapping, row selections and matching aliases. Reviewed stream decisions and the supplemental ERP, site and programme evidence are kept in [hu-pilot-stream-reviews.csv](sources/hu-pilot-stream-reviews.csv) and [hu-pilot-supplement.csv](sources/hu-pilot-supplement.csv).

## First runnable slice

1. **Fetch.** Cache the four relevant [NMHH registers](PI-SOURCES.md#europe) and one Hungarian Radio Browser catalogue snapshot. Keep the source URLs and retrieval dates. The build reads these files locally, so the same snapshots can be processed again offline.
2. **Parse and normalize.** Use a shared HTML table reader with configuration for the NMHH columns and section headings. Select the seven pilot rows by programme, nominal site and frequency after parsing. Import the original values and source locators, normalize MHz to Hz and PI to an integer, and derive ECC from the country table. Include ERP when the configured source supplies it.
3. **Match by programme.** Search the cached Radio Browser catalogue once per programme using normalized names and explicit aliases. Keep each plausible UUID with its original and resolved URLs in the cache. Use region and programme qualifiers when comparing feeds. Preserve multiple candidates and reuse prior review decisions by programme ID and UUID. New matches start as `candidate`.
4. **Build and check.** Write to a temporary SQLite file, validate the seven rows and their source references, then replace the output on success. Report missing rows, programmes without a match and changed catalogue entries that need review. The output must open in the existing viewer.

Station websites can be recorded as evidence for individual review decisions. The pilot takes its automatic matching inputs from the two catalogues. The first run uses deterministic matching. Optional AI can be evaluated against the same saved candidates later.

## Acceptance cases

| Case | Expected result on the reference snapshots |
| --- | --- |
| FM extraction | Seven transmissions, six programmes and traceable source values for the FM fields. |
| Kossuth Rádió | The two transmitters share one programme. All three Kossuth UUIDs in the reference catalogue are found. |
| Rádió 7 | The legacy stream UUID stays `candidate` until evidence establishes equivalence. |
| Mária Rádió Régió | The regional programme remains separate and has no approved UUID. The Budapest feed is not used as a fallback. |
| Offline rebuild | The same inputs and review decisions produce the same records without HTTP requests. A failed import preserves the last successful output. |

Once this slice passes, use one structured source from another country to test reuse of normalization, validation, matching and SQLite output.
