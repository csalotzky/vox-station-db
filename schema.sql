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

CREATE TABLE stream_matches (
    programme_id TEXT NOT NULL REFERENCES programmes,
    radio_browser_uuid TEXT NOT NULL,
    rank INTEGER,
    status TEXT NOT NULL,
    reviewed_on TEXT,
    evidence_url TEXT,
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
