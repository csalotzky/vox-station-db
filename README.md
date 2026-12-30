# vox-station-db

A small table that tells a VOX radio which [Radio Browser](https://www.radio-browser.info/) web stream belongs to an FM or DAB station. This repository builds it: the source data, the scripts and the released binary. The radio side (download, check, lookup) lives in [vox-core](https://github.com/csalotzky/vox-core).

The Hungarian NMHH FM registers are available in SQLite. The radio export is planned.

See the [station data model](DATA-MODEL.md) for storage, Radio Browser matching, and the data retained for DX.

The [Python ingestion pilot](INGESTION.md) defines the first automated build and its acceptance cases.

## Database viewer

The [published viewer](https://csalotzky.github.io/vox-station-db/) opens `docs/vox-station-db.sqlite` automatically. The Hungarian build covers the five [NMHH FM registers](PI-SOURCES.md#europe). Select `fm_transmission_sources` for field-level sources, the original values and the location of each value in its source. Use the country, PI, and verification filters to narrow either view. The [local file mode](https://csalotzky.github.io/vox-station-db/?local=1) keeps your SQLite file in the browser.

The pilot stores published maximum ERP in `erp_max_w` and frequency-plan coordinates as coordinated site locations. The source locators identify the historical reports and plans. For other countries, start with the station register and collect ERP when it is readily available there or in a linked official table. See the [Python build commands](INGESTION.md#run-the-hungarian-build) to rebuild the published database.

The [FM stream matches](https://csalotzky.github.io/vox-station-db/?table=fm_stream_matches) view shows Radio Browser UUIDs and the review status for each transmission. Mária Rádió Régió has a separate Zalaegerszeg option in the official player, recorded in `fm_transmission_sources`. The pilot found no Radio Browser UUID for that feed.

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
- Radio Browser data is public domain. PI sources are per country; in the USA the PI follows from the call letters (NRSC-4-B, with exceptions).

## First steps

1. A test file with a few hand-made rows, to develop the radio side against.
2. A generator: input rows as text (CSV), output the binary file, with a check that reads it back.
3. Hungary.

Not decided: the licence of the data, and whether released files are also committed (needed for the jsDelivr mirror, which does not serve release assets).
