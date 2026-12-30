# Station data model

The first release maps FM RDS `(ECC, PI)` to Radio Browser station UUIDs. The build also keeps transmitter and site details for a future DX feature.

## Storage

| Data | Format |
| --- | --- |
| Source lists | Keep official sources and direct Wikipedia category links in [PI-SOURCES.md](PI-SOURCES.md). |
| Imported and normalized records | Build a single SQLite database locally. It supports joins across programmes, frequencies, sites, and UUIDs. Country codes allow country-level imports and exports. |
| Curated Radio Browser matches | Keep `stream_matches` and any `fm_lookup_preferences` as CSVs in Git. Preserve stable programme IDs so a reimport can reuse approved and rejected matches. |
| Radio release | Export the lookup rows as CSV for the generator, then publish the compact binary described in the [README](README.md). |

## Tables

Fields are required unless marked optional. Text IDs are stable across builds. Country codes are ISO 3166-1 alpha-2, with `XK` for Kosovo. Coordinates are WGS 84 decimal degrees and should be present as a pair.

### `programmes`

One row per broadcast programme or independently streamable regional feed.

| Field | Type | Meaning |
| --- | --- | --- |
| `programme_id` | Text | Primary key. |
| `name` | Text | Canonical on-air programme name. |
| `country_code` | Text | Programme country. |
| `region` | Text, optional | Regional feed name or service area. |
| `aliases` | JSON array of text | Alternate programme names used for matching. Use an empty array when none are known. |
| `website_url` | Text, optional | Official programme or broadcaster page. |

### `fm_transmissions`

One row per programme, frequency, site and known PI variant. A switched PI can have its own row and point to the regional programme when the source identifies it.

| Field | Type | Meaning |
| --- | --- | --- |
| `transmission_id` | Text | Primary key. |
| `programme_id` | Text | References `programmes`. |
| `site_id` | Text, optional | References `transmitter_sites`. |
| `frequency_hz` | Integer | Nominal FM frequency in Hz. |
| `pi` | Integer, optional | Exact unsigned 16-bit RDS PI. Display as four hexadecimal digits. |
| `ecc` | Integer, optional | Unsigned 8-bit RDS Extended Country Code. Display as two hexadecimal digits. |
| `ecc_origin` | Text, optional | `reported` when supplied by a source, `derived` when assigned from the programme country and PI using the RDS allocation table. Empty when ECC is unknown. |
| `pi_role` | Text, optional | `main`, `switched`, or `unknown` when an exact PI is present. |
| `pi_verification` | Text, optional | `unverified`, `verified`, or `conflicting` for the PI assignment to this programme and transmission. Empty when PI is unknown. |
| `rds_ps` | Text, optional | RDS Programme Service name as published. |
| `erp_w` | Real, optional | Effective radiated power in watts. |
| `erp_max_w` | Real, optional | Maximum ERP in watts from a frequency plan or licence. |
| `polarization` | Text, optional | `horizontal`, `vertical`, `mixed`, or `circular` when known. |
| `antenna_height_agl_m` | Real, optional | Height of this transmitting antenna above ground in metres. |
| `status` | Text | `active`, `former`, or `unknown`. |

### `transmitter_sites`

| Field | Type | Meaning |
| --- | --- | --- |
| `site_id` | Text | Primary key. |
| `name` | Text | Transmitter site name. |
| `locality` | Text, optional | Nearby town or locality. |
| `country_code` | Text | Country where the transmitter is located. |
| `latitude_deg` | Real, optional | Latitude in decimal degrees, north positive. |
| `longitude_deg` | Real, optional | Longitude in decimal degrees, east positive. |
| `elevation_m` | Real, optional | Site elevation above mean sea level in metres. |

### `fm_pi_ranges`

Keep published PI ranges even when they identify a network rather than a programme. A range such as `9v75` is an allocation. A confirmed transmitted PI belongs in `fm_transmissions`.

| Field | Type | Meaning |
| --- | --- | --- |
| `range_id` | Text | Primary key. |
| `country_code` | Text | Country that issued the allocation. |
| `network_name` | Text | Network or allocation name as published. |
| `pi_pattern` | Text | PI range notation as published. |
| `programme_id` | Text, optional | References `programmes` when a programme is known. |

### `record_sources`

Link every imported programme, FM transmission, site, and range to its evidence. Store separate field-level references when values come from different sources or disagree. Retain the Wikipedia revision URL when available.

| Field | Type | Meaning |
| --- | --- | --- |
| `source_ref_id` | Text | Deterministic primary key derived from the record, field, source URL and locator. |
| `record_type` | Text | `programme`, `fm_transmission`, `transmitter_site`, or `fm_pi_range`. |
| `record_id` | Text | ID of the referenced record, validated against `record_type` during import. |
| `field_name` | Text, optional | Field supported by this evidence, such as `pi`, `ecc`, or `latitude_deg`. Empty for a whole-record reference. |
| `source_value` | Text, optional | Value as published or decoded, before normalization. Store it for field-level references, including competing values. |
| `source_type` | Text | `authority`, `broadcaster`, `network_operator`, `wikipedia`, `reception_log`, or `standard`. |
| `evidence_type` | Text | `assignment` for a published allocation, `observation` for a received signal, `reported` for other published values, or `derived` for a calculated value such as ECC. |
| `source_url` | Text | URL of the source document, file, or article revision. |
| `retrieved_on` | Date text | Date fetched in `YYYY-MM-DD` format. |
| `observed_on` | Date text, optional | Date of the reception measurement in `YYYY-MM-DD` format, when known. |
| `locator` | Text, optional | Page, sheet, section, or row that identifies the evidence. |

