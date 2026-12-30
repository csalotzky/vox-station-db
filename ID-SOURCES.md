# Station ID sources

Where each country's official sources give the identifiers the radio matches on: the FM RDS PI code, the DAB service identifier (SId) with its ensemble, and the ECC that completes them. The ECC is not published by the registers; it is derived from the country digit of the PI (or taken from the DAB ensemble) with the ETSI TS 101 756 country table.

The numbers below describe the saved snapshots of 2026-12-30 built offline with the repository at commit 7e421a7 (main, 2026-12-30). Units are named in each line: programme rows, FM transmissions, DAB services, or export rows.

## Europe

**Full register** covers all FM transmitters in the stated licensing or on-air register. Individual entries may lack PI. **Partial** covers a subset of services. **Unconfirmed** means completeness is unknown. — means no source is listed.

✅ complete · 🟡 partial · ❌ not implemented. The last column counts distinct programmes per technology from a local offline build of the configured country snapshots. Matched means the programme has at least one Radio Browser stream candidate. Approved is an optional extra proof (a broadcaster-published stream URL that equals the catalogue URL, or a reviewed link) and is 0 where nothing was verified this way; it is not needed for a candidate to reach the radio file. Programmes without a candidate are included in the total. FM and DAB can share programmes. Identifier counts per source are in the last section.

