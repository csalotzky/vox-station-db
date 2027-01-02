# Station ID sources

Where each country's official sources give the identifiers the radio matches on: the FM RDS PI code, the DAB service identifier (SId) with its ensemble, and the ECC that completes them. The country digit of a PI or audio SId and its ECC identify the allocation. A foreign relay can carry a programme from another country. Its transmitter site or ensemble retains its own country.

The source tables use offline builds of the saved snapshots of 2026-12-30 with the repository code of the commits named in each row. Denmark is built with the Radio Browser catalogue of 2026-12-30 and the `streams` setting of `DK.json` (committed in d78d862), Switzerland, Finland and Estonia from earlier builds that needed the optional PDF dependency. Units are named in each column header: FM transmissions (one row per PI at one frequency and site), programme rows, DAB audio services.

## In the shared radio binary

Counts are from [vox-station-db.bin](vox-station-db.bin), data version `20270111`. One FM identifier is a distinct (ECC, PI) lookup key. One DAB identifier is a distinct (ECC, SId) lookup key. A Radio Browser UUID is a stream entry. A programme can have several keys or stream entries. A binary row carries one key and one UUID, and can represent both FM and DAB.

| Country | FM identifiers | DAB identifiers | Unique Radio Browser UUIDs | Binary rows |
| --- | ---: | ---: | ---: | ---: |
| Australia | 12 | 0 | 16 | 16 |
| Austria | 86 | 20 | 117 | 178 |
| Belgium | 6 | 0 | 7 | 7 |
| Brazil | 6 | 0 | 8 | 8 |
| Canada | 594 | 0 | 671 | 672 |
| Czechia | 120 | 27 | 90 | 214 |
| Denmark | 10 | 0 | 21 | 21 |
| Estonia | 3 | 0 | 7 | 7 |
| Finland | 31 | 0 | 41 | 43 |
| France | 28 | 197 | 338 | 352 |
| Germany | 269 | 181 | 517 | 675 |
| Hungary | 88 | 0 | 93 | 132 |
| Ireland | 4 | 0 | 9 | 9 |
| Italy | 51 | 21 | 87 | 101 |
| Latvia | 19 | 0 | 31 | 31 |
| Lithuania | 40 | 0 | 61 | 61 |
| Luxembourg | 3 | 0 | 4 | 4 |
| Netherlands | 8 | 0 | 21 | 21 |
| Poland | 4 | 20 | 42 | 42 |
| Russia | 71 | 0 | 100 | 100 |
| Serbia | 1 | 0 | 1 | 1 |
| Slovenia | 29 | 27 | 52 | 53 |
| Spain | 8 | 0 | 9 | 9 |
| Sweden | 10 | 0 | 20 | 20 |
| Switzerland | 49 | 5 | 92 | 117 |
| Thailand | 15 | 0 | 20 | 20 |
| Türkiye | 28 | 0 | 40 | 40 |
| United Kingdom | 291 | 414 | 725 | 901 |
| United States | 1,503 | 0 | 1,823 | 1,829 |
| **Total** | **3,387** | **912** | **5,053** | **5,684** |

Counts use the identifier country from the [shared allocation table](station_ingest/identifiers.py). Each combined FM/DAB row counts once. The 33 RAS SIds with candidates add 27 distinct DAB keys after overlap with other sources.

[Identifier review](ID-REVIEW.csv) lists keys with multiple programme labels (including spelling variants and regional feeds), missing ECCs, conflicting assignments and programme/identifier country differences. The local BBC World Service assignments in Lithuania (`CBBC/E2`) and Latvia (`91BC/E3`) use the British catalogue. Neither PI is replaced by `C238`. The `AA0A/E0` stream group is Austrian and `5146/E0` remains Italian FM. Four conflicting German FM rows for BR-Klassik and BR24 are excluded from `D312/E0`, which resolves to Bayern 2.

Countries absent from the table have zero entries in this binary. The source tables below describe importer coverage and can include local builds.

## Europe

**Full register** covers all FM transmitters in the stated licensing or on-air register. Individual entries may lack PI. **Partial** covers a subset of services. **Unconfirmed** means completeness is unknown. — means no source is listed.

**Wikipedia role.** Wikipedia is wired in every country unless the official list is proven to cover all the information: *primary* (no official list), *fill_rows* (Wikipedia adds the transmitters the official list lacks), *fill_fields* (Wikipedia adds PI and values to the official transmitters it matches exactly). *Not needed* means the official list covers all the information (Austria, United Kingdom); *no data* means Wikipedia was checked and has no PI and no FM table; *skipped* is Ukraine; every other country is *to wire*. *Wired* means the code applies the role to a build today: Belgium (primary), Denmark (fill_fields), and the Germany, Finland, Switzerland, France and Ireland importers (fill_rows, commit 050a358; they apply it when the snapshot holds the Wikipedia manifest). Italy and the Netherlands use the registered primary Wikipedia importer for FM. The other roles are decisions, not yet code. A country whose category was fetched and carries no FM table or no PI has no link in the Wikipedia cell: the evidence is written into the role cell and the section.

Stream candidates are Radio Browser matches (status candidate or approved); approved is an optional extra proof and is not needed for a candidate to reach the radio file. FM and DAB can share programme rows. ECC is checked against ETSI TS 101 756 Table 3 (see the section below).

