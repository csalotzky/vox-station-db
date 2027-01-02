# Python ingestion

The Python build imports FM registers from Hungary's NMHH, Austria's RTR, Czechia's ČTÚ and Lithuania's RRT, transmitter data for Finland's Yle, Ireland's RTÉ and Switzerland's Sunshine Radio, US FM allocations from the FCC and NRSC, and French FM transmitters matched to published CSA and Arcom RDS allocations. It discovers Radio Browser candidates from cached inputs.

## Run the Hungarian build

Use Python 3.10 or later. The Hungarian build uses the standard library.

```sh
python -m station_ingest fetch --country HU
python -m station_ingest build --country HU --output .cache/hu-nmhh.sqlite
```

`fetch` saves the five HTML responses and the catalogue JSON in `.cache/hu-nmhh.json`. Run `build` by itself to reuse the snapshot offline. Both commands accept `--snapshot PATH` for a single country. The example uses a separate output file, which can be opened in the [local file viewer](https://csalotzky.github.io/vox-station-db/?local=1). The legacy default for a Hungary-only build is `docs/vox-station-db.sqlite`; use the combined build below to regenerate the published dataset.

The Hungarian configuration in [hu-nmhh.json](sources/hu-nmhh.json) contains the register URLs, column mapping, reviewed row mappings and matching aliases. Stream reviews and supplemental ERP, site and programme evidence are kept in [hu-stream-reviews.csv](sources/hu-stream-reviews.csv) and [hu-supplement.csv](sources/hu-supplement.csv).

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

Single-country builds for Austria, Czechia, Lithuania, Finland, Ireland, Switzerland, the United States and France write `.cache/at-rtr.sqlite`, `.cache/cz-ctu.sqlite`, `.cache/lt-rrt.sqlite`, `.cache/fi-digita.sqlite`, `.cache/ie-comreg.sqlite`, `.cache/ch-bakom.sqlite`, `.cache/us-fcc-nrsc.sqlite` and `.cache/fr-jorf.sqlite` respectively. The corresponding saved snapshots use the same names with a `.json` extension. The example combines nine saved snapshots into the local SQLite database. To package a complete release for GitHub Pages, run `python -m gzip docs/vox-station-db.sqlite` and commit the resulting `docs/vox-station-db.sqlite.gz`. Builds and fetches that include Finland or Switzerland require the PDF dependency.

The Austrian importer reads the [RTR JSON register](https://data.rtr.at/api/v1/tables/MedienFrequenzbuch.json) and selects analogue rows in the FM band. It converts the published maximum ERP to watts and WGS84 coordinates to decimal degrees. Four-digit hexadecimal PIs go into `fm_transmissions.pi`. A six-character expression such as `A9v3FF` is read as two PIs (`A9FF` and `A3FF`, `v` separating two alternatives for the second nibble) and becomes one FM transmission per PI with `pi_verification` `unverified`; the source record keeps the raw expression and notes that the reading is inferred, not documented by RTR (see `station_ingest/pi_patterns.py`). Any other expression is retained in `fm_pi_ranges` and the source records. Only exact PIs are eligible for VOX lookup. [RTR field reference](https://www.rtr.at/rtr/service/opendata/beschreibungen/RTR_Open_Data_Beschreibung_MedienFrequenzbuch.pdf) · [RTR guidance on maximum ERP](https://www.rtr.at/medien/service/frequenzbuecher/HinweiseFrequenzbuch.de.html)

The Czech importer reads the [ČTÚ CSV export](https://data.ctu.gov.cz/sites/default/files/imports/import_rozhlas/prehled_rozhlasovych_kmitoctu.csv), selects `FM Final Lic`, and uses `ANT_ID` as the licence-row identifier. It preserves rows with missing PIs. A slash-separated field such as `2037/2337` yields one record for each exact PI, with the original field retained as evidence. The PI role stays `unknown` because the CSV does not label the alternatives. Coordinates, site elevation, polarization and ERP retain field-level sources.

The Lithuanian importer reads the [RRT frequency table](https://rrt.lt/veiklos-sritys/elektroniniai-rysiai/radijo-spektras/radijas-ir-televizija). It selects FM-band rows with an assigned frequency user and a named programme. It converts ERP from dBW to watts, preserves the original value and records antenna centre height above ground. The table identifies transmitter localities and does not provide tower coordinates.

The Finnish importer reads [Digita's Yle frequency, PI and PS table](https://www.digita.fi/app/uploads/2025/01/Yleisradion-radiokanavien-kayttamat-PI-ja-PS-koodit.pdf), dated 7 January 2025. It reads the PDF grid to preserve empty cells. Regional rows use their own listed PI and PS. The source records retain the corresponding network-wide PI where it differs. The table covers Yle and supplies site names without coordinates or ERP.

The Irish importer reads [ComReg's Radio Broadcast Technical Parameters workbook](https://www.comreg.ie/media/2023/09/Broadcast-Technical-Parameters.xlsx). It imports RTÉ Band II rows and reads PI from `RDS Hex:Title`. It keeps each licensed frequency's coordinates, site elevation, ERP in watts, polarization and antenna height. Source records cite the worksheet row and column.

The Swiss importer matches the regular transmitters in the [2021 Sunshine Radio licence annex](https://rtvdb.ofcomnet.ch/upload/Sunshine%20Radio%20-%20UKW-Funkkonzession%20Stand%2010-02-2021.pdf) against the [BAKOM transmitter register](https://data.geo.admin.ch/ch.bakom.radio-fernsehsender/radio-fernsehsender/radio-fernsehsender_2056_en.json) by site, coordinates, programme and frequency. The annex supplies the PI and licensed maximum ERP, with a page link for each transmitter. The PI stays `unverified` pending current PI evidence.

The US importer matches [NRSC FM PI allocations](https://picodes.nrscstandards.org/fs_pi_codes_allocated.html) to the [FCC FM public file directory](https://publicfiles.fcc.gov/api/service/fm/facility/getall) by facility ID, call sign, community and frequency. It keeps matching active facilities in the 50 states and DC. The NRSC provides the published PI and transmitter coordinates. Each PI stays `unverified` pending evidence of the code used on air. FM translator allocations have their own NRSC table. The Radio Browser matcher uses the call sign and checks any FM frequency in the catalogue label.

The French importer joins [Arcom's FM transmitter lists](https://www.arcom.fr/radio-et-audio-numerique/radio-fm-dab/radios) to the reviewed programme allocations in [fr-arcom-programmes.csv](sources/fr-arcom-programmes.csv). The [2008 CSA allocation](https://www.legifrance.gouv.fr/jorf/article_jo/JORFARTI000018681709) is the default source. The [2024 ici allocation](https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000050853640) supplies the regional network's current programme names and codes. Other decisions are cited per programme. The join uses the exact normalized programme label, so local variants with different labels are skipped. The PI remains `unverified` for these transmitter rows until there is site-specific evidence. Each row links to the Arcom site page and cites the programme allocation separately.

The importer also reads the [JORF XML archives](https://echanges.dila.gouv.fr/OPENDATA/JORF/) listed in [fr-jorf.json](sources/fr-jorf.json) for temporary FM authorizations that give the site, frequency and exact PI. The licence validity period is retained. The [Noël FM annex](https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000055168737) gives 50 W as generic power, stored in the source records.

## Build stages

1. **Fetch.** Cache the [NMHH registers](ID-SOURCES.md#europe) and one Hungarian Radio Browser catalogue snapshot with their URLs and retrieval dates.
2. **Parse and normalize.** Read the HTML tables using the configured columns and section captions. Import the original values and source locators, normalize MHz to Hz and PI to an integer, and derive ECC from the country table. Include ERP when the configured source supplies it. Group transmissions by normalized programme name and PI, keeping nominal site records per transmission unless the source identifies a shared facility.
3. **Match by programme.** Compare normalized names and explicit aliases. Allow spacing and frequency-label differences, and use the programme's transmitter localities to compare qualified names such as Best FM Eger. Keep a catalogue entry's stated frequency as a check against the NMHH frequencies and programme labels. Preserve regional and thematic qualifiers. Keep original and resolved URLs in the cache. Reuse earlier review decisions by programme ID and UUID. New matches start as `candidate`.
4. **Build and check.** Write to a temporary SQLite file, validate its rows and source references, then replace the output on success. Report the count of programmes without candidates and flag changed or missing catalogue entries that need review.

Matching uses cached catalogue responses and checked-in evidence. The build applies deterministic rules, so it can also run offline.

The Hungarian configuration records URLs published by the Budaörs Rádió and Oxygen FM players. Compare these with the catalogue URLs and keep the FM programme unmatched when the stream has no Radio Browser UUID. For Hír FM, map the official player URLs to their transmission areas. Prefer a local UUID and offer the player's default Budapest stream as a fallback candidate when the local stream has no catalogue entry. Label the fallback in the match notes.

## Benchmark stream suggestions

Run the model separately against a saved SQLite baseline and offline Radio Browser catalogues. Use a JSON case manifest containing programme IDs from the `programmes` table. For each manually checked case, include `expected_uuid` with the correct UUID or `null` for a known no-match case. Leave that field out for unlabelled review cases. Explicitly labelled cases with approved matches can serve as controls.

```json
[{"programme_id": "fr-programme-ici-bearn-bigorre"}]
```

```sh
python -m station_ingest benchmark \
  --baseline ~/vox-qwen-bench/baseline.sqlite \
  --cases ~/vox-qwen-bench/cases.json \
  --catalogue "HU=$HOME/vox-qwen-bench/rb-HU.json" \
  --catalogue "FR=$HOME/vox-qwen-bench/rb-FR.json" \
  --output .cache/qwen-results.jsonl \
  --llm-base-url "$LLM_BASE_URL" \
  --llm-model qwen4-35b-a3b-compact \
  --llm-api-key-env STRATA_API_KEY
```

Set `LLM_BASE_URL` to the server's OpenAI-compatible base URL, ending in `/v1`, and export `STRATA_API_KEY` in the environment. Configure the model server for an 8,192-token context. The benchmark sends one request at a time with reasoning off and temperature zero. It ranks the offline catalogue, sends eight entries by default and accepts a UUID only if it was in the shortlist.

Use the same manifest and catalogue snapshots when comparing deterministic builds. The JSONL records baseline matches, the shortlist, the model's choice and whether that UUID is new. Labelled cases also record baseline and shortlist coverage and whether the model was correct. Review the JSONL separately from the SQLite viewer and radio export.

## Add a country

Register a country importer in [cli.py](station_ingest/cli.py). The importer declares its source URLs and default paths. Implement `check_sources(snapshot)` to check the fetched FM inputs and `populate(db, snapshot)` to import the saved inputs into the existing schema and return the expected FM row count. The shared [pipeline](station_ingest/pipeline.py) handles fetching, snapshot files, SQLite transactions, validation and output replacement.

Use the shared HTML reader and normalization functions where the source format fits. Keep source-specific column mappings, programme grouping and exceptions in the country importer. Use [matching.py](station_ingest/matching.py) to match the cached Radio Browser catalogue and apply saved reviews. A country can supply a candidate rule for feeds with specific evidence. Returning `None` uses name-based matching, and returning an empty mapping keeps the programme unmatched.

## Hungarian matching checks

| Case | Expected result |
| --- | --- |
| Kossuth Rádió | The two transmitters share one programme. All three Kossuth UUIDs in the reference catalogue are found. |
| Rádió 7 | The legacy stream UUID stays `candidate` until evidence establishes equivalence. |
| Mária Rádió Régió | The regional programme remains separate and has no approved UUID. The Budapest feed is not used as a fallback. |
| Offline rebuild | The same inputs and review decisions produce the same records without HTTP requests. A failed import preserves the last successful output. |


### Matching and approval

The build ranks Radio Browser candidates by exact programme evidence, frequency, locality, name or alias, broadcaster website, and the catalogue's last stream check. Votes break equivalent ranks. Technical quality and codec suffixes are ignored when comparing labels. Regional and thematic qualifiers remain part of the name.

A programme can supply a broadcaster-published stream URL and its source. An exact match to the effective Radio Browser stream URL permits approval. A matching website is ranking evidence. A reviewed UUID keeps its status while its stream URL is unchanged. Changed URLs require review. The radio export includes candidates and puts approved entries first, then uses rank.

The build reports matched and approved shares by country, counting each programme once. Pending means a programme has at least one candidate and no approved UUID. These figures measure catalogue coverage and review status.

The optional Qwen benchmark uses saved catalogue metadata and writes JSONL for review. Without a case manifest it considers programmes in the supplied catalogue countries. It skips approved and unambiguous matches, except explicitly labelled benchmark controls, and passes only eligible UUIDs to the model. A suggestion carries candidate status in the JSONL.

### Denmark

```sh
python -m station_ingest fetch --country DK
python -m station_ingest build --country DK
python -m station_ingest build --country DK --snapshot /path/to/DaffReport.csv
```

Fetch requests the official Radio/TV CSV export for 87.5–108 MHz and the German Wikipedia category "Sendeanlage in Dänemark" (depth 1) and saves both in `.cache/dk-fm.json`; the article revisions are cached under `.cache/wikipedia`. Build writes `.cache/dk-fm.sqlite` and also accepts the register's original CSV directly (official data only, no Wikipedia step). Fetch requires access to the register, which was reachable from a Danish network during testing.

Wideband retransmissions and frequency intervals are excluded. The build records licence holders as provisional labels per assignment until a source identifies each programme. The reviewed links in `sources/dk-slks-links.json` add only SLKS allocation patterns in `fm_pi_ranges`.

Wikipedia has the role `fill_fields` (`sources/wikipedia/countries/DK.json`). A Wikipedia FM row that matches exactly one official transmission (same frequency, site within 2 km) gives it the PI with its ECC (`unverified`, the article revision is the source), the values the register leaves empty (`erp_w`, `polarization`) and the station name, which replaces the licence holder as the programme name (one programme per name and region). A row without a match, with several matches or with a value that differs from the register is listed in `.cache/wikipedia-dk-report.txt` and changes nothing; no transmission is added. The report also says whether each PI fits an SLKS series (`sources/dk-slks-series.json`, the list of revision 20171219: `v` is one hexadecimal digit from 4 to F). Radio Browser matching for the named programmes is enabled by a `streams` object in `DK.json` and is not enabled yet.

### United Kingdom

```sh
python -m station_ingest fetch --country GB
python -m station_ingest build --country GB
```

Fetch saves the Ofcom VHF and DAB CSVs and the GB Radio Browser catalogue in `.cache/gb-ofcom.json`. Build uses that snapshot offline and writes `.cache/gb-ofcom.sqlite`. If Ofcom returns a browser challenge, download both CSVs from the [TxParams page](https://www.ofcom.org.uk/tv-radio-and-on-demand/coverage-and-transmitters/radio-tech-parameters) as `txparamsvhf.csv` and `txparamsdab.csv` in the same folder and run `python -m station_ingest fetch --country GB --ofcom-dir /path/to/folder`.

FM uses the larger of the reported horizontal and vertical ERP values in each in-use and licensed pair. The individual values, grid reference and switched PIs are kept as field evidence. A switched PI requires independent identification of the local opt-out to enter the radio export. DAB stores the supplied EId, audio SIds, standalone data SIds, ERP and site coordinates. TII and aerial height are kept as field evidence. The radio export includes only audio SIds with a stream candidate.

Contains Ofcom data © Ofcom. [Ofcom open data](https://www.ofcom.org.uk/about-ofcom/our-research/opendata).

### Spain (ES)

Run `python -m station_ingest fetch --country ES` and `python -m station_ingest build --country ES`. Fetch walks the Spanish, English and Catalan radio station category trees and the Spanish, German and English transmitter category trees and follows Spanish frequency annexes. The build reuses the saved Radio Browser catalogue and the exact Wikipedia revisions named in the snapshot.

The import accepts structured tables and explicitly labelled network PI codes associated with an FM frequency list. The network article supplies the PI and the list supplies the frequency and locality. A locality without a named transmitting site has no inferred coordinates. Wikipedia PIs stay unverified. The official RNE frequency register lists ERP and frequency but has no PI or programme column.

The verified partial build processed 53 articles and produced 296 FM transmissions, including 283 with PI. Radio Browser matched 8 of 15 programmes. The radio export contains four PI and UUID pairs for Cadena Dial (`E237`), iCat (`E233`), Los 40 (`E235`) and RPA (`EA86`). The two national services use nationwide streams when matching the network name.

### Australia (AU) and Canada (CA)

Use `python -m station_ingest fetch --country AU` or `--country CA`, then build from the saved snapshot with `python -m station_ingest build --country AU` or `--country CA`. Both snapshots store the regulator file and the country slice of Radio Browser.

Australia reads the FM sheet of the ACMA Excel archive. Saved ACMA station book PDFs are also supported. Licensed rows use unknown operating status. Anonymous listings are skipped. The curated TVCL supplement adds PI and PS only when the call sign and frequency point to one licence and service area. The importer does not infer a PI from frequency.

Canada reads the ISED FM technical database and selects operational (`OP`) records in Canadian provinces and territories. The ISED workbook supplies the PI calculation for supported call signs. CBC network PIs and low-power codes remain unresolved. Repeaters use the parent call sign only when that FM parent appears in the operational data. The build retains the formula and source references and reports derived PIs as unverified. Canadian HD subchannels are excluded from FM stream matching.

## Thailand

Run `python -m station_ingest fetch --country TH` and `python -m station_ingest build --country TH`. Fetch packages the checked-in transcription of Table 5 from NBTC frequency plan No. 101-2564 (2021) with a fresh Radio Browser country slice. Build uses the saved snapshot offline. The source CSV preserves the Gazette PDF page and row for each frequency, PI, call sign, coordinate, maximum ERP and antenna height. Historical plan assignments have unknown operating status. Programme identities are sourced separately from the regulator and broadcasters. Only identified programmes are eligible for catalogue matching.

### Czech and French DAB service IDs

The Czech build reads the June 2026 ČTÚ PDF. Install the optional PDF dependency before building a snapshot that includes it. France follows the links in the Arcom station index and saves the published service IDs, detail URLs and list of failed requests in the snapshot. Build uses saved input offline. The output uses an unspecified ensemble when the service register does not identify a multiplex. Matching reuses existing FM programmes when their names or explicit aliases agree. Conflicting programme labels for a single SId stay in SQLite without an exportable ECC.

Germany reads DAB from the regional worksheets of the existing Public Value snapshot. Single, exact audio SIds are associated with the listed ensemble IDs. Block lists are retained as source evidence without pairing them by position to ensemble IDs. Poland and Italy add the checked-in KRRiT and AGCOM supplements to the saved country builds. The supplements record their historical assignment sources and the programme line-ups used to select services.

## South Tyrol and foreign relays

Run `python -m station_ingest fetch --country IT` and then `python -m station_ingest build --country IT`. The snapshot includes the RAS HTML, Wikipedia manifest and IT, AT, CH and DE Radio Browser responses. Keep the Wikipedia article cache for offline builds. Older snapshots without RAS still build FM and the AGCOM supplement. Missing foreign catalogues leave relay candidates empty.

The final build separates homonyms by assignment before rematching relays. A reported ECC takes precedence. Derivation requires an identified programme and a compatible allocation in [the country table](station_ingest/identifiers.py). Site country alone cannot resolve a foreign digit. The programme country selects the catalogue. Local assignments of foreign programmes retain their local identifier. See `fm_overview.site_country_code` and `dab_overview.programme_country_code`. The DAB view also exposes `short_label` and `ecc_origin` from field evidence.

RAS rows require a reviewed long label and SId together. Changed or disputed assignments retain the source SId with a null ECC, preventing export even if a candidate is later added. Run `python scripts/audit_identifiers.py docs/vox-station-db.sqlite ID-REVIEW.csv` to refresh the review list. Multiple labels alone do not prove a collision.
