PRAGMA foreign_keys = ON;
PRAGMA user_version = 1;

CREATE TABLE programmes (
    programme_id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    country_code TEXT NOT NULL,
    region TEXT,
    aliases TEXT NOT NULL DEFAULT '[]',
    website_url TEXT
);

CREATE TABLE transmitter_sites (
    site_id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    locality TEXT,
    country_code TEXT NOT NULL,
    latitude_deg REAL,
    longitude_deg REAL,
    elevation_m REAL
);

CREATE TABLE fm_transmissions (
    transmission_id TEXT PRIMARY KEY NOT NULL,
    programme_id TEXT NOT NULL REFERENCES programmes,
    site_id TEXT REFERENCES transmitter_sites,
    frequency_hz INTEGER NOT NULL,
    pi INTEGER,
    ecc INTEGER,
    ecc_origin TEXT,
    pi_role TEXT,
    pi_verification TEXT,
    rds_ps TEXT,
    erp_w REAL,
    erp_max_w REAL,
    polarization TEXT,
    antenna_height_agl_m REAL,
    status TEXT NOT NULL
);

CREATE TABLE fm_pi_ranges (
    range_id TEXT PRIMARY KEY NOT NULL,
    country_code TEXT NOT NULL,
    network_name TEXT NOT NULL,
    pi_pattern TEXT NOT NULL,
    programme_id TEXT REFERENCES programmes
);

CREATE TABLE record_sources (
    source_ref_id TEXT PRIMARY KEY NOT NULL,
    record_type TEXT NOT NULL,
    record_id TEXT NOT NULL,
    field_name TEXT,
    source_value TEXT,
    source_type TEXT NOT NULL,
    evidence_type TEXT NOT NULL,
    source_url TEXT NOT NULL,
    retrieved_on TEXT NOT NULL,
    observed_on TEXT,
    locator TEXT
);

CREATE INDEX record_sources_record ON record_sources (record_type, record_id);

CREATE TABLE stream_matches (
    programme_id TEXT NOT NULL REFERENCES programmes,
    radio_browser_uuid TEXT NOT NULL,
    rank INTEGER,
    status TEXT NOT NULL,
    reviewed_on TEXT,
    evidence_url TEXT,
    stream_url TEXT,
    notes TEXT,
    PRIMARY KEY (programme_id, radio_browser_uuid)
);

CREATE TABLE fm_lookup_preferences (
    ecc INTEGER NOT NULL,
    pi INTEGER NOT NULL,
    programme_id TEXT NOT NULL REFERENCES programmes,
    rank INTEGER NOT NULL,
    PRIMARY KEY (ecc, pi, programme_id),
    UNIQUE (ecc, pi, rank)
);

CREATE VIEW fm_overview AS
SELECT fm.transmission_id, programme.name AS programme_name, site.name AS site_name,
       programme.country_code, fm.frequency_hz, fm.pi, fm.ecc, fm.polarization,
       fm.erp_w, fm.erp_max_w, site.latitude_deg, site.longitude_deg, fm.pi_verification
FROM fm_transmissions AS fm
JOIN programmes AS programme USING (programme_id)
LEFT JOIN transmitter_sites AS site USING (site_id);

CREATE VIEW fm_transmission_sources AS
SELECT fm.transmission_id, programme.name AS programme_name, site.name AS site_name,
       programme.country_code, fm.frequency_hz, fm.pi, fm.pi_verification,
       source.record_type, source.field_name, source.source_value, source.source_type,
       source.evidence_type, source.source_url, source.locator, source.retrieved_on
FROM fm_transmissions AS fm
JOIN programmes AS programme USING (programme_id)
LEFT JOIN transmitter_sites AS site USING (site_id)
JOIN record_sources AS source ON
    (source.record_type = 'fm_transmission' AND source.record_id = fm.transmission_id)
    OR (source.record_type = 'programme' AND source.record_id = programme.programme_id)
    OR (source.record_type = 'transmitter_site' AND source.record_id = site.site_id);

CREATE VIEW fm_stream_matches AS
SELECT fm.programme_name, fm.site_name, fm.country_code, fm.frequency_hz, fm.pi, fm.ecc,
       match.radio_browser_uuid, COALESCE(match.status, 'unmatched') AS status,
       match.stream_url,
       'https://www.radio-browser.info/history/' || match.radio_browser_uuid AS radio_browser_url,
       COALESCE(match.evidence_url, programme.website_url) AS evidence_url,
       match.reviewed_on, match.notes
FROM fm_overview AS fm
JOIN fm_transmissions AS transmission USING (transmission_id)
JOIN programmes AS programme USING (programme_id)
LEFT JOIN stream_matches AS match USING (programme_id);