### PI verification

Treat Wikipedia-only PI assignments as `unverified`. Confirm them against an applicable authority, broadcaster, or network-operator record, or against an independent FM reception that identifies the programme and frequency. Articles that repeat the same upstream record count as one source.

Check whether disagreements come from different dates, regional feeds, or switched PI codes. Keep the competing values and mark unresolved assignments as `conflicting`. An official assignment records what was authorized. A reception log records what was heard at a particular time.

### `stream_matches`

| Field | Type | Meaning |
| --- | --- | --- |
| `programme_id` | Text | References `programmes`. Part of the primary key. |
| `radio_browser_uuid` | UUID text | Radio Browser station UUID. Part of the primary key. |
| `rank` | Integer, optional | Preference within the programme. Lower is preferred. Required for approved matches. |
| `status` | Text | `candidate`, `approved`, or `rejected`. |
| `reviewed_on` | Date text, optional | Date of the latest review in `YYYY-MM-DD` format. |
| `evidence_url` | Text, optional | Official station page or stream used to verify the match. |
| `stream_url` | Text, optional | Resolved Radio Browser stream URL at the time of review. |
| `notes` | Text, optional | Evidence or explanation for the decision. |

### `fm_lookup_preferences`

Add a row when a reviewed preference exists between programmes that share a lookup key.

| Field | Type | Meaning |
| --- | --- | --- |
| `ecc` | Integer | Unsigned 8-bit ECC. Part of the primary key. |
| `pi` | Integer | Unsigned 16-bit PI. Part of the primary key. |
| `programme_id` | Text | References `programmes`. Part of the primary key. |
| `rank` | Integer | Unique preference within the `(ECC, PI)` pair. Lower is preferred. |

## Radio Browser matching

1. During the build, look up candidates using the programme name, aliases, and country. Compare the region when multiple feeds share a name.
2. Verify candidates against the broadcaster's published stream or other evidence identifying the programme carried by the endpoint. Use the equivalence checks below when the URLs differ.
3. Record approvals and rejections in the curated CSV. Assign a unique rank within each programme's approved matches so the preferred stream sorts first.
4. Build FM lookup rows from exact PI and ECC pairs with a verified PI assignment and an approved UUID match. Skip former transmissions. Within each key, order programmes by reviewed lookup preference, with unranked programmes following in stable ID order. Order each programme's UUIDs by match rank. Deduplicate identical `(ECC, PI, UUID)` rows while preserving that order, and flag unreviewed collisions across programmes.
5. On the radio, resolve the selected UUID through Radio Browser to get the current stream URL. A changed URL can then be picked up without rebuilding the PI table.

### Stream equivalence

One programme can have several stream URLs and Radio Browser UUIDs. Relays, HTTPS proxies, and different encodings or bitrates can carry the same programme feed. Review and rank each UUID independently.

Approve a match between different stream URLs when at least one of these checks establishes that they carry the same programme feed:

- The URLs resolve to the same audio endpoint after following redirects or playlist links.
- The broadcaster or its streaming provider identifies the endpoints as alternate URLs or relays for the same feed.
- The endpoints publish matching programme metadata across multiple consecutive transitions. Allow for stream delay. For stations with regional opt-outs, verify the match during the opt-out as well.

A matching station name, hostname, successful response, or single track is insufficient on its own. Record the evidence and review date. Keep the match as `candidate` while the equivalence is unresolved.

For Rádió 7, Radio Browser lists `http://netradio.radio7.hu:8300/stream.mp3`. The [official player](https://www.radio7.hu/) uses `https://a9.asurahosting.com/listen/radio7/radio.mp3`. Both URLs respond with MP3, and their relationship is unverified. Keep the Radio Browser match as `candidate` until there is evidence that both carry the same feed.

## Data for DX

Keep each frequency and site association even when many transmitters share the same PI. A future receiver can use the tuned frequency, PI, and ECC to find candidate transmitters. Given the receiver location and the site coordinates, it can calculate distance and bearing. ERP, polarization, and antenna height are available for ranking when the source supplies them. A later extension can store antenna radiation patterns per transmission.

Several transmitters can share all three lookup values. The DX view should retain those candidates and their evidence. Distance and power can inform the ranking, especially when the receiver has a location fix.

## DAB+

| Table | Fields |
| --- | --- |
| dab_ensembles | ensemble_id, country_code, name, operator, eid |
| dab_transmitters | transmitter_id, ensemble_id, site_id, channel, frequency_hz, erp_max_w, polarization |
| dab_services | service_id, ensemble_id, programme_id, name, operator, service_type, sid, ecc, bitrate_kbps, additional_services |

The internal ensemble key links services to all multiplex transmitters. The optional broadcast EId must come from an explicit source. Sites use the shared transmitter table, including its coordinates. ERP is stored in watts and frequencies in hertz. The service table stores audio SIds as 16-bit values and standalone data SIds as 32-bit values. The additional services field holds JSON with the source's PAD and other service indicators. Missing source values remain NULL. Field provenance is in record_sources.

FM and DAB reuse a programme when the official programme name and broadcaster agree or a reviewed name mapping identifies the same feed. Regional variants keep distinct programmes. Both technologies use the programme's stream_matches records and their existing review states.

The radio export includes audio only, with a sourced 16-bit SId, ECC and an eligible stream match. When FM and DAB share an ECC, code and UUID, the binary uses both source bits on one row.