| Country | Official sources | Official coverage | Wikipedia | Wikipedia role | FM transmissions | with PI (n, % of transmissions) | Distinct PI | Programmes (rows) | with stream candidate (n of rows) | DAB audio services with SId (n of audio services) | ECC verified in ETSI TS 101 756 Table 3 | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Albania | — | — | — | — | — | — | — | — | — | — | — | not started |
| Andorra | — | — | — | — | — | — | — | — | — | — | — | not started |
| Armenia | — | — | — | — | — | — | — | — | — | — | — | not started |
| Austria | [RTR frequency register API](https://data.rtr.at/api/v1/tables/MedienFrequenzbuch.json), [field reference](https://www.rtr.at/rtr/service/opendata/beschreibungen/RTR_Open_Data_Beschreibung_MedienFrequenzbuch.pdf) · `Analoger Hörfunk`, FM band, `funkst_rds`, [RTR DAB multiplex directory](https://www.rtr.at/medien/service/verzeichnisse/mux/MUX.de.html) | FM: full register (public and private); DAB: 8 multiplexes, partial SId and bitrate coverage | — | not needed | 1776 | 1776 (100%) | 94 | 123 | 85 of 123 | 30 of 80 | yes, E0 | FM done. DAB partial: 30 of 80 audio services have an SId |
| Azerbaijan | — | — | — | — | — | — | — | — | — | — | — | not started |
| Belarus | — | — | — | — | — | — | — | — | — | — | — | not started |
| Belgium | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Belgien>), the only source (role primary) | primary (wired, done) | 28 | 11 (39%) | 9 | 25 | 18 of 25 | — (not imported) | yes, E0 | Partial: 17 of 28 transmissions without PI (the tables list none), 7 of 25 programmes without candidate, DAB tables carry no SId |
| Bosnia and Herzegovina | — | — | — | — | — | — | — | — | — | — | — | not started |
| Bulgaria | — | — | — | — | — | — | — | — | — | — | — | not started |
| Croatia | — | — | — | — | — | — | — | — | — | — | — | not started |
| Cyprus | — | — | — | — | — | — | — | — | — | — | — | not started |
| Czechia | [ČTÚ radio transmitters catalogue](https://data.ctu.gov.cz/dataset/rozhlasove-vysilace/resource/1a58715c-6968-4226-84c9-8fad635fe99e), [CSV export](https://data.ctu.gov.cz/sites/default/files/imports/import_rozhlas/prehled_rozhlasovych_kmitoctu.csv), [extended dataset](https://data.ctu.gov.cz/dataset/vyzarovaci-diagramy-anten-vydanych-individualnich-opravneni-rozhlasovych-televiznich) · `FM Final Lic`, `PI KÓD RDS` | Full register (licensed FM transmitters) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Tschechien>) | to wire: fill_fields (official list claims to be complete, not proven) | 1409 | 1373 (97%) | 151 | 93 | 70 of 93 | 47 across the ČTÚ assignment register | yes, E2 | FM done. 36 of 1409 transmissions without PI, 23 of 93 programmes without candidate |
| Denmark | [Frequency Register CSV export](https://datavejviser-indtastning.digst.govcloud.dk/dataset/94ba68aa-6ef4-4d53-ae03-928b15f55e42/resource/865da92d-7727-499e-ab58-760ed2c09970), [SLKS PI ranges](https://slks.dk/fileadmin/user_upload/0_SLKS/Dokumenter/Medier/Radio/2017/kommerciel_radio/Udbud_af_kommerciel_lokalradio/Lister/PIkoder20171219.pdf), [reviewed network links](sources/dk-slks-links.json) | Local and nationwide frequency licences; partial PI range coverage | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_D%C3%A4nemark>) | fill_fields (wired, commit 9eb8fff) with Radio Browser matching and shared-PI carry | 703 | 28 (4%) | 13 | 694 | 17 of 694 | — (not imported) | yes, E1 | Partial: PI for 28 of 703 transmissions; 672 programmes still carry the licence holder and have no candidate; 5 of the 22 named programmes have none (DR P4 Süd, DR P4 Ostjütland, Radio 100, Radio Update / Kanal Gladsaxe, Radio24syv) |
| Estonia | [TTJA FM register](https://ttja.ee/sites/default/files/documents/2025-07/FMraadio_2025.07.04.pdf), [TTJA measurements](https://ttja.ee/sites/default/files/documents/2026-08/Lisa%204-%20MENETLUSTOIMINGU%20PROTOKOLL%20Paldiski-Pakri%20FM-DAB%20ringh%C3%A4%C3%A4ling%20m%C3%B5%C3%B5tmised%2005.02.26.pdf) · [reviewed observations](sources/ee-ttja-measurements.csv) | Partial (four observed PI and frequency pairs) | — | no data | 4 | 4 (100%) | 4 | 4 | 3 of 4 | — (not imported) | yes, E4 | Partial: PI for 4 of about 187 register rows, no other PI source found |
| Finland | [Digita Yle FM PI and PS codes (PDF)](https://www.digita.fi/app/uploads/2025/01/Yleisradion-radiokanavien-kayttamat-PI-ja-PS-koodit.pdf) | Partial (Yle public-service FM only) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Finnland>) | fill_rows: fetched (all 4 pages), built offline on the earlier Digita build (code and configuration committed in 050a358; the filled database exists only in the local .cache folder) | 252 (227 official + 25 added) | 252 (100%) | 43 (24 official, +19) | 54 (29 official, +25) | 39 of 54 (was 23 of 29) | — (not imported) | yes, E1 | Wikipedia part: 25 rows with PI at 3 sites, none matched an official row, all 25 added, 13 listed for review; code and configuration committed in 050a358, the filled database is local only
| France | [Arcom FM transmitter lists](https://www.arcom.fr/radio-et-audio-numerique/radio-fm-dab/radios), [CSA RDS allocations](https://www.legifrance.gouv.fr/jorf/article_jo/JORFARTI000018681709), [Arcom ici allocations](https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000050853640), [JORF XML downloads](https://www.data.gouv.fr/datasets/jorf-les-donnees-de-ledition-lois-et-decrets-du-journal-officiel) | Partial (national services, the ici network and selected local allocations) | — | no data | 4768 | 4768 (100%) | 34 | 72 | 63 of 72 | 410 distinct from Arcom station pages | yes, E1 | Partial: national services and the ici network, PI unverified (4767 of 4768); Wikipedia adds nothing under the fill_rows rule (rows without PI never match or add)
| Germany | [Public Value Audio](https://www.die-medienanstalten.de/aufgaben/vielfaltssicherung/public-value/) · [V3 workbook](https://www.die-medienanstalten.de/fileadmin/user_upload/die_medienanstalten/Aufgaben/Vielfaltssicherung/Public_Value/Listungen_2026/Gesamtdokument_Public_Value_Audio_V3.xlsx), 27 November 2026 | Partial (listed Public Value FM services with unambiguous PI and frequency rows) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Deutschland>) | fill_rows: built offline on 223 of 380 pages (code and configuration committed in 050a358); 157 pages not fetched | 1650 (1405 official + 245 added) | 1650 (100%) | 324 (244 official, +80) | 397 (273 official, +124) | 312 of 397 (was 218 of 273) | 276 distinct from the Public Value regional worksheets | yes, E0 | Wikipedia part: 258 official transmissions enriched (site, power, polarization), 245 added, 250 listed for review; code and configuration committed in 050a358, the filled database is local only
| Greece | none found (EETT keeps a national radio frequency register, its public pages offer no export) | — (no source) | — | no data | — | — | — | — | — | — | — | Researched 2026-12-30: no Greek FM transmitter source with PI found; de Wikipedia fetched: nothing usable (see Greece section) |
| Hungary | NMHH FM transmitter HTML tables with PI codes · [national public service](https://nmhh.hu/cikk/185578/URHFM_radioallomasok__orszagos_kozszolgalati_halozatok), [national commercial](https://nmhh.hu/cikk/196119/URHFM_radioallomasok__orszagos_kereskedelmi_halozat), [regional](https://nmhh.hu/cikk/185577/URHFM_radioallomasok__korzeti), [local](https://nmhh.hu/cikk/183544/URHFM_radioallomasok__helyi), [small community](https://nmhh.hu/cikk/185576/URHFM_radioallomasok__kiskozossegi) | Full register across the five lists (each covers the category named in its link) | [hu category](<https://hu.wikipedia.org/wiki/Kateg%C3%B3ria:Magyarorsz%C3%A1g_ad%C3%B3tornyai>) | to wire: fill_fields (official list claims to be complete, not proven) | 376 | 376 (100%) | 121 | 148 | 113 of 148 | — (not imported) | yes, E0 | FM done: every PI verified. No DAB |
| Iceland | none found (web search, no page read: the regulator Fjarskiptastofa publishes a table of frequency authorisations, nothing on FM transmitters) | — (no source) | — | no data | — | — | — | — | — | — | — | Researched 2026-12-30: no source with PI found |
| Ireland | [ComReg Radio Broadcast Technical Parameters (XLSX)](https://www.comreg.ie/media/2023/09/Broadcast-Technical-Parameters.xlsx) · RTÉ Band II, `RDS Hex:Title` | Partial (RTÉ public-service FM only) | — | no data | 167 | 167 (100%) | 4 | 4 | 4 of 4 | — (not imported) | yes, E3 | Partial: RTÉ public-service only; Wikipedia adds nothing under the fill_rows rule (rows without PI never match or add)
| Italy | [RAS](https://www.ras.bz.it/de/radio/technik-dab/) · [AGCOM](https://www.agcom.it/sites/default/files/migration/attachment/Allegato%2027-7-2023.pdf#page=18) | Partial DAB | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Italien>) (27 pages fetched), [it category](<https://it.wikipedia.org/wiki/Categoria:Torri_di_trasmissione_d%27Italia>) | primary | 244 | 190 (78%) | 74 | 147 | 106 of 147 (IT build, including relays) | 39 RAS and 12 AGCOM service rows | Programme-specific, derived | FM and DAB fetch, build and matching |
| Kazakhstan | none found | — | — | no data | — | — | — | — | — | — | E3, verified in Table 3 (Kazakhstan KAZ E3, digit D) | No source with PI
| Kosovo | [IMC terrestrial radio and TV register, January 2025](https://kpm-ks.org/cmsapi/content/media/c839a05e-76e6-4c26-9440-cddf0738434c.xlsx) | Licence and frequency register; no FM PI field | — | no PI data | — | — | — | — | — | — | E4, digit 7, verified in Table 3 | Register checked; 61 English and Albanian category articles and 4 related pages including Golesh checked; 0 FM PI codes found |
| Latvia | none found | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Turm_in_Lettland>) | primary | 29 | 29 (100%) | 28 | 29 | 19 of 29 (export 26 FM rows, 18 FM codes) | — | E3, verified in Table 3 (Latvia LVA E3, digit 9; the digit 9 is shared with Albania E0, Denmark E1, Liechtenstein E2 and Slovenia E4) | 4 PIs of other countries have no ECC, 3 rows quarantined; commit 43b5822
| Liechtenstein | frequency plan only, no transmitter list | — | — | no data | — | — | — | — | — | — | E2, verified in Table 3 (Liechtenstein LIE E2, digit 9) | No source with PI
| Lithuania | [RRT FM frequency register](https://rrt.lt/veiklos-sritys/elektroniniai-rysiai/radijo-spektras/radijas-ir-televizija) · `RDS PI kodas` | Full register (planned and assigned FM frequencies) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Litauen>) | to wire: fill_fields (official list claims to be complete, not proven) | 342 | 342 (100%) | 46 | 46 | 39 of 46 | — (not imported) | yes, E2 | FM done. No DAB |
| Luxembourg | [ILR: Liste des émetteurs de programmes radio au Luxembourg (PDF, 9 January 2025)](<https://ilr.lu/wp-content/uploads/frequences-radioelectriques/20250109_Programmes-de-radio-au-Luxembourg.pdf>) | 41 FM transmitters, no PI, no coordinates | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Luxemburg>) | primary | 5 | 5 (100%) | 3 | 3 | 3 of 3 (export 7 FM rows, 3 FM codes) | — | E1, verified in Table 3 (Luxembourg LUX E1, digit 7) | ILR list not imported; commit 43b5822
| Malta | none found | — (no source) | — | no data | — | — | — | — | — | — | E0, digit C, verified in Table 3 | No source with PI
| Moldova | none found | — (no source) | [en Strășeni TV Mast](<https://en.wikipedia.org/wiki/Str%C4%83%C8%99eni_TV_Mast>) | no data | — | — | — | — | — | — | E4, digit 1, verified in Table 3 | No source with PI
| Monaco | — | — | — | — | — | — | — | — | — | — | — | not started |
| Montenegro | — | — | — | — | — | — | — | — | — | — | — | not started |
| Netherlands | none found | — (no source) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_den_Niederlanden>) (17 pages) | primary | 48 | 14 (29%) | 8 | 29 | 24 of 29 (export 37 FM rows, 8 FM codes) | — | yes, E3 | 34 of 48 transmissions have no PI; commit 65dd030
| North Macedonia | — | — | — | — | — | — | — | — | — | — | — | not started |
| Norway | none found | — (no source) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Norwegen>) (16 pages) | to wire | — | — | — | — | — | — | E2, digit F, verified in Table 3 | No source with PI
| Poland | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Polen>) (25 pages), [pl category](<https://pl.wikipedia.org/wiki/Kategoria:Radiowe_centra_nadawcze_w_Polsce>) (59 pages), all fetched | primary | 380 | 7 (2%) | 7 | 121 | 65 of 121 (export 13 FM rows, 4 FM codes) | 26 cross-checked public-service assignments | E2, digit 3, verified in Table 3 | PI only on de Fernsehturm Święty Krzyż; 61 pages with FM rows, 23 without; commit d1fa5cb
| Portugal | — | — | — | — | — | — | — | — | — | — | — | not started |
| Romania | — | — | [en category](<https://en.wikipedia.org/wiki/Category:Transmitter_sites_in_Romania>), all 5 pages fetched | no data | — | — | — | — | — | — | E1, digit E, verified in Table 3 | 5 pages checked, no FM table, no PI; commit 5316910
| Russia | [Russian Radio Academy FM PI registration database](https://radiords.ru/poisk-pi/) | Unconfirmed (registered PI codes; name and region, no frequency) | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Russland>) · [ru category](<https://ru.wikipedia.org/wiki/%D0%9A%D0%B0%D1%82%D0%B5%D0%B3%D0%BE%D1%80%D0%B8%D1%8F:%D0%A2%D0%B5%D0%BB%D0%B5%D0%B1%D0%B0%D1%88%D0%BD%D0%B8_%D0%A0%D0%BE%D1%81%D1%81%D0%B8%D0%B8>) | to wire: primary (no official source yet) | — | — | 139 | 139 | 71 of 139 | — | E0, digit 7, verified in Table 3 | PI register read (139 entries), importer `ru.py` registered; 71 PI codes in the radio export; no transmitter rows
| San Marino | — | — | — | — | — | — | — | — | — | — | — | not started |
| Serbia | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Turm_in_Serbien>) (4 pages), all fetched | primary | 4 | 4 (100%) | 4 | 4 | 1 of 4 | — | E2, digit D, verified in Table 3 | PI only on de Fernsehturm Avala; 1 PI (5000) has no ECC; `RS.json` new, registered; commits 5316910, 34ef180
| Slovakia | — | — | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_der_Slowakei>) | to wire: primary (no official source yet) | — | — | — | — | — | — | — | not started |
| Slovenia | [AKOS frequency register](https://www.akos-rs.si/en/registers/registers-list/frequencies) | Licence search form; no PI list identified | [German transmitter category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_Slowenien>) | primary, partial | 98 | 98 (100%) | 40 | 47 | 36 of 47 | 35 historical AKOS SIds | yes, E4 | Radio export: 29 FM PI and 27 DAB SId lookup keys. |
| Spain | [RNE frequency and power register](https://digital.gob.es/telecomunicaciones-infraestructuras-digitales/areas-interes/espectro-radioelectrico/servicio-radiodifusion-sonora-tv/estaciones-radiodifusion-fm/fm-estatal) | RNE transmitter register, no PI or programme column | [Transmitter sites](<https://es.wikipedia.org/wiki/Categor%C3%ADa:Torres_de_comunicaciones_de_Espa%C3%B1a>), [radio stations](<https://es.wikipedia.org/wiki/Categor%C3%ADa:Emisoras_de_radio_de_Espa%C3%B1a>) | primary, partial by decision: towers and networks only | 296 | 283 (96%) | 4 | 15 | 8 of 15 | — | E → E2 (mainland), E → E0 (Canaries) | 83 pages read (42 es, 7 de, 4 en, 30 network articles added, no new PI); station tree of 3000+ articles not fetched; 8 FM identifiers in the shared binary, including four added from the Spanish RDS article; commit 34ef180
| Sweden | Teracom FM RDS codes, [archived PDF](https://web.archive.org/web/20240403173535/https://www.teracom.se/globalassets/rds-koder-i-det-svenska-fm-natet2.pdf) | Partial; indexed text available, original returns 404, archive download returned 429 | — | no PI data | — | — | 5 published + 6 derived | 11 | 10 of 11 | — | yes, E3 | Radio export: 10 PI codes and 20 PI/UUID pairs. All 15 German Wikipedia category articles checked and no PI found. |
| Switzerland | [BAKOM licence annexes](sources/ch-bakom.json), [directory audit](sources/ch-bakom-directory.json), [current transmitter register](https://data.geo.admin.ch/ch.bakom.radio-fernsehsender/radio-fernsehsender/radio-fernsehsender_2056_en.json), [broadcaster directory](https://rtvdb.ofcomnet.ch/de) | Partial: licence sites matched to current FM entries | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_der_Schweiz>) | fill_rows: 59 pages checked | 353 (263 official + 90 Wikipedia) | 353 (100%) | 68 (42 official) | 75 (41 official) | 53 of 75 | — | yes, E1 | 39 BAKOM PDFs in the import; 49 distinct PI codes in the radio export |
| Türkiye | [TRT FM frequencies](https://radyo.trt.net.tr/frekanslar), [RTÜK terrestrial frequency query notice](https://rtuk.gov.tr/izleyici-temsilciligi-hizmeti-ile-karasal-yayin-kanal-ve-frekans-sorgulama-hizmeti-artik-e-devlette/3560), [Çamlıca DAB launch](https://www.uab.gov.tr/haberler/yeni-nesil-dijital-radyo-yayinciligi-1-yasinda/) | Partial: TRT public FM frequencies | [de category](<https://de.wikipedia.org/wiki/Kategorie:Sendeanlage_in_der_T%C3%BCrkei>), [Sender Izmir](https://de.wikipedia.org/wiki/Sender_Izmir) | fill_rows: all 7 category pages checked; Sender Izmir supplied the PI rows | 73 (24 TRT + 49 Wikipedia) | 49 (67.1%) | 49 | 56 | 36 of 56 | — | E3 for digit 3 | TRT pilot: Istanbul–Üsküdar, Ankara–Çankaya, Bursa–Merkez. The radio export contains 28 PI codes with a UUID. |
| Ukraine | — | — | — | skipped | — | — | — | — | — | — | E4, digit 6, verified in Table 3 | —
| United Kingdom | [Ofcom TxParams VHF and DAB CSVs](https://www.ofcom.org.uk/tv-radio-and-on-demand/coverage-and-transmitters/radio-tech-parameters) | Full published on-air FM and DAB register | — | Not needed | 2,091 | 2,054 (98.2%) | 531 | 1,720 across FM/DAB | 677 of 1,720 | 2,360 of 2,360 ensemble/audio service entries | E1 for country digit C | Built from official CSV snapshots; 1,415 DAB transmitters; 291 FM PIs and 414 DAB SIds in the radio export |
| Vatican City | — | — | — | — | — | — | — | — | — | — | — | not started |

The Wikipedia importer (`station_ingest/wikipedia`) expands a category and its subcategories, caches each article revision and reads the transmitter tables; it is registered only for Belgium so far (`python -m station_ingest fetch --country BE`). A country configuration with a `streams` object also matches the programmes to the Radio Browser catalogue; Belgium does. The other Wikipedia links are entry points only. [Wikipedia contributors](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

Run `python -m station_ingest fetch --country DE --country CH --country EE` to cache the sources. Build each country separately to write its SQLite file under `.cache/`. Switzerland and Estonia use the PDF dependency from `requirements-pdf.txt`.

- **Austria DAB.** The current RTR directory supplies the lineups, including [MUX I](https://data.rtr.at/api/v2/mux/MUX%20I%20) and [MUX III](https://data.rtr.at/api/v2/mux/MUX%20III%20). The six regional RTR tables supply technical service fields where they match the current lineup. The nationwide entries have no SId or bitrate in the current directory. The frequency register supplies DAB sites, channels and ERP. EId stays empty when absent from the source.
- **Germany.** The consolidated worksheet identifies the FM areas. The importer reads their regional sheets, which the workbook gives precedence. It keeps a single distinct PI with each listed FM frequency and skips rows with multiple distinct PI codes. Source records cite the regional sheet and row. Sites are unspecified. The export contains extracted identifiers and stream mappings. The workbook remains linked as the source.
- **Switzerland.** Licence annex pages give historical values. The register match uses programme, frequency, normalized site name and Swiss grid coordinates within 100 m. Current listings require an unambiguous site match. PI remains unverified against present on-air readings. [BAKOM register reuse metadata](https://opendata.swiss/en/dataset/schweizerische-radio-und-fernsehsender) · [Swiss Copyright Act, Article 5](https://www.fedlex.admin.ch/eli/cc/1993/1798_1798_1798/en)
- **Denmark.** Build imports individual FM frequency assignments. The register identifies licence holders; programme names and UUIDs require a separate source. SLKS ranges are attached only when licence, position, frequency, holder and locality match a reviewed network link. The variable `v` in the SLKS ranges is one hexadecimal digit from 4 to F (confirmed against the SLKS PDF legend, see "Denmark: SLKS series and Wikipedia"). Exact PI stays empty.
- **Estonia.** The supplement records four readings reviewed against the TTJA instrument screenshots. Only the listed programme and frequency pairs are assigned PI. The separate TTJA FM register supplies the transmitter site. [Estonian Public Information Act, § 3¹](https://www.riigiteataja.ee/en/akt/522032022002)

### Additional European DAB sources

| Country | Verified source | Coverage and import |
| --- | --- | --- |
| Czechia | [ČTÚ June 2026 SId register](https://ctu.gov.cz/sites/default/files/obsah/identifikatory_dab_08_06_2026.pdf), [older ČTÚ CSV/XLSX](https://data.ctu.gov.cz/dataset/service-id-pro-digitalni-rozhlasove-programy-sirene-v-dab) | The June PDF supplies 47 audio SIds, including ČRo Jazz (`2F27`) and Radio Beat (`2F31`). The CSV has 12 entries. The build has 47 SIds and 27 in the shared binary (34 DAB rows). Ensemble membership is unspecified. |
| France | [Arcom station index](https://www.arcom.fr/radio-et-audio-numerique/radio-fm-dab/radios), [Sud Radio](https://www.arcom.fr/radio-et-audio-numerique/radio-fm-dab/radios/sud-radio), [O2 Radio](https://www.arcom.fr/radio-et-audio-numerique/radio-fm-dab/radios/o2-radio) | Station detail pages expose DAB signalling, including Sud Radio `F650` and O2 Radio `FDA2`. The latter also has a separately labelled FM PI. The crawl checked 1,265 of 1,266 unique URLs; one redirected to a missing page. 603 pages published one unambiguous SId, covering 410 distinct values. The shared binary contains 197 French DAB identifiers with 281 SId/UUID mappings. |
| Poland | [KRRiT 2021 assignment rules, p. 5](https://www.gov.pl/attachment/48666548-35f4-47b9-82fe-5a3636b125bd#page=5), [Radio ELKA licence record](https://www.archiwum.krrit.gov.pl/dla-nadawcow-i-operatorow/koncesje/wykaz-koncesji-i-decyzji/details%2C517--K--2022-R-Ns-True.html), [KRRiT 2024 DAB line-up](https://www.gov.pl/attachment/84ec0f04-fa95-49b6-ae64-7de9541f1500#page=39) | The 2021 table lists 43 named assignments and three reserved codes. The build imports 26 named services listed in the later KRRiT line-up. The 2021 SIds have not been independently remeasured. The shared binary includes 20 SIds and 30 DAB mappings. KRRiT specifies SId = PI for FM simulcasts. The ELKA PDF could not be verified. |
| Germany | [Public Value Audio V3 workbook](https://www.die-medienanstalten.de/fileadmin/user_upload/die_medienanstalten/Aufgaben/Vielfaltssicherung/Public_Value/Listungen_2026/Gesamtdokument_Public_Value_Audio_V3.xlsx) | The regional sheets take precedence. The build imports 276 distinct SIds across 600 ensemble/service rows, with 75 explicit EIds. The workbook contributes 175 SIds and 325 DAB mappings before RAS. Reused SIds with distinct programme labels are excluded from lookup. The workbook is a partial Public Value list. |
| Italy | [AGCOM 184/23/CONS, Annex A, p. 18](https://www.agcom.it/sites/default/files/migration/attachment/Allegato%2027-7-2023.pdf#page=18) | The 2023 annex supplies 12 audio SIds and historical bitrates. All 12 programmes appear in the [current RaiPlay Sound line-up](https://www.raiplaysound.it/dirette). That line-up confirms programme names; on-air SIds and bitrates come from the annex. The annex contributes 9 SIds and 17 DAB mappings before RAS. |
| Italy (South Tyrol) | [RAS service tables](https://www.ras.bz.it/de/radio/technik-dab/) · [operator](https://www.ras.bz.it/de/radio/) · [imprint](https://www.ras.bz.it/de/impressum/) | RAS1-DAB (12), RAS2-DAB (12), DABMEDIA (15). All 39 long and short labels, SIds and bitrates are stored. No explicit open reuse licence found on the tables or imprint. Of 35 eligible services, 33 have candidates (70 SId/UUID pairs). The TAA versions of Rai Radio 1 and 2 have no separate match. Disputed RAS assignments for Südtirol 1 (`5146`), Radio Tirol (`5F51`), Gherdeina (`5032`) and Edelweiss (`9000`) have no export ECC. |
| Slovenia | [AKOS 2022 measurements, tables 1–4](https://www.akos-rs.si/fileadmin/user_upload/dokumenti/Raziskave__analize__porocila_in_statistika/RF_Spekter/Porocilo_o_mobilnih_meritvah_pokrivanja_T-DAB__omrezij_za_leto_2022.pdf#page=7), [AKOS 2026 national line-up, table 22](https://www.akos-rs.si/fileadmin/user_upload/dokumenti/Javna_posvetovanja_in_razpisi/Posvetovanja_2026/JAVNI_RAZPIS_DAB/Razpisna_dokumentacija__razpis_za_nacionalno_obmocje.pdf#page=52) | 35 historical SIds with multiplex and bitrate. The tables cite Digital Broadcasting. The October 2026 list confirms 13 of the historical R1 programme names on R1 and does not publish their current SIds. It covers nationwide services; regional-only R2 services and local R3 require separate evidence. Both documents are used in the Slovenia build. The shared binary has 27 SIds and 39 SId/UUID pairs. The 2026 list corroborates 15 programme names, including two multiplex moves. The 2022 SIds, bitrates and multiplexes remain historical observations. |

The Spanish [RDS examples](https://es.wikipedia.org/w/index.php?oldid=172458137&title=Radio_Data_System) provide six named mainland FM PI assignments. All six have Radio Browser candidates. Four are new to the shared binary (`E211`, `E213`, `E230`, `E239`); the existing LOS40 and Cadena Dial codes are deduplicated. The six examples are stored as network-level lookups without inferred transmitter assignments.

## North America

| Country | Source | PI field or method | Official FM coverage |
| --- | --- | --- | --- |
| United States | [FCC FM public file directory](https://publicfiles.fcc.gov/api/service/fm/facility/getall), [NRSC FM allocations](https://picodes.nrscstandards.org/fs_pi_codes_allocated.html), [RBDS standard](https://www.nrscstandards.org/standards-and-guidelines/documents/standards/IEC-62106-9.asp) | Published `Active PI Code` by FCC facility ID | Partial (FM allocations matched to active FCC public files in the 50 states and DC) |
| Canada | [ISED Broadcasting Data](https://ised-isde.canada.ca/site/spectrum-management-system/en/broadcasting-services/download-broadcasting-data-files), [ISED PI workbook](https://ised-isde.canada.ca/site/spectrum-management-telecommunications/en/licences-and-certificates/radio-authorizations/broadcasting-certification/program-information-codes-radio-broadcasting-stations), [open-data catalogue](https://open.canada.ca/data/en/dataset/508040d7-6fa9-46e4-afbc-aa61f3ca317e) | Derived from eligible call signs; actual on-air PI unverified | 2,650 operational FM rows; 1,521 with PI, 1,155 distinct; 594 distinct codes in the shared radio binary. |

## South America

| Country | Official sources | PI field or method | Official FM coverage | Development status |
| --- | --- | --- | --- | --- |
| Brazil | [ANATEL Mosaico](https://sistemas.anatel.gov.br/se/public/view/b/srd.php), [channel archive](https://sistemas.anatel.gov.br/se/public/file/b/srd/Canais.zip), [example technical report, p. 3](https://sistemas.anatel.gov.br/se/eApp/reports/b/srd/resumo_sistema.php?id=57dbac380eef5#page=3) | Join the channel XML `id` to the technical report and read `Código PI`. | 3,652 licensed FM records (`FM-C4`) across 27 federal units in the 2026-12-31 archive. PI coverage is partial. | All 3,652 licensed FM records processed. 241 rows with PI, 221 distinct codes, 6 distinct codes and 8 PI/UUID rows in the common radio export. |

A 100-report sample spanning all 27 federal units returned 3 populated PI fields, 92 blank fields and 5 reports without the field. The sample was balanced across federal units and is unweighted. With the separate Rio de Janeiro control, 4 distinct PIs were found. Three of them reached the local radio export with 5 Radio Browser UUID candidates.

## Asia

| Country | Official sources | PI field or method | Coverage and status |
| --- | --- | --- | --- |
| Thailand | [NBTC data catalogue](https://datacatalog.nbtc.go.th/dataset/dataset68_11_45), [FM API manual](https://datacatalog.nbtc.go.th/dataset/45c9c5bb-e8f3-4710-b8b7-0b770832d327/resource/4fb1d5c8-0ff2-42a9-8dc2-ee46c4f3b5bc/download/manual_fm_station_api.pdf#page=1), [frequency plan](https://broadcast.nbtc.go.th/data/document/law/doc/th/641100000004.pdf) | The API documents a 16-bit binary PI_Code, call sign, frequency, coordinates, maximum ERP, polarization and antenna height. | 2021 Gazette frequency plan, Table 5: 313 assignments and 313 distinct PI codes. 15 codes with Radio Browser candidates, yielding 20 rows in the common radio export. The live NBTC API was unavailable. |

## Africa

TODO

## Oceania

| Country | Source | PI field or method | Official FM coverage |
| --- | --- | --- | --- |
| Australia | [ACMA broadcast register and station book](https://www.acma.gov.au/list-transmitters-licence-broadcast), [TVCL PI/PS supplement, revision 206383](https://www.tvchannellists.com/wiki/index.php?title=List_of_RDS-enabled_radio_stations_in_Australia&oldid=206383) | Exact call-sign and frequency match to the reported PI; unverified | 2,534 named licensed FM transmission rows; 61 with PI, 42 distinct; 12 distinct codes in the shared radio binary. |

ACMA data attribution: Australian Communications and Media Authority © Commonwealth of Australia. The [transmitter dataset catalogue](https://researchdata.edu.au/licensed-broadcasting-transmitter-data/3804031) lists CC BY 3.0 Australia. The local build uses the October 2026 ACMA Excel archive. The July 2026 FM station book remains supported for saved snapshots. [TVCL's policy](https://www.tvchannellists.com/w/TVCL:Disclaimers_&_Policies) treats listing data as public domain. Australian frequency-based PI allocation is a recommendation, so the import only uses reported values. DAB audio SIds are still missing.

## Antarctica

TODO

## Notes on the counts above

Details per country follow. The numbers are in the country table.

Belgium comes from Wikipedia tables only: 17 of its 28 transmissions have no PI because the tables do not list one, and 6 of the 12 cached articles contain no FM number. Programme rows are table labels (25 rows, 23 names); 18 have a Radio Browser candidate. Of the 9 distinct (ECC, PI) pairs, 6 reach the radio file.

Estonia, Finland and Switzerland are counted from builds made earlier with the PDF dependency (before the PI-digit check; their PIs start with 2, 6 and 4). They cannot be rebuilt offline until that dependency is installed, which needs a separate OK.

## Wikipedia wiring plan

Fetched on 2026-12-30: Denmark, Belgium, Estonia, Germany (223 of 380 pages), France (131 of 142), Finland (4), Switzerland (59), Ireland (18), Greece, Iceland, Italy (all 27), the Netherlands (all 17 German pages and 15 Dutch pages), Luxembourg (6), Liechtenstein (2), Kazakhstan (1), Latvia (2 of 37), Malta and Moldova (category listing and the transmitter pages read, 3 of 44 pages), Norway (listing, 4 of 16 pages read); the rows below that are not in this list have not been fetched. Request counts for the first rows are in the section "Germany, France, Finland, Switzerland, Ireland: fetch and offline fill". Request counts are unknown until a category is listed; the two runs so far needed about the number of pages plus 2 (Denmark 9 pages, 11 requests; Estonia 5 pages, 7 requests), at 2 seconds between requests. One approval would cover the whole list. A language without a dictionary in `sources/wikipedia/languages` (only de, en, fr and nl exist) needs one before its pages can be parsed. Order by expected gain: first the countries whose official list is partial (new transmitters and programmes), then those with a claimed-complete list (only missing values), then the countries without an official source.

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
| 9 | Greece | no data | de: Kategorie:Turm in Griechenland | exists | fetched: 28 requests, no FM rows |
| 10 | Iceland | no data | en: Category:Towers in Iceland | exists | fetched: 36 requests, no FM rows |
| 11 | Italy | primary | de: Kategorie:Sendeanlage in Italien (the it category needs an it dictionary) | exists (de) | fetched: 32 requests |
| 12 | Kazakhstan | primary | de: Kategorie:Sendeanlage in Kasachstan | exists | unknown |
| 13 | Latvia | primary | de: Kategorie:Turm in Lettland | exists | unknown |
| 14 | Liechtenstein | primary | de: Kategorie:Sendeanlage in Liechtenstein | exists | unknown |
| 15 | Luxembourg | primary | de: Kategorie:Sendeanlage in Luxemburg | exists | unknown |
| 16 | Malta | no data | en: Category:Towers in Malta | exists | — |
| 17 | Moldova | no data | en: Category:Transmitter sites in Moldova | exists | — |
| 18 | Netherlands | primary | de: Kategorie:Sendeanlage in den Niederlanden | exists | unknown |
| 19 | Norway | primary | de: Kategorie:Sendeanlage in Norwegen | exists | unknown |
| 20 | Poland | primary | de: Kategorie:Sendeanlage in Polen | exists | fetched: 25 pages |
| 20 | Poland | primary | pl: Kategoria:Radiowe centra nadawcze w Polsce | exists | fetched: 59 pages |
| 21 | Romania | primary | en: Category:Transmitter sites in Romania | exists | unknown |
| 22 | Russia | primary | de: Kategorie:Sendeanlage in Russland | exists | unknown |
| 22 | Russia | primary | ru: Категория:Телебашни России | missing | unknown |
| 23 | Serbia | primary | de: Kategorie:Turm in Serbien | exists | unknown |
| 24 | Slovakia | primary | de: Kategorie:Sendeanlage in der Slowakei | exists | unknown |
| 25 | Slovenia | primary | de: Kategorie:Sendeanlage in Slowenien | all 27 pages fetched | 98 FM rows with PI |
| 26 | Spain | primary | Spanish, English and Catalan station trees, Spanish, German and English tower trees, linked Spanish frequency annexes | wired | partial by decision |
| 27 | Sweden | no PI data | — | 15 articles checked recursively | 0 PI codes |
| 28 | Türkiye | fill_rows | de: Kategorie:Sendeanlage in der Türkei | all 7 pages checked | Sender Izmir has an RDS PI column |
| 29 | Ukraine | skipped | — | — | — |
| 30 | United Kingdom | not needed | — | — | Ofcom covers FM and DAB |

Italy: the owner found one German article, [Sendeanlage Monte Serra](https://de.wikipedia.org/wiki/Sendeanlage_Monte_Serra), so Italy can start from the German wiki (the Italian dictionary is missing); the owner also found [Sender Gossensass](https://de.wikipedia.org/wiki/Sender_Gossensass), an Italian site that broadcasts Austrian programmes: such rows carry Austrian PIs (nibble A, ECC E0) on Italian ground, so the programmes are Austrian and the site remains Italian. Both pages were fetched on 2026-12-30, see the Italy section. Denmark and Belgium are already fetched. Austria and Estonia need none (see the table). Several categories have subcategories per region (Germany by state); the depth is chosen when the country configuration is written, after one cheap listing request.

### Sweden: Teracom area codes

Teracom's code plan assigns area digit 2 to national FM and digit 0 to a local programme on a single FM frequency. Combining its programme references with independent coverage sources adds six derived PIs. The radio export contains 10 distinct PIs and 20 candidate PI/UUID pairs. P4 Riks E224 has no matching national stream in the saved catalogue.

| PI | Programme | FM coverage evidence |
| --- | --- | --- |
| E201 | SR P1 | [Sveriges Radio public service report](https://www.sverigesradio.se/diverse/appdata/isidor/files/3113/1d418606-1096-4dee-8440-2603a760f027.pdf#page=44) |
| E202 | SR P2 Språk och musik | [Sveriges Radio P2 FM coverage and programme variants](https://vanliga-fragor-svar.sverigesradio.se/guide/p2-kanalen-med-dubbelt-uppdrag) |
| E241 | RIX FM | [Mediemyndigheten national FM licensing decision](https://mediemyndigheten.se/globalassets/ansokan-och-registrering/radio/sok-tillstand-for-kommersiell-radio/beslut-analog-kommersiell-radio-2026.pdf#page=2) |
| E243 | Mix Megapol | [Mediemyndigheten national FM licensing decision](https://mediemyndigheten.se/globalassets/ansokan-och-registrering/radio/sok-tillstand-for-kommersiell-radio/beslut-analog-kommersiell-radio-2026.pdf#page=2) |
| E009 | P3 Din Gata | [Sveriges Radio, Malmö 100.6 MHz](https://www.sverigesradio.se/artikel/7650132) |
| E035 | SR P6 | [Sveriges Radio, Stockholm 89.6 MHz](https://vanliga-fragor-svar.sverigesradio.se/guide/p2-kanalen-med-dubbelt-uppdrag) |

### Radio table update 20270104

Six derived Swedish FM PI codes add 14 PI/UUID pairs at ECC E3. Sweden now contributes 10 PI codes and 20 pairs. The combined binary contains 4,490 rows.

### Radio table update 20270103

Sweden adds four FM PI codes (E0C8, E0C9, E0CA and E203) and six PI/UUID pairs at ECC E3. The combined binary contains 4,476 rows. The original four-page Teracom PDF supplied locally confirms E203 and E224 on page 2 and E0C8, E0C9 and E0CA on page 4.

### Radio table update 20270102

Slovenia adds 29 FM PI codes and 41 PI/UUID pairs at ECC E4. The combined binary contains 4,470 rows.

### Radio table update 20270101

The Russian register adds 71 FM PI codes and 100 PI/UUID pairs at ECC E0. The updated binary contains 4,429 rows.

### Release 20261231 (radio table)

`vox-station-db.bin`: data_version 20261231, 4329 rows (FM and DAB), 86600 bytes, row limit 26213. Built offline from the saved snapshots of 23 countries (not Slovenia: nothing fetched). The published `docs/vox-station-db.sqlite` is still the earlier 9-country file (the new database is 144 MB, over the 100 MB file limit of GitHub).

| Country | FM transmissions | DAB services | Programmes with candidate | Candidate pairs | Export FM pairs |
| --- | --- | --- | --- | --- | --- |
| AT | 1776 | 177 | 85 | 139 | 164 |
| BE | 28 | 0 | 18 | 25 | 7 |
| CH | 353 | 0 | 53 | 98 | 95 |
| CZ | 1409 | 0 | 70 | 97 | 180 |
| DE | 1650 | 0 | 312 | 599 | 557 |
| DK | 703 | 0 | 17 | 27 | 18 |
| EE | 4 | 0 | 3 | 7 | 7 |
| ES | 296 | 0 | 8 | 9 | 4 |
| FI | 252 | 0 | 39 | 47 | 43 |
| FR | 4768 | 0 | 63 | 123 | 123 |
| GB | 2091 | 2413 | 677 | 870 | 425 |
| HU | 376 | 0 | 113 | 166 | 132 |
| IE | 167 | 0 | 4 | 9 | 9 |
| IT | 244 | 0 | 71 | 115 | 85 |
| LT | 342 | 0 | 39 | 56 | 56 |
| LU | 5 | 0 | 3 | 4 | 4 |
| LV | 29 | 0 | 19 | 27 | 26 |
| NL | 48 | 0 | 24 | 56 | 21 |
| PL | 380 | 0 | 65 | 124 | 13 |
| RS | 4 | 0 | 1 | 1 | 1 |
| RU | 0 | 0 | 71 | 100 | 0 |
| TR | 73 | 0 | 36 | 49 | 40 |
| US | 11161 | 0 | 1509 | 1829 | 1829 |

### Cross-border transmitters

Facts from the offline builds, unit FM transmissions: the Austrian register lists 1776 transmissions and every PI starts with A (94 distinct); it has no Swiss (nibble 4) and no German (nibble 1 or D) programme. The Bregenz sites (Bregenz 1 Pfänder, Bregenz 2 Lauterach, Bregenz 3 Gebhardsberg, Au Bregenzerwald, 16 transmissions) carry only Austrian programmes in the register, so Swiss and German programmes broadcast from Bregenz are not in our data (the owner's remark; where they are listed is not checked). The 31 Austrian articles cached from de.wikipedia have FM tables on 7 pages (34 FM rows); 6 rows carry a German PI (nibble D): Bayern 1 (D411 and D311), Bayern 2, Bayern 3, BR-Klassik and BR24 on the page Sender Inntal (article coordinates 47.63 N, 12.24 E near the German-Austrian border; which country the site is in was not checked); none carries a Swiss PI, and no cached article is about a Bregenz site. In the Austrian build all 1776 transmissions have a PI starting with A and no programme name looks foreign (the only names matching ENERGY or Antenne are Austrian stations), so foreign programmes broadcast from Bregenz are not in our data. The register also has no Gossensass site (South Tyrol, Italy). Sender Gossensass (fetched 2026-12-30) has 7 FM rows: 4 with Italian PIs (5201, 5202, 5203, 5404) and 3 with Austrian PIs (A201, A203, AA0A), so the site is Italian and broadcasts Austrian programmes too. Historical Wikipedia-only rule (superseded by the programme identity check in the shared build): a row's ECC follows the country of its PI. A PI whose first digit is the site country's digit gets the site country's ECC; any other digit is looked up in a short list of neighbouring countries in the country configuration (`neighbours`: country, digit, ECC, ETSI source), and that country's ECC is taken; a digit in no list gets no ECC and is counted in the report as `no_ecc_for_pi_digit_X`, nothing is guessed. Italy lists Austria (A, E0), Switzerland (4, E1), France (F, E1) and Slovenia (9, E4); for Gossensass the Italian 5xxx PIs and the Austrian A201, A203, AA0A all get E0, so there is no conflict there. Not yet done for Austria's own configuration (a Swiss, German or Italian PI on an Austrian site would need its neighbour list when Austria's Wikipedia pages are wired; Austria is built from the register, which has no such rows).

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

The German Wikipedia category "Sendeanlage in Dänemark" (depth 1, 11 requests): 9 pages, 6 with FM tables, 32 FM rows, 29 with a PI, 14 distinct PIs (DR, Nova, Radio4 fixed codes; DR P4 regional codes; local codes such as 9619 The Voice and 973F Radio 100). The role is `fill_fields` and it is wired (committed in 9eb8fff): a Wikipedia row that matches exactly one of the 703 transmissions (same frequency, site within 2 km) gives it the PI with ECC E1 (`unverified`, the article revision as source), `erp_w` and `polarization` where the register lacks them, and the station name as programme name. Result of the offline build: 31 of 703 transmissions matched (31 of 32 rows; Pop FM 100.0 MHz Gladsaxe has no official transmission), PI 0 to 28 (4%), 13 distinct PIs, 22 programmes named from Wikipedia (694 programme rows: 672 still carry the licence holder), 2 antenna heights differ from the register (reported, not applied). 5 of the 13 PIs fit an SLKS series (9619, 961C, 9624, 972A, 973F); the other 8 (DR and Nova codes) are in no local-radio series. Radio Browser (296 Danish stations, fetched once on 2026-12-30), unit programme rows of 694: 17 have a candidate (16 by exact name, 1 by shared-PI carry: "Nova fm" from "NOVA"), all of them among the 22 named programmes; the relaxed name tier added nothing and is not used; the carry blocked one group (PI 9204: Radio4, Radio 4, Radio24syv). Export: 9 distinct (ECC, PI) codes, 18 rows with their stream UUIDs. The 5 named programmes without a candidate: DR P4 Süd and DR P4 Ostjütland (the catalogue has "DR P4 Syd" and "DR P4 Østjylland", the German region names do not match), Radio 100 (catalogue: "Radio 100 - Premium"), Radio Update / Kanal Gladsaxe (no catalogue entry), Radio24syv (no catalogue entry). Hand aliases for the first three are proposed, not added. Not done: names of the other 672 programmes (they are licence holders and are not sent to matching), a cross-check of the Wikipedia PIs against a second source. The station spelling variants "Nova fm"/"NOVA" and "Radio 4"/"Radio4" are separate programme rows.

### Estonia: PI sources

The TTJA FM register PDF (2025-07-04) lists about 187 FM rows and no PI. The four PIs come from readings in the TTJA measurement protocol (2026-02-05, PDF pages 11, 27, 29 and 98), so PI covers 4 of about 187 register rows. The English Wikipedia category "Communication towers in Estonia" (7 requests) has 5 pages with no FM table, no frequency and no PI or RDS mention, so it is no longer listed as a source. The Estonian-language Wikipedia was not checked.

### Italy: historical FM-only snapshot

Fetched 2026-12-30: the two articles the owner named, then the whole German category Sendeanlage in Italien (27 pages, 25 downloaded and 2 already cached, 32 requests for the second round including the listing). Unit: FM transmissions. Pages: 16 parsed, 11 skipped (no number in the FM band: Albeins, Eisacktal, Grödnerjoch, ICV, Pizzo Groppera, Portofino, Santa Palomba, Franzensfeste, Meransen, Toblach, Welsberg), 14 with FM rows. Tables: 16 FM tables accepted, 1 FM table rejected (Monte Cavo, columns MHz, Sendername, kW/ERP, no PI), 10 DAB tables rejected (no SId), 11 TV tables. Three tables title the frequency column "Kanal (MHz)" (Monte Serra, Monte Venda, San Silvestro); the unit is dropped from headers, so it reads as the ignored word Kanal (a TV channel number elsewhere) and a dictionary entry would collide with it; the three tables are mapped in `sources/wikipedia/countries/IT.json` by overrides. Result of the offline build (`.cache/it-wiki.sqlite`): 244 transmissions at 14 sites, 190 with PI (54 without), 74 distinct PIs, 110 programmes (spelling variants such as Hitradio Ö3, RAS Hitradio Ö3 and Ö3 are separate programmes; not merged), by PI digit: 168 Italian (5, ECC E0), 21 Austrian (A, ECC E0), 1 Swiss (43A1, RAS Radio Rumantsch at Obervinschgau, ECC E1); no PI is left without ECC. Cross-border: the 21 Austrian-PI transmissions are at 7 South Tyrol sites (Brenner, Flans, Gossensass, Mut, Obervinschgau, Plose, Penegal), with 4 distinct PIs (A201, A203, AA0A, A3DD); all 4 PIs are in the Austrian register build too, but none of these 7 sites is in the Austrian register, so these 21 transmissions are missing there. One PI value was not read as a code (flag pi_not_a_code, not looked at). Fixed on the way: two programme spellings with the same slug ("Rai Radio 1" in Lombardei and "Rai Radio 1 (Lombardei)") produced the same programme id and stopped the build; ids now get a number (tested). The current IT pipeline also includes the two DAB sources above. ECC: Italy PI digit 5, ECC E0, Country Id 5 (Table 3 text "Italy I E0 5").

### Netherlands: first look at the two pages

de Fernsehturm Roermond: 8 FM rows, 5 with PI (8201 to 8204, 851D), ECC E3 (digit 8). The nl mast list has 779 rows with frequency, station and coordinates, no PI; its tables are rejected by the parser (header Frequenties twice), no nl dictionary entry added. No official Dutch source found.

### Kazakhstan, Kosovo, Latvia, Liechtenstein, Luxembourg

Official lists: only Luxembourg has one (ILR PDF, 9 January 2025, 41 FM transmitters, no PI). Wikipedia (2026-12-30): Luxembourg 5 FM rows with PI from 2 of 6 pages, Latvia 29 rows with PI from Fernsehturm Riga (25 with ECC E3, 4 foreign PIs without ECC, 3 rows quarantined), Liechtenstein 6 rows without PI, Kazakhstan none. Stream matching (Radio Browser, 1 request each): Luxembourg 3 of 3 programmes, 7 export rows, 3 codes; Latvia 19 of 29 programmes, 26 export rows, 18 codes (no candidate: Avtoradio Latvija, BBC World Service, Latvijas Radio 4, Radio 9, Radio Mix FM, Radio Skonto, Radio Star FM, Relax FM, Vatikāna Radio, Ретро FM). Commit 43b5822.

### Malta, Moldova, Norway

Malta: no FM site list (MCA publishes frequency plans only); the one transmitter page (Delimara) is a closed shortwave and medium wave station. Moldova: no FM site list; Strășeni TV Mast lists 5 radio frequencies without PI. Norway: national FM was switched off in 2017 (secondary source, not verified); local FM continues (Medietilsynet releases of 10 September and 11 December 2026: content licences to 2031, tender for transmitter licences 2028 to 2031, deadline 15 February 2027); no FM site, PI or SId list found; 4 of the 16 de pages read have no FM table, 12 not read.

### Poland

All 84 pages fetched (91 requests). 380 FM transmissions at 52 sites, 121 programmes; PI on 7 rows only (3F44 RMF FM, 3211, 3233, 3434, 3205, 3399, 3232), all from de Fernsehturm Święty Krzyż, ECC E2. The 59 pl pages list frequency, station and power without PI. Language dictionary `pl.json` and `PL.json` are new; not registered as importer (cli.py), stream matching with the Radio Browser catalogue (1053 stations): 65 of 121 programmes have a candidate, 56 have none (among them Polskie Radio programmes, RMF Maxxx, Radio Eska variants).


### Serbia

All 4 pages of de "Turm in Serbien" fetched (7 requests, no PI on three). Only Fernsehturm Avala has an FM table: 4 rows with PI (D2FF Radio Beograd 1, D2F6 Radio Beograd 2 / 3, D2FA Radio Beograd 202, 5000 Hit FM), ECC E2 on three, none on 5000. Radio Browser RS catalogue 488 stations: 1 of 4 programmes has a candidate (Radio Beograd 202), 1 export FM row. The RATEL FM plan (PDF, Cyrillic: frequency, site, ERP, no PI) is not read. Romania: the 5 en pages have no FM table (no data).

### Russia

Wikipedia sample (8 of 39 pages, 11 requests): only de Fernsehturm Ostankino has an FM table (25 rows, frequency and station, no PI); the other 7 pages have none. The Russian Radio Academy register (radiords.ru, 7 list pages, 139 entries) gives station name, editorial region (federal district), category (4 entries without) and PI, all PI digit 7; no frequency or transmitter. `RussiaImporter` (`ru.py`, `sources/ru-radioacademy.json`) stores each entry as a programme and a `fm_pi_ranges` row, without creating FM transmission rows. The radio export reads exact Russian PI codes from the register with ECC E0. One PI ("771А") was typed with a Cyrillic A and is read as 771A. The register states no source and no reuse terms. Radio Browser RU catalogue 2484 stations: 71 of 139 programmes have a candidate (100 pairs: 82 name, 18 relaxed); name_key drops Cyrillic, so matching runs on a Latin spelling of both sides.
### Italy and the Netherlands: official sources

No downloadable list with PI found. Italy: AGCOM and MIMIT keep national frequency registers as public lookups only. Netherlands: the Antenneregister is a map lookup, no bulk data.

### Netherlands: nl mast list and de pages

The nl mast list and 15 nl mast articles have frequencies and names but no PI. The 17 de pages give 48 FM rows, 14 with PI (8 distinct, ECC E3); 24 of 29 programmes have a stream candidate, 37 export rows, 8 codes (catalogue 1373 stations, no candidate: BNR, NPO Radio Klassiek, Radio M, SubLime FM, Veronica). Spelling variants stay separate programmes (NPO 3 FM and NPO 3FM, Radio538 and Radio 538, Qmusic and Q-Music, RADIONL and RadioNL). Commit 65dd030.

### Italy and the Netherlands: stream matching

Radio Browser catalogue, 1 request each (Italy 1870 stations, Netherlands 1373), no hand aliases. Italy: 71 of 110 programmes have a candidate, 240 export rows, 51 codes (no candidate, among others: Ö1, Ö3, Radio Südtirol, Virgin Radio, Radio Toscana, Radio Maria). Netherlands: see the Netherlands section. Open: hand aliases for unmatched Italian names, merging spelling variants (Hitradio Ö3 and RAS Hitradio Ö3, Radio Italia).

### Germany, France, Finland, Switzerland, Ireland: fetch and offline fill

Fetched 2026-12-30 with the approved limits (2 seconds apart, maxlag 5, cached): Germany 380 pages in the category, 300 requests in two rounds, 223 pages downloaded, 157 not fetched; France 142 pages, 131 downloaded, 11 not fetched, 150 requests; Finland 4 pages, 7 requests; Switzerland 59 pages, 69 requests; Ireland 18 pages, 23 requests. Unit: FM rows. Parsed with the committed parser (fill_rows rule, frequency and exact PI):

| Country | Pages parsed | Pages with FM rows | Wikipedia FM rows | with PI | distinct PI | official rows enriched | rows added | listed for review |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Germany | 223 | 117 | 578 | 526 | 159 | 258 | 245 | 250 |
| France | 131 | 75 | 611 | 0 | 0 | 0 | 0 | 0 |
| Finland | 4 | 3 | 25 | 25 | 19 | 0 | 25 | 13 |
| Switzerland | 59 | 25 | 128 | 113 | 44 | 23 | 90 | 60 |
| Ireland | 18 | 13 | 89 | 0 | 0 | 0 | 0 | 0 |

The fill was run on copies of the earlier official builds (`.cache/<cc>-wiki-fill.sqlite`), because the Finnish and Swiss official data need the PDF reader that is not installed (nothing was installed); Germany, France and Ireland could have been rebuilt from their snapshots, but the same copy method was used for all five. Results: Germany 1405 to 1650 transmissions (distinct PI 244 to 324, programmes 273 to 397, sites 0 to 101, power filled for 256 and polarization for 253 transmissions); Finland 227 to 252 (distinct PI 24 to 43, programmes 29 to 54); Switzerland 111 to 220 (distinct PI 13 to 52, programmes 12 to 55). France and Ireland: the pages list frequency, station and RDS PS but no PI, so under the decided rule nothing matches and nothing is added; the Wikipedia role for these two is no data (611 and 89 rows, none with PI). The "listed for review" rows are transmissions whose frequency is in the official list with another PI or none; because the official lists have no site, the match is by frequency and PI only, so some of these are the same frequency at another site. Radio Browser matching was rerun offline on the filled copies with the catalogues already cached in the official snapshots (no new request; exact name tier and the national ids as in the official importers, no relaxed tier or shared-PI carry because these configurations have none), after clearing the old matches. Unit: programmes with a candidate (status approved or candidate), export FM rows (rows of the stream view with PI and ECC) and export FM codes (distinct ECC and PI): Germany 218 of 273 to 312 of 397 programmes, rows 2840 to 3503, codes 205 to 269; Finland 23 of 29 to 39 of 54, rows 255 to 278, codes 19 to 31; Switzerland 10 of 12 to 37 of 55, rows 150 to 339, codes 11 to 37. France and Ireland gained no programmes, so nothing changed there. Italy and the Netherlands have no cached Radio Browser catalogue (no snapshot of theirs exists), so no stream matching was run for them; it needs one catalogue request per country. Not done: the Germany pages not fetched (157), registering these importers in the build chain end to end (the importer code is wired but only exercised in unit tests and in this offline fill), a rebuild of Germany, France and Ireland from their snapshots.

### Greece and Iceland: Wikipedia fetched

Greece (de, 2026-12-30, 28 requests): Kategorie:Turm in Griechenland lists 19 pages, Kategorie:Sendeanlage in Griechenland 0 pages, the English Category:Radio masts and towers in Greece 0 pages. The 19 pages are lighthouses, towers and ERA-1 Sender and OTE-Fernsehturm; none has a table with a number in the FM band, no page mentions RDS or PI, so 0 FM rows. Iceland (36 requests): de Kategorie:Sendeanlage in Island 0 pages, de Kategorie:Turm in Island 7, en Category:Towers in Iceland 19, 26 pages in all (lighthouses, longwave masts at Eiðar and Hellissandur, buildings); 0 FM rows, no mention of RDS or PI. Iceland ECC E2, Country Id A (Table 3 text: "Iceland ISL E2 A"). Official source for Iceland: two web searches, no page read; they found frequency authorisation tables for mobile networks and RÚV network sizes (Rás 2 about 90 FM transmitters according to English Wikipedia summaries, which conflict between articles), no transmitter list. Not looked at: Icelandic Wikipedia, RÚV's own site.

### Greece: source search

Searched on 2026-12-30 (three web searches, two pages read, one page refused with HTTP 403): no public Greek FM transmitter list with PI or RDS found. The regulator EETT keeps a national radio frequency register and takes applications through its spectrum management system (the mitos.gov.gr procedure page, CC BY-SA, describes the procedure and links no data); its public gov.gr page `https://www.gov.gr/en/org/eett/telepikoinonies/sustema-diakheirises-phasmatos` could not be read (HTTP 403 Forbidden for the fetch tool of the helper agent, not retried; whether a browser can read it is unknown). The English Wikipedia "List of radio stations in Greece" has frequency and station name per city (about 500 FM rows by the summary, not counted), no PI column and no location column, and says official power data is not published. The ECC is E1, Country Id 1 (ETSI TS 101 756 Table 3). Not checked: data.gov.gr itself, the el.wikipedia pages, the ESR decisions (documents about single stations).

### Belgium: stream candidates

Wikipedia is the only source: 28 FM transmissions at 6 sites, 11 with a PI (9 distinct, all starting with 6, ECC E0 verified against ETSI Table 3), 25 programme rows (23 names). Radio Browser matching: 18 of 25 programme rows have a candidate (17 by exact name, 1 by the relaxed tier: Musiq'3). Without a candidate (7 rows): VRT StuBru (catalogue name "Studio Brussel"), Joe FM twice (the catalogue has "Joe" and many JOE variants), La Première and Tipik (two hits each), Vivacité twice (seven regional hits). 6 of the 9 (ECC, PI) pairs reach the radio file. Hand aliases for these rows are proposed but not added.

### BAKOM broadcast licence directory audit

Reviewed the public directory metadata for 240 radio profiles and 1,128 PDF attachments. Opened all 49 FM technical documents identified by title or filename. Of those, 44 contain usable PI values. Two are identical copies of the BNJ annex, and three have no match in the current register: 3FACH, Stadtfilter and GOAT Radio. The other 39 documents contribute 263 unambiguous rows. This count requires matching programme, frequency, normalized site name and Swiss grid coordinates within 100 m. The annex PI is kept as unverified. Regionalisation codes are retained as source evidence.

## ECC verification

Source: ETSI TS 101 756 V2.1.1, page 10, Table 3 (Table 6 on page 12 for the United States), checked on 2026-12-30 against the downloaded PDF. The table lists the DAB country identifier (Country Id) and the ECC. The importers use the first hexadecimal digit of the PI (or of the DAB SId) as that identifier. The PDF does not mention the RDS PI, so "PI nibble equals Country Id" is the RDS convention and is not proven by this document; the RDS standard (IEC 62106) would prove it. The [country resolver](station_ingest/identifiers.py) also uses [IEC 62106-4 Table 2](https://webstore.ansi.org/preview-pages/DS/preview_M316757CURES.pdf#page=15) for FM allocations in the Americas.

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
| Slovenia | 9 | E4 | verified in Table 3; used by the Wikipedia importer |
| Switzerland | 4 | E1 | verified in Table 3; used for FM PI codes starting with 4 |
| United Kingdom | C | E1 | verified against ETSI TS 101 756 Table 3; FM PIs and DAB audio SIds |
| United States | 1 to 9, A, B, D, E | A0 | matches Table 6; US PIs are normally derived from call letters, so A0 is a formal label only (not shown by the PDF) |
| Denmark | 9 | E1 | verified against Table 3 (Denmark, Country Id 9); derived only for the PIs Wikipedia supplies |
| Kazakhstan | D | E3 | verified in the table ("Kazakhstan KAZ E3 D"); no importer |
| Kosovo | 7 | E4 | verified in the table ("Kosovo - E4 7"); no importer; the digit 7 is Luxembourg's with another ECC (E1) |
| Latvia | 9 | E3 | verified in the table ("Latvia LVA E3 9"); no importer |
| Liechtenstein | 9 | E2 | verified in the table ("Liechtenstein LIE E2 9"); no importer |
| Luxembourg | 7 | E1 | verified in the table ("Luxembourg LUX E1 7"); no importer |
| Malta | C | E0 | verified in the table ("Malta MLT E0 C"); no importer |
| Moldova | 1 | E4 | verified in the table ("Moldova MDA E4 1"; the digit 1 is shared with Germany E0 and Greece E1); no importer |
| Norway | F | E2 | verified in the table ("Norway NOR E2 F"; the digit F is shared with Belarus E3, Bosnia and Herzegovina E4 and France E1); no importer |
| Poland | 3 | E2 | verified in the table ("Poland POL E2 3"; the digit 3 is shared with Andorra E0, Macedonia E4, San Marino E1 and Turkey E3); no importer |
| Romania | E | E1 | verified in the table ("Romania ROU E1 E"); no importer |
| Russia | 7 | E0 | verified in the table ("Russian Federation RUS E0 7"); applied by the radio exporter to exact Russian register PIs |
| Serbia | D | E2 | verified in the table ("Serbia SRB E2 D"); no importer registered |
| Spain | E | E2 | verified in the table ("Spain E E2 E"); Canaries E0, no Canary row in the current data; registered |
| Ukraine | 6 | E4 | verified in the table ("Ukraine UKR E4 6"; the digit 6 is shared with Belgium E0 and Finland E1); no importer |
| Greece | 1 | E1 | verified in the table ("Greece GRC E1 1"); no importer |
| Iceland | A | E2 | verified in the table ("Iceland ISL E2 A"); no importer; the digit A is shared with Austria (E0) |
| Italy | 5 | E0 | verified in the table ("Italy I E0 5") |
