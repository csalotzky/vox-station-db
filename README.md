# vox-station-db

A small table that tells a VOX radio which [Radio Browser](https://www.radio-browser.info/) web stream belongs to an FM or DAB station. This repository builds it: the source data, the scripts and the released binary. The radio side (download, check, lookup) lives in [vox-core](https://github.com/csalotzky/vox-core).

The SQLite database covers the Hungarian NMHH, Austrian RTR, Czech ČTÚ and Lithuanian RRT FM registers, Digita's Finnish Yle and ComReg's Irish RTÉ transmitter tables, BAKOM's Swiss Sunshine Radio data, US FM allocations from the FCC and NRSC, and French FM transmitters matched to published CSA and Arcom RDS allocations. The radio downloads [vox-station-db.bin](vox-station-db.bin), written from the database by the radio export.

See the [station data model](DATA-MODEL.md) for storage, Radio Browser matching, and the data retained for DX.

The [Python ingestion guide](INGESTION.md) covers source collection and offline builds.

## Database viewer

The [published viewer](https://csalotzky.github.io/vox-station-db/) downloads and opens `docs/vox-station-db.sqlite.gz` automatically. Select `fm_transmission_sources` for field-level sources, the original values and the location of each value in its source. Use the country, PI, and verification filters to narrow either view. The [local file mode](https://csalotzky.github.io/vox-station-db/?local=1) keeps your SQLite file in the browser.

The database stores published maximum ERP in `erp_max_w` and published ERP such as the Czech, Lithuanian and Irish values in `erp_w`. See the [combined Python build](INGESTION.md#run-the-combined-build) to rebuild the published database.

The [FM stream matches](https://csalotzky.github.io/vox-station-db/?table=fm_stream_matches) view shows Radio Browser UUIDs and the review status for each transmission. Mária Rádió Régió has a separate Zalaegerszeg option in the official player, recorded in `fm_transmission_sources`. That feed has no matching Radio Browser UUID.

In the repository's GitHub Pages settings, select **Deploy from a branch**, then **main** and **/docs**. The viewer bundles [sql.js 1.17.0](https://github.com/sql-js/sql.js/releases/tag/v1.17.0) under its [MIT licence](docs/vendor/sql.js/LICENSE).

## Use in the radio

- The file is at most 512 KB (524288 bytes, room for 26213 rows) and is stored in flash as it is.
- The radio checks it weekly and on "Sync now". It reads the 20-byte header first and downloads the whole file only if `data_version` is newer.
- A lookup is a binary search for `(ecc, code)`, then a test of `sources`. Finding the DAB code of an FM station (or the other way round) means finding the other rows with the same `uuid`.
- A file with a bad size, magic, format or checksum is ignored.

## File layout

One header, then `row_count` rows. All integers are little-endian, there is no padding and nothing after the last row.

```c
typedef struct              // 20 bytes, start of the file
{
    uint32_t magic;         // the bytes 'V' 'X' 'D' 'B'
    uint16_t format;        // 1; the radio ignores a format it does not know
    uint16_t reserved;      // 0
    uint32_t data_version;  // newer wins, e.g. 20261229
    uint32_t row_count;
    uint32_t crc32;         // CRC-32 of all row bytes (the one of zlib)
} vox_station_db_header_s;

typedef struct              // 20 bytes, sorted by ecc, then code
{
    uint8_t ecc;            // extended country code (ETSI TS 101 756)
    uint8_t sources;        // bits: 1 FM, 2 DAB
    uint16_t code;          // FM: RDS PI, DAB: 16-bit service id
    uint8_t uuid[16];       // Radio Browser station UUID, bytes in the order of its text form
} vox_station_db_row_s;
```

- The first hex digit of `code` with `ecc` gives the country (Hungary: `B` + `E0`).
- FM PI and DAB service id are often the same: one row with `sources = 3`. When they differ (BBC Radio 1: FM `C201`, DAB `C221`), use two rows with the same `uuid`.
- Several rows may have the same `(ecc, code)`. Put the best match first: the radio takes the first one, and the user accepts or rejects it.
- Audio services with a 16-bit id only.

## Data rules

- Only data that may be passed on goes into this repository: it is public.
- Nothing from RadioDNS may be collected: its terms allow showing it live, not building tables from it.
- Do not copy another provider's database without permission. Check the terms of every source before using it, and write the source down.
- Radio Browser data is public domain. See the [ID source catalogue](ID-SOURCES.md) for country-specific PI assignments and coverage.

## Radio export

Run `python scripts/export_radio.py` after the database has changed, then commit `vox-station-db.bin`. It takes every FM transmission with a PI and a stream match that is not rejected, approved matches first, and reads the file back before it writes it. `data_version` is the day of the export (`--version` sets another one); the radio downloads only a newer one.

The Austria adapter imports FM and DAB+ with the same fetch and build commands. The local build includes the current DAB lineup and exports audio services with a sourced 16-bit SId, an ECC and a stream match. The published database is an earlier FM snapshot.

Not decided: the licence of the data.