| Country | Official sources | Official coverage | Wikipedia | Fetch | Build | Stream candidates (Radio Browser) |
| --- | --- | --- | --- | --- | --- | --- |
| Albania | — | — | — | ❌ | ❌ | — |
| Andorra | — | — | — | ❌ | ❌ | — |
| Armenia | — | — | — | ❌ | ❌ | — |
| Austria | [RTR frequency register API](https://data.rtr.at/api/v1/tables/MedienFrequenzbuch.json), [field reference](https://www.rtr.at/rtr/service/opendata/beschreibungen/RTR_Open_Data_Beschreibung_MedienFrequenzbuch.pdf) · `Analoger Hörfunk`, FM band, `funkst_rds`, [RTR DAB multiplex directory](https://www.rtr.at/medien/service/verzeichnisse/mux/MUX.de.html) | FM: full register (public and private); DAB: 8 multiplexes, partial SId and bitrate coverage | — | FM ✅ · DAB ✅ | FM ✅ · DAB ✅ | FM 59/71 matched, 0 approved<br>DAB 46/72 matched, 0 approved |
| Azerbaijan | — | — | — | ❌ | ❌ | — |
| Belarus | — | — | — | ❌ | ❌ | — |
| Belgium | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Belgien>), the only source (role primary) | ✅ | ✅ | FM 18/25 matched, 0 approved (17 exact name, 1 relaxed name) |
| Bosnia and Herzegovina | — | — | — | ❌ | ❌ | — |
| Bulgaria | — | — | — | ❌ | ❌ | — |
| Croatia | — | — | — | ❌ | ❌ | — |
| Cyprus | — | — | — | ❌ | ❌ | — |
| Czechia | [ČTÚ radio transmitters catalogue](https://data.ctu.gov.cz/dataset/rozhlasove-vysilace/resource/1a58715c-6968-4226-84c9-8fad635fe99e), [CSV export](https://data.ctu.gov.cz/sites/default/files/imports/import_rozhlas/prehled_rozhlasovych_kmitoctu.csv), [extended dataset](https://data.ctu.gov.cz/dataset/vyzarovaci-diagramy-anten-vydanych-individualnich-opravneni-rozhlasovych-televiznich) · `FM Final Lic`, `PI KÓD RDS` | Full register (licensed FM transmitters) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Tschechien>) | ✅ | ✅ | 70/93 matched, 0 approved (12 by shared PI) |
| Denmark | [Frequency Register CSV export](https://datavejviser-indtastning.digst.govcloud.dk/dataset/94ba68aa-6ef4-4d53-ae03-928b15f55e42/resource/865da92d-7727-499e-ab58-760ed2c09970), [SLKS PI ranges](https://slks.dk/fileadmin/user_upload/0_SLKS/Dokumenter/Medier/Radio/2017/kommerciel_radio/Udbud_af_kommerciel_lokalradio/Lister/PIkoder20171219.pdf), [reviewed network links](sources/dk-slks-links.json) | Local and nationwide frequency licences; partial PI range coverage | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_D%C3%A4nemark>) | ✅ | 🟡 | none yet |
| Estonia | [TTJA FM register](https://ttja.ee/sites/default/files/documents/2025-07/FMraadio_2025.07.04.pdf), [TTJA measurements](https://ttja.ee/sites/default/files/documents/2026-08/Lisa%204-%20MENETLUSTOIMINGU%20PROTOKOLL%20Paldiski-Pakri%20FM-DAB%20ringh%C3%A4%C3%A4ling%20m%C3%B5%C3%B5tmised%2005.02.26.pdf) · [reviewed observations](sources/ee-ttja-measurements.csv) | Partial (four observed PI and frequency pairs) | — | ✅ | ✅ | 3/4 matched, 0 approved |
| Finland | [Digita Yle FM PI and PS codes (PDF)](https://www.digita.fi/app/uploads/2025/01/Yleisradion-radiokanavien-kayttamat-PI-ja-PS-koodit.pdf) | Partial (Yle public-service FM only) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Finnland>) | ✅ | ✅ | 23/29 matched, 0 approved |
| France | [Arcom FM transmitter lists](https://www.arcom.fr/radio-et-audio-numerique/radio-fm-dab/radios), [CSA RDS allocations](https://www.legifrance.gouv.fr/jorf/article_jo/JORFARTI000018681709), [Arcom ici allocations](https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000050853640), [JORF XML downloads](https://www.data.gouv.fr/datasets/jorf-les-donnees-de-ledition-lois-et-decrets-du-journal-officiel) | Partial (national services, the ici network and selected local allocations) | [fr category](<https://fr.wikipedia.org/wiki/Cat%C3%A9gorie:%C3%89metteur_de_radiofr%C3%A9quences_en_France>) | ✅ | ✅ | 63/72 matched, 0 approved |
| Georgia | — | — | [en category](<https://en.wikipedia.org/wiki/Category:Communication_towers_in_Georgia_(country)>) | ❌ | ❌ | — |
| Germany | [Public Value Audio](https://www.die-medienanstalten.de/aufgaben/vielfaltssicherung/public-value/) · [V3 workbook](https://www.die-medienanstalten.de/fileadmin/user_upload/die_medienanstalten/Aufgaben/Vielfaltssicherung/Public_Value/Listungen_2026/Gesamtdokument_Public_Value_Audio_V3.xlsx), 27 November 2026 | Partial (listed Public Value FM services with unambiguous PI and frequency rows) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Deutschland>) | ✅ | ✅ | 220/273 matched, 0 approved |
| Greece | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Turm_in_Griechenland>) | ❌ | ❌ | — |
| Hungary | NMHH FM transmitter HTML tables with PI codes · [national public service](https://nmhh.hu/cikk/185578/URHFM_radioallomasok__orszagos_kozszolgalati_halozatok), [national commercial](https://nmhh.hu/cikk/196119/URHFM_radioallomasok__orszagos_kereskedelmi_halozat), [regional](https://nmhh.hu/cikk/185577/URHFM_radioallomasok__korzeti), [local](https://nmhh.hu/cikk/183544/URHFM_radioallomasok__helyi), [small community](https://nmhh.hu/cikk/185576/URHFM_radioallomasok__kiskozossegi) | Full register across the five lists (each covers the category named in its link) | [hu category](<https://hu.wikipedia.org/wiki/Kateg%C3%B3ria:Magyarorsz%C3%A1g_ad%C3%B3tornyai>) | ✅ | ✅ | 113/148 matched, 3 approved |
| Iceland | — | — | [en category](<https://en.wikipedia.org/wiki/Category:Towers_in_Iceland>) | ❌ | ❌ | — |
| Ireland | [ComReg Radio Broadcast Technical Parameters (XLSX)](https://www.comreg.ie/media/2023/09/Broadcast-Technical-Parameters.xlsx) · RTÉ Band II, `RDS Hex:Title` | Partial (RTÉ public-service FM only) | [en category](<https://en.wikipedia.org/wiki/Category:Transmitter_sites_in_Ireland>) | ✅ | ✅ | 4/4 matched, 0 approved |
| Italy | — | — | [it category](<https://it.wikipedia.org/wiki/Categoria:Torri_di_trasmissione_d%27Italia>) | ❌ | ❌ | — |
| Kazakhstan | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Kasachstan>) | ❌ | ❌ | — |
| Kosovo | — | — | — | ❌ | ❌ | — |
| Latvia | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Turm_in_Lettland>) | ❌ | ❌ | — |
| Liechtenstein | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Liechtenstein>) | ❌ | ❌ | — |
| Lithuania | [RRT FM frequency register](https://rrt.lt/veiklos-sritys/elektroniniai-rysiai/radijo-spektras/radijas-ir-televizija) · `RDS PI kodas` | Full register (planned and assigned FM frequencies) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Litauen>) | ✅ | ✅ | 39/46 matched, 0 approved |
| Luxembourg | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Luxemburg>) | ❌ | ❌ | — |
| Malta | — | — | [en category](<https://en.wikipedia.org/wiki/Category:Towers_in_Malta>) | ❌ | ❌ | — |
| Moldova | — | — | [en category](<https://en.wikipedia.org/wiki/Category:Transmitter_sites_in_Moldova>) | ❌ | ❌ | — |
| Monaco | — | — | — | ❌ | ❌ | — |
| Montenegro | — | — | — | ❌ | ❌ | — |
| Netherlands | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_den_Niederlanden>) | ❌ | ❌ | — |
| North Macedonia | — | — | — | ❌ | ❌ | — |
| Norway | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Norwegen>) | ❌ | ❌ | — |
| Poland | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Polen>) · [pl category](<https://pl.wikipedia.org/wiki/Kategoria:Radiowe_centra_nadawcze_w_Polsce>) | ❌ | ❌ | — |
| Portugal | — | — | — | ❌ | ❌ | — |
| Romania | — | — | [en category](<https://en.wikipedia.org/wiki/Category:Transmitter_sites_in_Romania>) | ❌ | ❌ | — |
| Russia | [Russian Radio Academy FM PI registration database](https://radiords.ru/poisk-pi/) | Unconfirmed (registered PI codes) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Russland>) · [ru category](<https://ru.wikipedia.org/wiki/%D0%9A%D0%B0%D1%82%D0%B5%D0%B3%D0%BE%D1%80%D0%B8%D1%8F:%D0%A2%D0%B5%D0%BB%D0%B5%D0%B1%D0%B0%D1%88%D0%BD%D0%B8_%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D0%B8>) | ❌ | ❌ | — |
| San Marino | — | — | — | ❌ | ❌ | — |
| Serbia | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Turm_in_Serbien>) | ❌ | ❌ | — |
| Slovakia | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_der_Slowakei>) | ❌ | ❌ | — |
| Slovenia | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Slowenien>), configured (`sources/wikipedia/countries/SI.json`) but not registered in the command line | ❌ | ❌ | — |
| Spain | — | — | [es category](<https://es.wikipedia.org/wiki/Categor%C3%ADa:Torres_de_comunicaciones_de_Espa%C3%B1a>) | ❌ | ❌ | — |
| Sweden | Teracom FM RDS codes · [original PDF URL](https://www.teracom.se/globalassets/rds-koder-i-det-svenska-fm-natet2.pdf) (404) | Unconfirmed (linked PDF unavailable) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Schweden>) | ❌ | ❌ | — |
| Switzerland | [BAKOM licence annexes by date and programme](sources/ch-bakom.json), [current transmitter register](https://data.geo.admin.ch/ch.bakom.radio-fernsehsender/radio-fernsehsender/radio-fernsehsender_2056_en.json), [broadcaster directory](https://www.bakom.admin.ch/de/informationen-ueber-radio-und-fernsehveranstalter) | Partial (licence sites matched to current FM entries) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_der_Schweiz>) | ✅ | ✅ | 10/12 matched, 0 approved |
| Türkiye | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_der_T%C3%BCrkei>) | ❌ | ❌ | — |
| Ukraine | — | — | [en category](<https://en.wikipedia.org/wiki/Category:Radio_masts_and_towers_in_Ukraine>) | ❌ | ❌ | — |
| United Kingdom | [Ofcom TxParams VHF CSV](https://www.ofcom.org.uk/tv-radio-and-on-demand/coverage-and-transmitters/radio-tech-parameters) · PI code, switched PI | Full register (on-air FM transmitters) | [en category](<https://en.wikipedia.org/wiki/Category:Transmitter_sites_in_the_United_Kingdom>) | ❌ | ❌ | — |
| Vatican City | — | — | — | ❌ | ❌ | — |

The Wikipedia importer (`station_ingest/wikipedia`) expands a category and its subcategories, caches each article revision and reads the transmitter tables; it is registered only for Belgium so far (`python -m station_ingest fetch --country BE`). A country configuration with a `streams` object also matches the programmes to the Radio Browser catalogue; Belgium does. The other Wikipedia links are entry points only. [Wikipedia contributors](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

Run `python -m station_ingest fetch --country DE --country CH --country EE` to cache the sources. Build each country separately to write its SQLite file under `.cache/`. Switzerland and Estonia use the PDF dependency from `requirements-pdf.txt`.

- **Austria DAB.** The current RTR directory supplies the lineups, including [MUX I](https://data.rtr.at/api/v2/mux/MUX%20I%20) and [MUX III](https://data.rtr.at/api/v2/mux/MUX%20III%20). The six regional RTR tables supply technical service fields where they match the current lineup. The nationwide entries have no SId or bitrate in the current directory. The frequency register supplies DAB sites, channels and ERP. EId stays empty when absent from the source.
- **Germany.** The consolidated worksheet identifies the FM areas. The importer reads their regional sheets, which the workbook gives precedence. It keeps a single distinct PI with each listed FM frequency and skips rows with multiple distinct PI codes. Source records cite the regional sheet and row. Sites are unspecified. Workbook redistribution terms remain unconfirmed, so derived data stays in the local build.
- **Switzerland.** Licence annex pages give historical values. The register match uses programme, frequency, normalized site name and Swiss grid coordinates within 100 m. Current listings require an unambiguous site match. PI remains unverified against present on-air readings. [BAKOM register reuse metadata](https://opendata.swiss/en/dataset/schweizerische-radio-und-fernsehsender) · [Swiss Copyright Act, Article 5](https://www.fedlex.admin.ch/eli/cc/1993/1798_1798_1798/en)
- **Denmark.** Build imports individual FM frequency assignments. The register identifies licence holders; programme names and UUIDs require a separate source. SLKS ranges are attached only when licence, position, frequency, holder and locality match a reviewed network link. The variable `v` in the SLKS ranges is one hexadecimal digit from 4 to F (confirmed against the SLKS PDF legend, see "Denmark: SLKS series and Wikipedia"). Exact PI stays empty.
- **Estonia.** The supplement records four readings reviewed against the TTJA instrument screenshots. Only the listed programme and frequency pairs are assigned PI. The separate TTJA FM register supplies the transmitter site. [Estonian Public Information Act, § 3¹](https://www.riigiteataja.ee/en/akt/522032022002)


## North America

| Country | Source | PI field or method | Official FM coverage |
| --- | --- | --- | --- |
| United States | [FCC FM public file directory](https://publicfiles.fcc.gov/api/service/fm/facility/getall), [NRSC FM allocations](https://picodes.nrscstandards.org/fs_pi_codes_allocated.html), [RBDS standard](https://www.nrscstandards.org/standards-and-guidelines/documents/standards/IEC-62106-9.asp) | Published `Active PI Code` by FCC facility ID | Partial (FM allocations matched to active FCC public files in the 50 states and DC) |

## South America

TODO

## Asia

TODO

## Africa

TODO

## Oceania

TODO

## Antarctica

TODO

## Identifier counts per implemented source

Offline build of the saved snapshots, 2026-12-30. Unit: programmes, FM transmissions (one row per PI at one frequency and site) and DAB audio services. An FM transmission without a PI cannot be found by the radio; a DAB service without an SId cannot either.

| Country | Programmes | FM transmissions | with PI | Distinct PI | DAB audio services with SId | ECC |
| --- | --- | --- | --- | --- | --- | --- |
| Austria | 123 | 1776 | 1776 (1133 exact, 643 from RTR PI patterns) | 94 | 30 of 80 (29 distinct ECC and SId) | E0 |
| Belgium | 25 programme names | 28 (6 sites) | 11 | 9 | — (5 DAB tables have no SId) | E0 |
| Czechia | 93 | 1409 | 1373 | 151 | — | E2 |
| Denmark | 703 licences | 703 | 0 (5 SLKS PI patterns kept as ranges) | 0 | — | — |
| Estonia | 4 | 4 | 4 | 4 | — | E4 |
| France | 72 | 4768 | 4768 | 34 | — | E1 |
| Germany | 273 | 1405 | 1405 | 244 | — | E0 |
| Hungary | 148 | 376 | 376 | 121 | — | E0 |
| Ireland | 4 | 167 | 167 | 4 | — | E3 |
| Lithuania | 46 | 342 | 342 | 46 | — | E2 |
| United States | 11161 facilities | 11161 | 11161 | 11011 | — | A0 |

Belgium comes from Wikipedia tables only: 17 of its 28 transmissions have no PI because the tables do not list one, and 6 of the 12 cached articles contain no FM number. Programme rows are table labels (25 rows, 23 names); 18 have a Radio Browser candidate. Of the 9 distinct (ECC, PI) pairs, 6 reach the radio file.

Estonia is counted from the build made earlier with the PDF dependency (before the PI-digit check; the four rows start with 2). Finland and Switzerland are not counted: their builds need the optional PDF dependency, which is not installed.

### Austria: RTR PI expressions

The RTR register field `funkst_rds` is described only as "RDS-PI Code". For 323 of the 1456 FM rows it holds a six-character expression such as `A4v3FF` instead of a four-digit code (6 programmes: Kronehit, 88.6, Servus Radio, Radio VM1, Radio VM 1 Wien, Radio Arabella). The importer reads it as two PIs, `A4FF` and `A3FF`: the letter `v` separates two alternatives for the second nibble. RTR does not define this; the reading was cross-checked on four transmitters against the German Wikipedia (Kronehit Mattersburg, Kronehit Aigen-Ulrichsberg, 88.6 Mattersburg, Servus Radio Schwaz), which list the same pairs. Each PI becomes its own FM transmission with `pi_verification` `unverified`, and the source record keeps the raw expression with the note that the PI is derived from the pattern. The shared helper is `station_ingest/pi_patterns.py`; only Austria uses it so far. Denmark's SLKS list has a different four-character shape (`9vE6`); its meaning is not verified and it is not decoded.

### Austria: export numbers

What reaches the radio file (programmes with a stream candidate and an identifier): FM distinct (ECC, PI) 86, FM export rows (ECC, PI, UUID) 164; DAB audio SIds 16, DAB export rows 25; 189 export rows in total. Programme rows resolved by the export: 67 of 123 (61 before the PI pattern rule, with 54 FM codes). The alias "Klassik Radio" now also accepts "Radio Klassik" and "Radio Klassik Stephansdom" (the same station under its former name), so two programme rows share one stream UUID.

### Czechia: findings

The ČTÚ CSV has 994 FM rows. They become 1409 transmissions: 543 plain PIs, 415 slash pairs split into 830 rows, and 36 rows whose PI cell is empty in the source. There are 151 distinct PIs, all starting with 2, and no pattern or wildcard shapes. The 93 programme rows are spellings of the register name, not 93 stations: 38 PIs are used by more than one spelling (for example 2204 under 9 spellings of Evropa 2). Shared-PI carry (guards: every spelling of the PI group shares a brand word, and the spellings with candidates have one candidate set): 12 spellings gained a candidate, programme rows with a candidate 58 to 70 of 93; FM export codes 114 to 120, export rows 169 to 180. Four PI groups were blocked (210E, 243F, 2608, 2311). The carry is off for every other country; AT, DE, HU, LT, FR and IE were rebuilt and did not change.

### Denmark: SLKS series and Wikipedia

The SLKS list "Tildelte FM-RDS PI-koder" (revision 20171219) says: PI codes are in hexadecimal and the variable "v" can take values in the interval [4;F], so Bornholm 2 may use 9455, 9555, .., 9E55 and 9F55. A series such as 9vE6 therefore means the 12 PIs 94E6 to 9FE6. It is a network-level allocation of local radio (282 networks, 241 distinct series; a series may be used by another network by agreement). National networks such as DR are not in the list, and it does not say which of the 12 codes a transmitter uses. The register export has 703 transmissions at 700 sites, none with a PI; the programme rows are licence holders (98 distinct names), not station names.

The German Wikipedia category "Sendeanlage in Dänemark" (depth 1, 11 requests): 9 pages, 6 with FM tables, 32 FM rows, 29 with a PI, 14 distinct PIs (DR, Nova, Radio4 fixed codes; DR P4 regional codes; local codes such as 9619 The Voice and 973F Radio 100). Dry run with the existing fill rules (frequency plus site within 2 km), nothing wired: 31 of 32 Wikipedia rows match exactly one of the 703 transmissions and 28 would receive a PI (4% of 703). Not done: the rule that fills the PI (the current rules do not fill it), the programme names, and Radio Browser matching.

### Estonia: PI sources

The TTJA FM register PDF (2025-07-04) lists about 187 FM rows and no PI. The four PIs come from readings in the TTJA measurement protocol (2026-02-05, PDF pages 11, 27, 29 and 98), so PI covers 4 of about 187 register rows. The English Wikipedia category "Communication towers in Estonia" (7 requests) has 5 pages with no FM table, no frequency and no PI or RDS mention, so it is no longer listed as a source. The Estonian-language Wikipedia was not checked.

### Belgium: stream candidates

Wikipedia is the only source: 28 FM transmissions at 6 sites, 11 with a PI (9 distinct, all starting with 6, ECC E0 verified against ETSI Table 3), 25 programme rows (23 names). Radio Browser matching: 18 of 25 programme rows have a candidate (17 by exact name, 1 by the relaxed tier: Musiq'3). Without a candidate (7 rows): VRT StuBru (catalogue name "Studio Brussel"), Joe FM twice (the catalogue has "Joe" and many JOE variants), La Première and Tipik (two hits each), Vivacité twice (seven regional hits). 6 of the 9 (ECC, PI) pairs reach the radio file. Hand aliases for these rows are proposed but not added.

## ECC verification

Source: ETSI TS 101 756 V2.1.1, page 10, Table 3 (Table 6 on page 12 for the United States), checked on 2026-12-30 against the downloaded PDF. The table lists the DAB country identifier (Country Id) and the ECC. The importers use the first hexadecimal digit of the PI (or of the DAB SId) as that identifier. The PDF does not mention the RDS PI, so "PI nibble equals Country Id" is the RDS convention and is not proven by this document; the RDS standard (IEC 62106) would prove it. In the built databases every PI carries exactly the digit the table lists.

| Country | PI or SId digit | ECC | Status |
| --- | --- | --- | --- |
| Austria | A | E0 | verified against Table 3; FM PIs and DAB SIds |
| Belgium | 6 | E0 | verified against Table 3 |
| Czechia | 2 | E2 | verified |
| Estonia | 2 | E4 | verified in the table; the ECC is written only to PIs starting with 2 (tested with synthetic rows, not built here) |
| Finland | 6 | E1 | verified in the table; the ECC is written only to PIs starting with 6 (tested with synthetic rows, not built here) |
| France | F | E1 | verified in the table; the ECC is written only to PIs starting with F (all 4768 PIs do) |
| Germany | 1 and D | E0 | verified (Table 3 lists both digits) |
| Hungary | B | E0 | verified |
| Ireland | 2 | E3 | verified |
| Lithuania | C | E2 | verified |
| Slovenia | 9 | E4 | verified; corrected from E0 on 2026-12-30; importer not registered yet |
| Switzerland | 4 | E1 | verified in the table; not built here |
| United States | 1 to 9, A, B, D, E | A0 | matches Table 6; US PIs are normally derived from call letters, so A0 is a formal label only (not shown by the PDF) |
| Denmark | none | none | no ECC is derived |
