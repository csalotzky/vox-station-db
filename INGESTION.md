# Python ingestion

The Python build imports FM registers from Hungary's NMHH, Austria's RTR, Czechia's ČTÚ and Lithuania's RRT, transmitter data for Finland's Yle, Ireland's RTÉ and Switzerland's Sunshine Radio, US FM allocations from the FCC and NRSC, and French FM transmitters matched to published CSA and Arcom RDS allocations. It discovers Radio Browser candidates from cached inputs. The original seven-row Hungarian sample remains available as a reference run.

## Run the Hungarian build

Use Python 3.10 or later. The Hungarian build uses the standard library.

```sh
python -m station_ingest fetch --country HU
python -m station_ingest build --country HU --output .cache/hu-nmhh.sqlite
```

`fetch` saves the five HTML responses and the catalogue JSON in `.cache/hu-nmhh.json`. Run `build` by itself to reuse the snapshot offline. Both commands accept `--snapshot PATH` for a single country. The example uses a separate output file, which can be opened in the [local file viewer](https://csalotzky.github.io/vox-station-db/?local=1). The legacy default for a Hungary-only build is `docs/vox-station-db.sqlite`; use the combined build below to regenerate the published dataset.

Add `--pilot-only` to both commands to run the original seven transmissions. This mode uses `.cache/hu-pilot.json` and writes `.cache/hu-pilot.sqlite` by default.

The original `python scripts/hu_pilot.py` command still accepts the same arguments.

The pilot configuration in [hu-pilot.json](sources/hu-pilot.json) contains the register URLs, column mapping, row selections and matching aliases. Reviewed stream decisions and the supplemental ERP, site and programme evidence are kept in [hu-pilot-stream-reviews.csv](sources/hu-pilot-stream-reviews.csv) and [hu-pilot-supplement.csv](sources/hu-pilot-supplement.csv).

## Run the combined build

```sh
python -m station_ingest fetch --country AT
python -m station_ingest build --country AT
python -m station_ingest fetch --country CZ
python -m station_ingest build --country CZ
python -m station_ingest fetch --country LT
python -m station_ingest build --country LT
python -m pip install -r requirements-pdf.txt
python -m station_ingest fetch --country FI
python -m station_ingest build --country FI
python -m station_ingest fetch --country IE
python -m station_ingest build --country IE
python -m station_ingest fetch --country CH
python -m station_ingest build --country CH
python -m station_ingest fetch --country US
python -m station_ingest build --country US
python -m station_ingest fetch --country FR
python -m station_ingest build --country FR
python -m station_ingest build --country HU --country AT --country CZ --country LT --country FI --country IE --country CH --country US --country FR
```

Single-country builds for Austria, Czechia, Lithuania, Finland, Ireland, Switzerland, the United States and France write `.cache/at-rtr.sqlite`, `.cache/cz-ctu.sqlite`, `.cache/lt-rrt.sqlite`, `.cache/fi-digita.sqlite`, `.cache/ie-comreg.sqlite`, `.cache/ch-bakom.sqlite`, `.cache/us-fcc-nrsc.sqlite` and `.cache/fr-jorf.sqlite` respectively. The corresponding saved snapshots use the same names with a `.json` extension. The combined build uses the nine saved snapshots and updates the database served by the viewer. Builds and fetches that include Finland or Switzerland require the PDF dependency.

The Austrian importer reads the [RTR JSON register](https://data.rtr.at/api/v1/tables/MedienFrequenzbuch.json) and selects analogue rows in the FM band. It converts the published maximum ERP to watts and WGS84 coordinates to decimal degrees. Four-digit hexadecimal PIs go into `fm_transmissions.pi`. RTR expressions such as `A9v3FF` are retained in `fm_pi_ranges` and the transmission's source records. Only exact PIs are eligible for VOX lookup. [RTR field reference](https://www.rtr.at/rtr/service/opendata/beschreibungen/RTR_Open_Data_Beschreibung_MedienFrequenzbuch.pdf) · [RTR guidance on maximum ERP](https://www.rtr.at/medien/service/frequenzbuecher/HinweiseFrequenzbuch.de.html)

The Czech importer reads the [ČTÚ CSV export](https://data.ctu.gov.cz/sites/default/files/imports/import_rozhlas/prehled_rozhlasovych_kmitoctu.csv), selects `FM Final Lic`, and uses `ANT_ID` as the licence-row identifier. It preserves rows with missing PIs. A slash-separated field such as `2037/2337` yields one record for each exact PI, with the original field retained as evidence. The PI role stays `unknown` because the CSV does not label the alternatives. Coordinates, site elevation, polarization and ERP retain field-level sources.

The Lithuanian importer reads the [RRT frequency table](https://rrt.lt/veiklos-sritys/elektroniniai-rysiai/radijo-spektras/radijas-ir-televizija). It selects FM-band rows with an assigned frequency user and a named programme. It converts ERP from dBW to watts, preserves the original value and records antenna centre height above ground. The table identifies transmitter localities and does not provide tower coordinates.

The Finnish importer reads [Digita's Yle frequency, PI and PS table](https://www.digita.fi/app/uploads/2025/01/Yleisradion-radiokanavien-kayttamat-PI-ja-PS-koodit.pdf), dated 7 January 2025. It reads the PDF grid to preserve empty cells. Regional rows use their own listed PI and PS. The source records retain the corresponding network-wide PI where it differs. The table covers Yle and supplies site names without coordinates or ERP.

The Irish importer reads [ComReg's Radio Broadcast Technical Parameters workbook](https://www.comreg.ie/media/2023/09/Broadcast-Technical-Parameters.xlsx). It imports RTÉ Band II rows and reads PI from `RDS Hex:Title`. It keeps each licensed frequency's coordinates, site elevation, ERP in watts, polarization and antenna height. Source records cite the worksheet row and column.

The Swiss importer matches the regular transmitters in the [2021 Sunshine Radio licence annex](https://rtvdb.ofcomnet.ch/upload/Sunshine%20Radio%20-%20UKW-Funkkonzession%20Stand%2010-02-2021.pdf) against the [BAKOM transmitter register](https://data.geo.admin.ch/ch.bakom.radio-fernsehsender/radio-fernsehsender/radio-fernsehsender_2056_en.json) by site, coordinates, programme and frequency. The annex supplies the PI and licensed maximum ERP, with a page link for each transmitter. The PI stays `unverified` pending current PI evidence.

The US importer matches [NRSC FM PI allocations](https://picodes.nrscstandards.org/fs_pi_codes_allocated.html) to the [FCC FM public file directory](https://publicfiles.fcc.gov/api/service/fm/facility/getall) by facility ID, call sign, community and frequency. It keeps matching active facilities in the 50 states and DC. The NRSC provides the published PI and transmitter coordinates. Each PI stays `unverified` pending evidence of the code used on air. FM translator allocations have their own NRSC table. The Radio Browser matcher uses the call sign and checks any FM frequency in the catalogue label.

The French importer joins [Arcom's FM transmitter lists](https://www.arcom.fr/radio-et-audio-numerique/radio-fm-dab/radios) to the reviewed programme allocations in [fr-arcom-programmes.csv](sources/fr-arcom-programmes.csv). The [2008 CSA allocation](https://www.legifrance.gouv.fr/jorf/article_jo/JORFARTI000018681709) is the default source. The [2024 ici allocation](https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000050853640) supplies the regional network's current programme names and codes. Other decisions are cited per programme. The join uses the exact normalized programme label, so local variants with different labels are skipped. The PI remains `unverified` for these transmitter rows until there is site-specific evidence. Each row links to the Arcom site page and cites the programme allocation separately.

The importer also reads the [JORF XML archives](https://echanges.dila.gouv.fr/OPENDATA/JORF/) listed in [fr-jorf.json](sources/fr-jorf.json) for temporary FM authorizations that give the site, frequency and exact PI. The licence validity period is retained. The [Noël FM annex](https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000055168737) gives 50 W as generic power, stored in the source records.

## Build stages

1. **Fetch.** Cache the [NMHH registers](PI-SOURCES.md#europe) and one Hungarian Radio Browser catalogue snapshot with their URLs and retrieval dates.
2. **Parse and normalize.** Read the HTML tables using the configured columns and section captions. Import the original values and source locators, normalize MHz to Hz and PI to an integer, and derive ECC from the country table. Include ERP when the configured source supplies it. Group transmissions by normalized programme name and PI, keeping nominal site records per transmission unless the source identifies a shared facility.
3. **Match by programme.** Compare normalized names and explicit aliases. Allow spacing and frequency-label differences, and use the programme's transmitter localities to compare qualified names such as Best FM Eger. Keep a catalogue entry's stated frequency as a check against the NMHH frequencies and programme labels. Preserve regional and thematic qualifiers. Keep original and resolved URLs in the cache. Reuse earlier review decisions by programme ID and UUID. New matches start as `candidate`.
4. **Build and check.** Write to a temporary SQLite file, validate its rows and source references, then replace the output on success. Report the count of programmes without candidates and flag changed or missing catalogue entries that need review.

Matching uses cached catalogue responses and checked-in evidence. The build applies deterministic rules, so it can also run offline.

The Hungarian configuration records URLs published by the Budaörs Rádió and Oxygen FM players. Compare these with the catalogue URLs and keep the FM programme unmatched when the stream has no Radio Browser UUID. For Hír FM, map the official player URLs to their transmission areas. Prefer a local UUID and offer the player's default Budapest stream as a fallback candidate when the local stream has no catalogue entry. Label the fallback in the match notes.

## Add a country

Register a country importer in [cli.py](station_ingest/cli.py). The importer declares its source URLs and default paths. Implement `check_sources(snapshot)` to check the fetched FM inputs and `populate(db, snapshot)` to import the saved inputs into the existing schema and return the expected FM row count. The shared [pipeline](station_ingest/pipeline.py) handles fetching, snapshot files, SQLite transactions, validation and output replacement.

Use the shared HTML reader and normalization functions where the source format fits. Keep source-specific column mappings, programme grouping and exceptions in the country importer. Use [matching.py](station_ingest/matching.py) to match the cached Radio Browser catalogue and apply saved reviews. A country can supply a candidate rule for feeds with specific evidence. Returning `None` uses name-based matching, and returning an empty mapping keeps the programme unmatched.

## Seven-row reference cases

| Case | Expected result on the reference snapshots |
| --- | --- |
| FM extraction | Seven transmissions, six programmes and traceable source values for the FM fields. |
| Kossuth Rádió | The two transmitters share one programme. All three Kossuth UUIDs in the reference catalogue are found. |
| Rádió 7 | The legacy stream UUID stays `candidate` until evidence establishes equivalence. |
| Mária Rádió Régió | The regional programme remains separate and has no approved UUID. The Budapest feed is not used as a fallback. |
| Offline rebuild | The same inputs and review decisions produce the same records without HTTP requests. A failed import preserves the last successful output. |
