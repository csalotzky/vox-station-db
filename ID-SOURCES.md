# Station ID sources

Where each country's official sources give the identifiers the radio matches on: the FM RDS PI code, the DAB service identifier (SId) with its ensemble, and the ECC that completes them. The ECC is not published by the registers; it is derived from the country digit of the PI (or taken from the DAB ensemble) with the ETSI TS 101 756 country table.

The numbers below come from offline builds of the saved snapshots of 2026-12-30 with the repository at commit 7b964cd. Denmark is built with the Radio Browser catalogue of 2026-12-30 and the `streams` setting of `DK.json`, which is not committed yet, Switzerland, Finland and Estonia from earlier builds that needed the optional PDF dependency. Units are named in each column header: FM transmissions (one row per PI at one frequency and site), programme rows, DAB audio services.

## Europe

**Full register** covers all FM transmitters in the stated licensing or on-air register. Individual entries may lack PI. **Partial** covers a subset of services. **Unconfirmed** means completeness is unknown. — means no source is listed.

**Wikipedia role.** Wikipedia is wired in every country unless the official list is proven to cover all the information: *primary* (no official list), *fill_rows* (Wikipedia adds the transmitters the official list lacks), *fill_fields* (Wikipedia adds PI and values to the official transmitters it matches exactly). *Not needed* needs a proof written in the cell; a country without a proof is *to wire* until one exists. *Wired* means the code applies the role to a build today: only Belgium (primary) and Denmark (fill_fields). The other roles are decisions, not yet code.

Stream candidates are Radio Browser matches (status candidate or approved); approved is an optional extra proof and is not needed for a candidate to reach the radio file. FM and DAB can share programme rows. ECC is checked against ETSI TS 101 756 Table 3 (see the section below).

| Country | Official sources | Official coverage | Wikipedia | Wikipedia role | FM transmissions | with PI (n, % of transmissions) | Distinct PI | Programmes (rows) | with stream candidate (n of rows) | DAB audio services with SId (n of audio services) | ECC verified in ETSI TS 101 756 Table 3 | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Albania | — | — | — | — | — | — | — | — | — | — | — | not started |
| Andorra | — | — | — | — | — | — | — | — | — | — | — | not started |
| Armenia | — | — | — | — | — | — | — | — | — | — | — | not started |
| Austria | [RTR frequency register API](https://data.rtr.at/api/v1/tables/MedienFrequenzbuch.json), [field reference](https://www.rtr.at/rtr/service/opendata/beschreibungen/RTR_Open_Data_Beschreibung_MedienFrequenzbuch.pdf) · `Analoger Hörfunk`, FM band, `funkst_rds`, [RTR DAB multiplex directory](https://www.rtr.at/medien/service/verzeichnisse/mux/MUX.de.html) | FM: full register (public and private); DAB: 8 multiplexes, partial SId and bitrate coverage | — | not needed (proven): the register lists every transmitter with PI (pattern rule), maximum power and polarization | 1776 | 1776 (100%) | 94 | 123 | 85 of 123 | 30 of 80 | yes, E0 | FM done. DAB partial: 30 of 80 audio services have an SId |
| Azerbaijan | — | — | — | — | — | — | — | — | — | — | — | not started |
| Belarus | — | — | — | — | — | — | — | — | — | — | — | not started |
| Belgium | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Belgien>), the only source (role primary) | primary (wired, done) | 28 | 11 (39%) | 9 | 25 | 18 of 25 | — (not imported) | yes, E0 | Partial: 17 of 28 transmissions without PI (the tables list none), 7 of 25 programmes without candidate, DAB tables carry no SId |
| Bosnia and Herzegovina | — | — | — | — | — | — | — | — | — | — | — | not started |
| Bulgaria | — | — | — | — | — | — | — | — | — | — | — | not started |
| Croatia | — | — | — | — | — | — | — | — | — | — | — | not started |
| Cyprus | — | — | — | — | — | — | — | — | — | — | — | not started |
| Czechia | [ČTÚ radio transmitters catalogue](https://data.ctu.gov.cz/dataset/rozhlasove-vysilace/resource/1a58715c-6968-4226-84c9-8fad635fe99e), [CSV export](https://data.ctu.gov.cz/sites/default/files/imports/import_rozhlas/prehled_rozhlasovych_kmitoctu.csv), [extended dataset](https://data.ctu.gov.cz/dataset/vyzarovaci-diagramy-anten-vydanych-individualnich-opravneni-rozhlasovych-televiznich) · `FM Final Lic`, `PI KÓD RDS` | Full register (licensed FM transmitters) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Tschechien>) | to wire: fill_fields (official list claims to be complete, not proven) | 1409 | 1373 (97%) | 151 | 93 | 70 of 93 | — (not imported) | yes, E2 | FM done. 36 of 1409 transmissions without PI, 23 of 93 programmes without candidate, no DAB SId in the source |
| Denmark | [Frequency Register CSV export](https://datavejviser-indtastning.digst.govcloud.dk/dataset/94ba68aa-6ef4-4d53-ae03-928b15f55e42/resource/865da92d-7727-499e-ab58-760ed2c09970), [SLKS PI ranges](https://slks.dk/fileadmin/user_upload/0_SLKS/Dokumenter/Medier/Radio/2017/kommerciel_radio/Udbud_af_kommerciel_lokalradio/Lister/PIkoder20171219.pdf), [reviewed network links](sources/dk-slks-links.json) | Local and nationwide frequency licences; partial PI range coverage | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_D%C3%A4nemark>) | fill_fields (wired, commit 9eb8fff) with Radio Browser matching and shared-PI carry | 703 | 28 (4%) | 13 | 694 | 17 of 694 | — (not imported) | yes, E1 | Partial: PI for 28 of 703 transmissions; 672 programmes still carry the licence holder and have no candidate; 5 of the 22 named programmes have none (DR P4 Süd, DR P4 Ostjütland, Radio 100, Radio Update / Kanal Gladsaxe, Radio24syv) |
| Estonia | [TTJA FM register](https://ttja.ee/sites/default/files/documents/2025-07/FMraadio_2025.07.04.pdf), [TTJA measurements](https://ttja.ee/sites/default/files/documents/2026-08/Lisa%204-%20MENETLUSTOIMINGU%20PROTOKOLL%20Paldiski-Pakri%20FM-DAB%20ringh%C3%A4%C3%A4ling%20m%C3%B5%C3%B5tmised%2005.02.26.pdf) · [reviewed observations](sources/ee-ttja-measurements.csv) | Partial (four observed PI and frequency pairs) | — | not needed (proven useless): the 5 pages of the en category carry no PI and no FM table (7 requests) | 4 | 4 (100%) | 4 | 4 | 3 of 4 | — (not imported) | yes, E4 | Partial: PI for 4 of about 187 register rows, no other PI source found |
| Finland | [Digita Yle FM PI and PS codes (PDF)](https://www.digita.fi/app/uploads/2025/01/Yleisradion-radiokanavien-kayttamat-PI-ja-PS-koodit.pdf) | Partial (Yle public-service FM only) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Finnland>) | fill_rows: fetched (all 4 pages), built offline on the earlier Digita build; uncommitted | 252 (227 official + 25 added) | 252 (100%) | 43 (24 official, +19) | 54 (29 official, +25) | 23 of 29 official; not rerun with the added programmes | — (not imported) | yes, E1 | Wikipedia part: 25 rows with PI at 3 sites, none matched an official row, all 25 added, 13 listed for review; uncommitted
| France | [Arcom FM transmitter lists](https://www.arcom.fr/radio-et-audio-numerique/radio-fm-dab/radios), [CSA RDS allocations](https://www.legifrance.gouv.fr/jorf/article_jo/JORFARTI000018681709), [Arcom ici allocations](https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000050853640), [JORF XML downloads](https://www.data.gouv.fr/datasets/jorf-les-donnees-de-ledition-lois-et-decrets-du-journal-officiel) | Partial (national services, the ici network and selected local allocations) | [fr category](<https://fr.wikipedia.org/wiki/Cat%C3%A9gorie:%C3%89metteur_de_radiofr%C3%A9quences_en_France>) | fill_rows: fetched (131 of 142 pages), proven useless for PI: 611 FM rows, none with PI (only RDS PS) | 4768 | 4768 (100%) | 34 | 72 | 63 of 72 | — (not imported) | yes, E1 | Partial: national services and the ici network, PI unverified (4767 of 4768); Wikipedia adds nothing under the fill_rows rule (rows without PI never match or add)
| Germany | [Public Value Audio](https://www.die-medienanstalten.de/aufgaben/vielfaltssicherung/public-value/) · [V3 workbook](https://www.die-medienanstalten.de/fileadmin/user_upload/die_medienanstalten/Aufgaben/Vielfaltssicherung/Public_Value/Listungen_2026/Gesamtdokument_Public_Value_Audio_V3.xlsx), 27 November 2026 | Partial (listed Public Value FM services with unambiguous PI and frequency rows) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Deutschland>) | fill_rows: built offline on 223 of 380 pages (repository code, not committed); 157 pages not fetched | 1650 (1405 official + 245 added) | 1650 (100%) | 324 (244 official, +80) | 397 (273 official, +124) | 220 of 273 official; not rerun with the added programmes | — (not imported) | yes, E0 | Wikipedia part: 258 official transmissions enriched (site, power, polarization), 245 added, 250 listed for review; uncommitted
| Greece | none found (EETT keeps a national radio frequency register, its public pages offer no export) | — (no source) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Turm_in_Griechenland>) | to wire: primary (Wikipedia has frequency and station name only, no PI, no location column) | — | — | — | — | — | — | — | Researched 2026-12-30: no Greek FM transmitter source with PI found; de Wikipedia fetched: nothing usable (see Greece section) |
| Hungary | NMHH FM transmitter HTML tables with PI codes · [national public service](https://nmhh.hu/cikk/185578/URHFM_radioallomasok__orszagos_kozszolgalati_halozatok), [national commercial](https://nmhh.hu/cikk/196119/URHFM_radioallomasok__orszagos_kereskedelmi_halozat), [regional](https://nmhh.hu/cikk/185577/URHFM_radioallomasok__korzeti), [local](https://nmhh.hu/cikk/183544/URHFM_radioallomasok__helyi), [small community](https://nmhh.hu/cikk/185576/URHFM_radioallomasok__kiskozossegi) | Full register across the five lists (each covers the category named in its link) | [hu category](<https://hu.wikipedia.org/wiki/Kateg%C3%B3ria:Magyarorsz%C3%A1g_ad%C3%B3tornyai>) | to wire: fill_fields (official list claims to be complete, not proven) | 376 | 376 (100%) | 121 | 148 | 113 of 148 | — (not imported) | yes, E0 | FM done: every PI verified. No DAB |
| Iceland | none found (web search, no page read: the regulator Fjarskiptastofa publishes a table of frequency authorisations, nothing on FM transmitters) | — (no source) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Turm_in_Island>), [en category](<https://en.wikipedia.org/wiki/Category:Towers_in_Iceland>) | fetched: no FM table, no PI (26 pages), so nothing to wire | — | — | — | — | — | — | — | Researched 2026-12-30: no source with PI found |
| Ireland | [ComReg Radio Broadcast Technical Parameters (XLSX)](https://www.comreg.ie/media/2023/09/Broadcast-Technical-Parameters.xlsx) · RTÉ Band II, `RDS Hex:Title` | Partial (RTÉ public-service FM only) | [en category](<https://en.wikipedia.org/wiki/Category:Transmitter_sites_in_Ireland>) | fill_rows: fetched (all 18 pages), proven useless for PI: 89 FM rows, none with PI | 167 | 167 (100%) | 4 | 4 | 4 of 4 | — (not imported) | yes, E3 | Partial: RTÉ public-service only; Wikipedia adds nothing under the fill_rows rule (rows without PI never match or add)
| Italy | none in the repo (not searched) | — (no source) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Italien>) (27 pages fetched), [it category](<https://it.wikipedia.org/wiki/Categoria:Torri_di_trasmissione_d%27Italia>) | primary: fetched and built offline (configuration IT.json, not registered as a country importer yet) | 244 | 190 (78%) | 74 | 110 (not matched to streams yet) | not run | none (DAB tables rejected: no SId) | E0, verified in Table 3; Austrian and Swiss PIs get their own ECC | Built offline 2026-12-30, not committed; see Italy section |
| Kazakhstan | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Kasachstan>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Kosovo | — | — | — | — | — | — | — | — | — | — | — | not started |
| Latvia | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Turm_in_Lettland>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Liechtenstein | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Liechtenstein>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Lithuania | [RRT FM frequency register](https://rrt.lt/veiklos-sritys/elektroniniai-rysiai/radijo-spektras/radijas-ir-televizija) · `RDS PI kodas` | Full register (planned and assigned FM frequencies) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Litauen>) | to wire: fill_fields (official list claims to be complete, not proven) | 342 | 342 (100%) | 46 | 46 | 39 of 46 | — (not imported) | yes, E2 | FM done. No DAB |
| Luxembourg | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Luxemburg>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Malta | — | — | [en category](<https://en.wikipedia.org/wiki/Category:Towers_in_Malta>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Moldova | — | — | [en category](<https://en.wikipedia.org/wiki/Category:Transmitter_sites_in_Moldova>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Monaco | — | — | — | — | — | — | — | — | — | — | — | not started |
| Montenegro | — | — | — | — | — | — | — | — | — | — | — | not started |
| Netherlands | none in the repo (not searched) | — (no source) | [nl list of masts](<https://nl.wikipedia.org/wiki/Lijst_van_omroepzendmasten_in_Nederland>), [de Fernsehturm Roermond](<https://de.wikipedia.org/wiki/Fernsehturm_Roermond>), [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_den_Niederlanden>) | to wire: primary (no official source yet); the list has frequency, name and coordinates but no PI, the Roermond page has PI | — | — | — | — | — | — | — | Two pages looked at 2026-12-30, see Netherlands section |
| North Macedonia | — | — | — | — | — | — | — | — | — | — | — | not started |
| Norway | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Norwegen>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Poland | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Polen>) · [pl category](<https://pl.wikipedia.org/wiki/Kategoria:Radiowe_centra_nadawcze_w_Polsce>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Portugal | — | — | — | — | — | — | — | — | — | — | — | not started |
| Romania | — | — | [en category](<https://en.wikipedia.org/wiki/Category:Transmitter_sites_in_Romania>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Russia | [Russian Radio Academy FM PI registration database](https://radiords.ru/poisk-pi/) | Unconfirmed (registered PI codes) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Russland>) · [ru category](<https://ru.wikipedia.org/wiki/%D0%9A%D0%B0%D1%82%D0%B5%D0%B3%D0%BE%D1%80%D0%B8%D1%8F:%D0%A2%D0%B5%D0%BB%D0%B5%D0%B1%D0%B0%D1%88%D0%BD%D0%B8_%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D0%B8>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| San Marino | — | — | — | — | — | — | — | — | — | — | — | not started |
| Serbia | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Turm_in_Serbien>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Slovakia | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_der_Slowakei>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Slovenia | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Slowenien>), configured (`sources/wikipedia/countries/SI.json`) but not registered in the command line | primary (configured in sources/wikipedia/countries/SI.json, not registered) | — | — | — | — | — | — | — | not started |
| Spain | — | — | [es category](<https://es.wikipedia.org/wiki/Categor%C3%ADa:Torres_de_comunicaciones_de_Espa%C3%B1a>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Sweden | Teracom FM RDS codes · [original PDF URL](https://www.teracom.se/globalassets/rds-koder-i-det-svenska-fm-natet2.pdf) (404) | Unconfirmed (linked PDF unavailable) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Schweden>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Switzerland | [BAKOM licence annexes by date and programme](sources/ch-bakom.json), [current transmitter register](https://data.geo.admin.ch/ch.bakom.radio-fernsehsender/radio-fernsehsender/radio-fernsehsender_2056_en.json), [broadcaster directory](https://www.bakom.admin.ch/de/informationen-ueber-radio-und-fernsehveranstalter) | Partial (licence sites matched to current FM entries) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_der_Schweiz>) | fill_rows: fetched (all 59 pages), built offline on the earlier BAKOM build; uncommitted | 220 (111 official + 109 added) | 220 (100%) | 52 (13 official, +39) | 55 (12 official, +43) | 10 of 12 official; not rerun with the added programmes | — (not imported) | yes, E1 | Wikipedia part: 4 official transmissions enriched (power), 109 added, 39 listed for review; uncommitted
| Türkiye | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_der_T%C3%BCrkei>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Ukraine | — | — | [en category](<https://en.wikipedia.org/wiki/Category:Radio_masts_and_towers_in_Ukraine>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| United Kingdom | [Ofcom TxParams VHF CSV](https://www.ofcom.org.uk/tv-radio-and-on-demand/coverage-and-transmitters/radio-tech-parameters) · PI code, switched PI | Full register (on-air FM transmitters) | [en category](<https://en.wikipedia.org/wiki/Category:Transmitter_sites_in_the_United_Kingdom>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Vatican City | — | — | — | — | — | — | — | — | — | — | — | not started |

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

## Notes on the counts above

Details per country follow. The numbers are in the country table.

Belgium comes from Wikipedia tables only: 17 of its 28 transmissions have no PI because the tables do not list one, and 6 of the 12 cached articles contain no FM number. Programme rows are table labels (25 rows, 23 names); 18 have a Radio Browser candidate. Of the 9 distinct (ECC, PI) pairs, 6 reach the radio file.

Estonia, Finland and Switzerland are counted from builds made earlier with the PDF dependency (before the PI-digit check; their PIs start with 2, 6 and 4). They cannot be rebuilt offline until that dependency is installed, which needs a separate OK.

## Wikipedia wiring plan

Fetched on 2026-12-30: Denmark, Belgium, Estonia, Germany (223 of 380 pages), France (131 of 142), Finland (4), Switzerland (59), Ireland (18), Greece, Iceland, Italy (all 27), the two Dutch pages; the rows below that are not in this list have not been fetched. Request counts for the first rows are in the section "Germany, France, Finland, Switzerland, Ireland: fetch and offline fill". Request counts are unknown until a category is listed; the two runs so far needed about the number of pages plus 2 (Denmark 9 pages, 11 requests; Estonia 5 pages, 7 requests), at 2 seconds between requests. One approval would cover the whole list. A language without a dictionary in `sources/wikipedia/languages` (only de, en, fr and nl exist) needs one before its pages can be parsed. Order by expected gain: first the countries whose official list is partial (new transmitters and programmes), then those with a claimed-complete list (only missing values), then the countries without an official source.

| Order | Country | Role to wire | Category (language wiki) | Language dictionary | Expected requests |
| --- | --- | --- | --- | --- | --- |
| 1 | Germany | fill_rows | de: Kategorie:Sendeanlage in Deutschland | exists | unknown |
| 2 | France | fill_rows | fr: Catégorie:Émetteur de radiofréquences en France | exists | unknown |
| 3 | Finland | fill_rows | de: Kategorie:Sendeanlage in Finnland | exists | unknown |
| 4 | Switzerland | fill_rows | de: Kategorie:Sendeanlage in der Schweiz | exists | unknown |
| 5 | Ireland | fill_rows | en: Category:Transmitter sites in Ireland | exists | unknown |
| 6 | Hungary | fill_fields | hu: Kategória:Magyarország adótornyai | missing | unknown |
| 7 | Czechia | fill_fields | de: Kategorie:Sendeanlage in Tschechien | exists | unknown |
| 8 | Lithuania | fill_fields | de: Kategorie:Sendeanlage in Litauen | exists | unknown |
| 9 | Greece | primary | de: Kategorie:Turm in Griechenland | exists | unknown |
| 10 | Iceland | primary | en: Category:Towers in Iceland | exists | unknown |
| 11 | Italy | primary | it: Categoria:Torri di trasmissione d'Italia | missing | unknown |
| 12 | Kazakhstan | primary | de: Kategorie:Sendeanlage in Kasachstan | exists | unknown |
| 13 | Latvia | primary | de: Kategorie:Turm in Lettland | exists | unknown |
| 14 | Liechtenstein | primary | de: Kategorie:Sendeanlage in Liechtenstein | exists | unknown |
| 15 | Luxembourg | primary | de: Kategorie:Sendeanlage in Luxemburg | exists | unknown |
| 16 | Malta | primary | en: Category:Towers in Malta | exists | unknown |
| 17 | Moldova | primary | en: Category:Transmitter sites in Moldova | exists | unknown |
| 18 | Netherlands | primary | de: Kategorie:Sendeanlage in den Niederlanden | exists | unknown |
| 19 | Norway | primary | de: Kategorie:Sendeanlage in Norwegen | exists | unknown |
| 20 | Poland | primary | de: Kategorie:Sendeanlage in Polen | exists | unknown |
| 20 | Poland | primary | pl: Kategoria:Radiowe centra nadawcze w Polsce | missing | unknown |
| 21 | Romania | primary | en: Category:Transmitter sites in Romania | exists | unknown |
| 22 | Russia | primary | de: Kategorie:Sendeanlage in Russland | exists | unknown |
| 22 | Russia | primary | ru: Категория:Телебашни России | missing | unknown |
| 23 | Serbia | primary | de: Kategorie:Turm in Serbien | exists | unknown |
| 24 | Slovakia | primary | de: Kategorie:Sendeanlage in der Slowakei | exists | unknown |
| 25 | Slovenia | primary | de: Kategorie:Sendeanlage in Slowenien | exists | unknown |
| 26 | Spain | primary | es: Categoría:Torres de comunicaciones de España | missing | unknown |
| 27 | Sweden | primary | de: Kategorie:Sendeanlage in Schweden | exists | unknown |
| 28 | Türkiye | primary | de: Kategorie:Sendeanlage in der Türkei | exists | unknown |
| 29 | Ukraine | primary | en: Category:Radio masts and towers in Ukraine | exists | unknown |
| 30 | United Kingdom | primary | en: Category:Transmitter sites in the United Kingdom | exists | unknown |

Italy: the owner found one German article, [Sendeanlage Monte Serra](https://de.wikipedia.org/wiki/Sendeanlage_Monte_Serra), so Italy can start from the German wiki (the Italian dictionary is missing); the owner also found [Sender Gossensass](https://de.wikipedia.org/wiki/Sender_Gossensass), an Italian site that broadcasts Austrian programmes: such rows carry Austrian PIs (nibble A, ECC E0) on Italian ground, so they belong to the Austrian programmes but to an Italian site; how to store them is open. Both pages were fetched on 2026-12-30, see the Italy section. Denmark and Belgium are already fetched. Austria and Estonia need none (see the table). Several categories have subcategories per region (Germany by state); the depth is chosen when the country configuration is written, after one cheap listing request.

### Cross-border transmitters

Facts from the offline builds, unit FM transmissions: the Austrian register lists 1776 transmissions and every PI starts with A (94 distinct); it has no Swiss (nibble 4) and no German (nibble 1 or D) programme. The Bregenz sites (Bregenz 1 Pfänder, Bregenz 2 Lauterach, Bregenz 3 Gebhardsberg, Au Bregenzerwald, 16 transmissions) carry only Austrian programmes in the register, so Swiss and German programmes broadcast from Bregenz are not in our data (the owner's remark; where they are listed is not checked). The 31 Austrian articles cached from de.wikipedia have FM tables on 7 pages (34 FM rows); 6 rows carry a German PI (nibble D): Bayern 1 (D411 and D311), Bayern 2, Bayern 3, BR-Klassik and BR24 on the page Sender Inntal (article coordinates 47.63 N, 12.24 E near the German-Austrian border; which country the site is in was not checked); none carries a Swiss PI, and no cached article is about a Bregenz site. In the Austrian build all 1776 transmissions have a PI starting with A and no programme name looks foreign (the only names matching ENERGY or Antenne are Austrian stations), so foreign programmes broadcast from Bregenz are not in our data. The register also has no Gossensass site (South Tyrol, Italy). Sender Gossensass (fetched 2026-12-30) has 7 FM rows: 4 with Italian PIs (5201, 5202, 5203, 5404) and 3 with Austrian PIs (A201, A203, AA0A), so the site is Italian and broadcasts Austrian programmes too. Rule (implemented for the Wikipedia importer, tested): a row's ECC follows the country of its PI. A PI whose first digit is the site country's digit gets the site country's ECC; any other digit is looked up in a short list of neighbouring countries in the country configuration (`neighbours`: country, digit, ECC, ETSI source), and that country's ECC is taken; a digit in no list gets no ECC and is counted in the report as `no_ecc_for_pi_digit_X`, nothing is guessed. Italy lists Austria (A, E0), Switzerland (4, E1), France (F, E1) and Slovenia (9, E4); for Gossensass the Italian 5xxx PIs and the Austrian A201, A203, AA0A all get E0, so there is no conflict there. Not yet done for Austria's own configuration (a Swiss, German or Italian PI on an Austrian site would need its neighbour list when Austria's Wikipedia pages are wired; Austria is built from the register, which has no such rows).

### Decided: fill_rows without site coordinates (Germany, France, Finland, Switzerland, Ireland)

Decided by the owner on 2026-12-30 and implemented (`fill.py`, `combine.py`, tests; no country uses it yet). The official lists of these countries have no site coordinates (Germany: no site at all), so the Denmark match (same frequency, site within 2 km) cannot work. Rule for the role fill_rows: a Wikipedia FM row with an exact PI matches an official transmission only when the frequency and the PI are both equal and exactly one official transmission has them. A match enriches the official row (site, coordinates, power, polarization where empty; nothing official is overwritten, programme names are kept). Several matches: listed, nothing changes. No official row with that frequency and PI: the Wikipedia row is added as a new transmission (`unverified`, with its own programme, site and article-revision sources, ids prefixed with the country code and `w`); if an official row has the same frequency with another PI or none, the row is added and the pair is listed for review. A Wikipedia row without a PI never matches and never adds a row (without a PI the radio cannot use it). Risk: a PI shared by several transmitters on one frequency gives several matches and is then only listed; a new row gets its own programme row even if an official programme has the same name.

### Austria: RTR PI expressions

The RTR register field `funkst_rds` is described only as "RDS-PI Code". For 323 of the 1456 FM rows it holds a six-character expression such as `A4v3FF` instead of a four-digit code (6 programmes: Kronehit, 88.6, Servus Radio, Radio VM1, Radio VM 1 Wien, Radio Arabella). The importer reads it as two PIs, `A4FF` and `A3FF`: the letter `v` separates two alternatives for the second nibble. RTR does not define this; the reading was cross-checked on four transmitters against the German Wikipedia (Kronehit Mattersburg, Kronehit Aigen-Ulrichsberg, 88.6 Mattersburg, Servus Radio Schwaz), which list the same pairs. Each PI becomes its own FM transmission with `pi_verification` `unverified`, and the source record keeps the raw expression with the note that the PI is derived from the pattern. The shared helper is `station_ingest/pi_patterns.py`; only Austria uses it so far. Denmark's SLKS list has a different four-character shape (`9vE6`); its meaning is not verified and it is not decoded.

### Austria: export numbers

What reaches the radio file (programmes with a stream candidate and an identifier): FM distinct (ECC, PI) 86, FM export rows (ECC, PI, UUID) 164; DAB audio SIds 16, DAB export rows 25; 189 export rows in total. Programme rows resolved by the export: 67 of 123 (61 before the PI pattern rule, with 54 FM codes). The alias "Klassik Radio" now also accepts "Radio Klassik" and "Radio Klassik Stephansdom" (the same station under its former name), so two programme rows share one stream UUID.

### Czechia: findings

The ČTÚ CSV has 994 FM rows. They become 1409 transmissions: 543 plain PIs, 415 slash pairs split into 830 rows, and 36 rows whose PI cell is empty in the source. There are 151 distinct PIs, all starting with 2, and no pattern or wildcard shapes. The 93 programme rows are spellings of the register name, not 93 stations: 38 PIs are used by more than one spelling (for example 2204 under 9 spellings of Evropa 2). Shared-PI carry (guards: every spelling of the PI group shares a brand word, and the spellings with candidates have one candidate set): 12 spellings gained a candidate, programme rows with a candidate 58 to 70 of 93; FM export codes 114 to 120, export rows 169 to 180. Four PI groups were blocked (210E, 243F, 2608, 2311). The carry is off for every other country; AT, DE, HU, LT, FR and IE were rebuilt and did not change.

### Denmark: SLKS series and Wikipedia

The SLKS list "Tildelte FM-RDS PI-koder" (revision 20171219) says: PI codes are in hexadecimal and the variable "v" can take values in the interval [4;F], so Bornholm 2 may use 9455, 9555, .., 9E55 and 9F55. A series such as 9vE6 therefore means the 12 PIs 94E6 to 9FE6. It is a network-level allocation of local radio (282 networks, 241 distinct series; a series may be used by another network by agreement). National networks such as DR are not in the list, and it does not say which of the 12 codes a transmitter uses. The register export has 703 transmissions at 700 sites, none with a PI; the programme rows are licence holders (98 distinct names), not station names.

The German Wikipedia category "Sendeanlage in Dänemark" (depth 1, 11 requests): 9 pages, 6 with FM tables, 32 FM rows, 29 with a PI, 14 distinct PIs (DR, Nova, Radio4 fixed codes; DR P4 regional codes; local codes such as 9619 The Voice and 973F Radio 100). The role is `fill_fields` and it is wired (uncommitted): a Wikipedia row that matches exactly one of the 703 transmissions (same frequency, site within 2 km) gives it the PI with ECC E1 (`unverified`, the article revision as source), `erp_w` and `polarization` where the register lacks them, and the station name as programme name. Result of the offline build: 31 of 703 transmissions matched (31 of 32 rows; Pop FM 100.0 MHz Gladsaxe has no official transmission), PI 0 to 28 (4%), 13 distinct PIs, 22 programmes named from Wikipedia (694 programme rows: 672 still carry the licence holder), 2 antenna heights differ from the register (reported, not applied). 5 of the 13 PIs fit an SLKS series (9619, 961C, 9624, 972A, 973F); the other 8 (DR and Nova codes) are in no local-radio series. Radio Browser (296 Danish stations, fetched once on 2026-12-30), unit programme rows of 694: 17 have a candidate (16 by exact name, 1 by shared-PI carry: "Nova fm" from "NOVA"), all of them among the 22 named programmes; the relaxed name tier added nothing and is not used; the carry blocked one group (PI 9204: Radio4, Radio 4, Radio24syv). Export: 9 distinct (ECC, PI) codes, 18 rows with their stream UUIDs. The 5 named programmes without a candidate: DR P4 Süd and DR P4 Ostjütland (the catalogue has "DR P4 Syd" and "DR P4 Østjylland", the German region names do not match), Radio 100 (catalogue: "Radio 100 - Premium"), Radio Update / Kanal Gladsaxe (no catalogue entry), Radio24syv (no catalogue entry). Hand aliases for the first three are proposed, not added. Not done: names of the other 672 programmes (they are licence holders and are not sent to matching), a cross-check of the Wikipedia PIs against a second source. The station spelling variants "Nova fm"/"NOVA" and "Radio 4"/"Radio4" are separate programme rows.

### Estonia: PI sources

The TTJA FM register PDF (2025-07-04) lists about 187 FM rows and no PI. The four PIs come from readings in the TTJA measurement protocol (2026-02-05, PDF pages 11, 27, 29 and 98), so PI covers 4 of about 187 register rows. The English Wikipedia category "Communication towers in Estonia" (7 requests) has 5 pages with no FM table, no frequency and no PI or RDS mention, so it is no longer listed as a source. The Estonian-language Wikipedia was not checked.

### Italy: fetched and built offline

Fetched 2026-12-30: the two articles the owner named, then the whole German category Sendeanlage in Italien (27 pages, 25 downloaded and 2 already cached, 32 requests for the second round including the listing). Unit: FM transmissions. Pages: 16 parsed, 11 skipped (no number in the FM band: Albeins, Eisacktal, Grödnerjoch, ICV, Pizzo Groppera, Portofino, Santa Palomba, Franzensfeste, Meransen, Toblach, Welsberg), 14 with FM rows. Tables: 16 FM tables accepted, 1 FM table rejected (Monte Cavo, columns MHz, Sendername, kW/ERP, no PI), 10 DAB tables rejected (no SId), 11 TV tables. Three tables title the frequency column "Kanal (MHz)" (Monte Serra, Monte Venda, San Silvestro); the unit is dropped from headers, so it reads as the ignored word Kanal (a TV channel number elsewhere) and a dictionary entry would collide with it; the three tables are mapped in `sources/wikipedia/countries/IT.json` by overrides. Result of the offline build (`.cache/it-wiki.sqlite`): 244 transmissions at 14 sites, 190 with PI (54 without), 74 distinct PIs, 110 programmes (spelling variants such as Hitradio Ö3, RAS Hitradio Ö3 and Ö3 are separate programmes; not merged), by PI digit: 168 Italian (5, ECC E0), 21 Austrian (A, ECC E0), 1 Swiss (43A1, RAS Radio Rumantsch at Obervinschgau, ECC E1); no PI is left without ECC. Cross-border: the 21 Austrian-PI transmissions are at 7 South Tyrol sites (Brenner, Flans, Gossensass, Mut, Obervinschgau, Plose, Penegal), with 4 distinct PIs (A201, A203, AA0A, A3DD); all 4 PIs are in the Austrian register build too, but none of these 7 sites is in the Austrian register, so these 21 transmissions are missing there. One PI value was not read as a code (flag pi_not_a_code, not looked at). Fixed on the way: two programme spellings with the same slug ("Rai Radio 1" in Lombardei and "Rai Radio 1 (Lombardei)") produced the same programme id and stopped the build; ids now get a number (tested). Not done: registering Italy in the country list and the pipeline, Radio Browser matching (no catalogue snapshot, no stream settings), a check of the Italian-language Wikipedia, any official Italian source (none in the repo, none searched). ECC: Italy PI digit 5, ECC E0, Country Id 5 (Table 3 text "Italy I E0 5").

### Netherlands: first look at the two pages

Fetched 2026-12-30, 2 requests (one per page), unit FM rows. de Fernsehturm Roermond: one FM table accepted, 8 rows, 5 with PI, 5 distinct: NPO Radio 1 8201, NPO Radio 2 8202, NPO 3FM 8203, NPO Radio 4 8204, L1 Radio 851D at 88.2 to 104.8 MHz; Qmusic Limburg, Skyradio and Radio538 have no PI. ECC: Netherlands PI digit 8, ECC E3, Country Id 8 (Table 3 text: "Netherlands HOL E3 8"). nl Lijst van omroepzendmasten in Nederland: 12 tables (one per province), 779 data rows by my row count (including continuation rows), columns Gemeente, Locatie, Frequenties, Coördinaten; each row has one frequency, one programme name and coordinates (for example 107.7 Maasland Radio, 51.28 N 6.04 E); the text has no RDS or PI at all, so the list gives no PI. The committed parser rejected all 12 tables with reason unrecognised_columns (the header Frequenties appears twice); an nl dictionary entry would be needed (not added). The Locatie column links 654 distinct pages, but these are mostly generic words and places (Buismast, Beesel), so the number of per-mast articles is not known from the links and none was fetched. No official Dutch source is in the repo and none was searched. So Netherlands PIs would come from per-site articles like Roermond, the list would add frequencies, names and coordinates.

### Germany, France, Finland, Switzerland, Ireland: fetch and offline fill

Fetched 2026-12-30 with the approved limits (2 seconds apart, maxlag 5, cached): Germany 380 pages in the category, 300 requests in two rounds, 223 pages downloaded, 157 not fetched; France 142 pages, 131 downloaded, 11 not fetched, 150 requests; Finland 4 pages, 7 requests; Switzerland 59 pages, 69 requests; Ireland 18 pages, 23 requests. Unit: FM rows. Parsed with the committed parser (fill_rows rule, frequency and exact PI):

| Country | Pages parsed | Pages with FM rows | Wikipedia FM rows | with PI | distinct PI | official rows enriched | rows added | listed for review |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Germany | 223 | 117 | 578 | 526 | 159 | 258 | 245 | 250 |
| France | 131 | 75 | 611 | 0 | 0 | 0 | 0 | 0 |
| Finland | 4 | 3 | 25 | 25 | 19 | 0 | 25 | 13 |
| Switzerland | 59 | 24 | 128 | 113 | 44 | 4 | 109 | 39 |
| Ireland | 18 | 13 | 89 | 0 | 0 | 0 | 0 | 0 |

The fill was run on copies of the earlier official builds (`.cache/<cc>-wiki-fill.sqlite`), because the Finnish and Swiss official data need the PDF reader that is not installed (nothing was installed); Germany, France and Ireland could have been rebuilt from their snapshots, but the same copy method was used for all five. Results: Germany 1405 to 1650 transmissions (distinct PI 244 to 324, programmes 273 to 397, sites 0 to 101, power filled for 256 and polarization for 253 transmissions); Finland 227 to 252 (distinct PI 24 to 43, programmes 29 to 54); Switzerland 111 to 220 (distinct PI 13 to 52, programmes 12 to 55). France and Ireland: the pages list frequency, station and RDS PS but no PI, so under the decided rule nothing matches and nothing is added; the Wikipedia role for these two is proven useless for PI (the fetch is the proof, 611 and 89 rows). The "listed for review" rows are transmissions whose frequency is in the official list with another PI or none; because the official lists have no site, the match is by frequency and PI only, so some of these are the same frequency at another site. Radio Browser matching was not rerun, so the stream candidate counts in the table are the old official-only numbers. Not done: the Germany pages not fetched (157), registering these importers in the build chain end to end (the importer code is wired but only exercised in unit tests and in this offline fill), a rebuild of Germany, France and Ireland from their snapshots.

### Greece and Iceland: Wikipedia fetched

Greece (de, 2026-12-30, 28 requests): Kategorie:Turm in Griechenland lists 19 pages, Kategorie:Sendeanlage in Griechenland 0 pages, the English Category:Radio masts and towers in Greece 0 pages. The 19 pages are lighthouses, towers and ERA-1 Sender and OTE-Fernsehturm; none has a table with a number in the FM band, no page mentions RDS or PI, so 0 FM rows. Iceland (36 requests): de Kategorie:Sendeanlage in Island 0 pages, de Kategorie:Turm in Island 7, en Category:Towers in Iceland 19, 26 pages in all (lighthouses, longwave masts at Eiðar and Hellissandur, buildings); 0 FM rows, no mention of RDS or PI. Iceland ECC E2, Country Id A (Table 3 text: "Iceland ISL E2 A"). Official source for Iceland: two web searches, no page read; they found frequency authorisation tables for mobile networks and RÚV network sizes (Rás 2 about 90 FM transmitters according to English Wikipedia summaries, which conflict between articles), no transmitter list. Not looked at: Icelandic Wikipedia, RÚV's own site.

### Greece: source search

Searched on 2026-12-30 (three web searches, two pages read, one page refused with HTTP 403): no public Greek FM transmitter list with PI or RDS found. The regulator EETT keeps a national radio frequency register and takes applications through its spectrum management system (the mitos.gov.gr procedure page, CC BY-SA, describes the procedure and links no data); its public gov.gr page `https://www.gov.gr/en/org/eett/telepikoinonies/sustema-diakheirises-phasmatos` could not be read (HTTP 403 Forbidden for the fetch tool of the helper agent, not retried; whether a browser can read it is unknown). The English Wikipedia "List of radio stations in Greece" has frequency and station name per city (about 500 FM rows by the summary, not counted), no PI column and no location column, and says official power data is not published. The ECC is E1, Country Id 1 (ETSI TS 101 756 Table 3). Not checked: data.gov.gr itself, the el.wikipedia pages, the ESR decisions (documents about single stations).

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
| Denmark | 9 | E1 | verified against Table 3 (Denmark, Country Id 9); derived only for the PIs Wikipedia supplies |
| Greece | 1 | E1 | verified in the table ("Greece GRC E1 1"); no importer |
| Iceland | A | E2 | verified in the table ("Iceland ISL E2 A"); no importer; the digit A is shared with Austria (E0) |
| Italy | 5 | E0 | verified in the table ("Italy I E0 5"); no importer |
