const { readFileSync, writeFileSync } = require('node:fs');
const { resolve } = require('node:path');
const initSqlJs = require('../docs/vendor/sql.js/sql-wasm.js');

const root = resolve(__dirname, '..');
const nmhh = 'https://nmhh.hu';
const registers = {
  public: nmhh + '/cikk/185578/URHFM_radioallomasok__orszagos_kozszolgalati_halozatok',
  commercial: nmhh + '/cikk/196119/URHFM_radioallomasok__orszagos_kereskedelmi_halozat',
  local: nmhh + '/cikk/183544/URHFM_radioallomasok__helyi',
  regional: nmhh + '/cikk/185577/URHFM_radioallomasok__korzeti',
};
const countryTable = 'https://www.etsi.org/deliver/etsi_TS/101700_101799/101756/02.01.01_60/ts_101756v020101p.pdf#page=10';
const publicServiceRegister = nmhh + '/cikk/257356/Kozszolgalati_jegyzek_2026';
const regionalDecision = nmhh + '/dokumentum/262871/427_2026_fm_4_radio_kft.pdf#page=15';
const mariaPlayer = 'https://www.mariaradio.hu/MRPlayer.html';
const retrievedOn = '2026-12-30';

const streamMatches = [
  {
    programme: 'kossuth', uuid: '48acbf47-f731-4c22-91b2-385d2fbb76c9', rank: 1,
    stream: 'https://mr-stream.connectmedia.hu/4736/mr1.mp3',
    evidence: 'https://mediaklikk.hu/kossuth/',
    notes: 'Exact match to the primary live URL in the MédiaKlikk player configuration.',
  },
  {
    programme: 'retro', uuid: '98b22cd2-0ec8-4bb1-a5f6-f168de7548b5', rank: 1,
    stream: 'https://icast.connectmedia.hu/5001/live.mp3',
    evidence: 'https://www.retroradio.hu/',
    notes: 'Radio Browser links the official website. The stream response identifies itself as Retro Radio.',
  },
  {
    programme: 'bajai', uuid: '68d7bfb0-bab1-43dd-8501-30c544fbbf29', rank: 1,
    stream: 'https://s03.diazol.hu:7002/live.mp3',
    evidence: 'https://bajairadio.hu/elo-adas',
    notes: 'The stream headers identify Bajai Radio and link bajairadio.hu.',
  },
  {
    programme: 'radio-7', uuid: '9629f94a-0601-11e8-ae97-52543be04c81',
    stream: 'http://netradio.radio7.hu:8300/stream.mp3',
    evidence: 'https://www.radio7.hu/',
    notes: 'The Radio Browser stream uses a Radio 7 subdomain. The current official player uses https://a9.asurahosting.com/listen/radio7/radio.mp3. The two feeds were not confirmed equivalent.',
  },
  {
    programme: 'maria', uuid: '9627fc3e-0601-11e8-ae97-52543be04c81',
    stream: 'http://honlap.mariaradio.hu:8000/mr',
    evidence: mariaPlayer,
    notes: 'The directory uses the broadcaster’s legacy hostname. The official Budapest player uses https://stream.mariaradio.hu:8000/mr. The two endpoints were not confirmed equivalent.',
  },
];

const rows = [
  {
    programme: 'kossuth', name: 'Kossuth Rádió', site: 'budapest-omk',
    siteLabel: 'Budapest', siteName: 'Budapest OMK', mhz: '107,8', pi: 'B203', polarity: 'H',
    register: 'public', locator: 'Kossuth Rádió, row 7',
    plan: {
      url: 'https://www.parlament.hu/irom39/03294/03294.pdf#page=264',
      locator: 'Table 5, Budapest 107.8 MHz, historical network data',
      watts: 83176, originalErp: '83,176 kW',
    },
  },
  {
    programme: 'kossuth', name: 'Kossuth Rádió', site: 'kabhegy-kossuth',
    siteLabel: 'Kabhegy', mhz: '107,2', pi: 'B203', polarity: 'H',
    register: 'public', locator: 'Kossuth Rádió, row 14',
  },
  {
    programme: 'retro', name: 'RETRO Rádió', site: 'kabhegy-retro',
    siteLabel: 'Kab-hegy', mhz: '100,5', pi: 'B208', polarity: 'H',
    register: 'commercial', locator: 'Row 6',
    plan: {
      url: nmhh + '/dokumentum/171822/orszagos_kereskedelmi_frekvencia_palyazati_felhivas.pdf#page=55',
      locator: 'Page 55, row 6', watts: 100000, originalErp: '100 kW',
      latitude: [47, 3, 0], longitude: [17, 39, 0],
    },
  },
  {
    programme: 'bajai', name: 'Bajai Rádió', site: 'baja',
    siteLabel: 'Baja', mhz: '89,8', pi: 'B029', polarity: 'V',
    register: 'local', locator: 'Row 3',
  },
  {
    programme: 'radio-7', name: 'Rádió 7', site: 'hodmezovasarhely',
    siteLabel: 'Hódmezővásárhely', mhz: '97,6', pi: 'B3BB', polarity: 'V',
    register: 'local', locator: 'Row 31',
    plan: {
      url: nmhh + '/cikk/238776/Hodmezovasarhely_976_MHz__a_Mediatanacs_2582023_IV_24_szamu_hatarozata_alapjan_palyaztatasra_kerulo_mediaszolgaltatasi_lehetoseg_frekvenciaterve',
      locator: '2023 frequency plan, Hódmezővásárhely 97.6 MHz',
      watts: 794, originalErp: '794 W', latitude: [46, 24, 52], longitude: [20, 20, 24],
    },
  },
  {
    programme: 'maria', name: 'Mária Rádió', site: 'budapest-maria',
    siteLabel: 'Budapest', mhz: '88,8', pi: 'B3CC', polarity: 'H',
    register: 'regional', locator: 'Row 5',
    plan: {
      url: nmhh + '/dokumentum/168448/pf_budapest_888_mhz.pdf#page=59',
      locator: 'Page 59, Budapest 88.8 MHz', watts: 110, originalErp: '110 W',
      latitude: [47, 29, 32], longitude: [18, 58, 49],
    },
  },
  {
    programme: 'maria-regio', name: 'Mária Rádió Régió', site: 'varpalota',
    siteLabel: 'Várpalota', mhz: '90', pi: 'B7CC', polarity: 'V',
    register: 'regional', locator: 'Row 120',
    plan: {
      url: nmhh + '/dokumentum/230954/palyazati_felhivas__Varpalota_90_0_MHz.pdf#page=80',
      locator: 'Page 80, appendix 2', watts: 70, originalErp: '70 W',
      latitude: [47, 11, 56], longitude: [18, 7, 52],
    },
  },
];

function decimalDegrees([degrees, minutes, seconds]) {
  return degrees + minutes / 60 + seconds / 3600;
}

function dms([degrees, minutes, seconds]) {
  return `${degrees}°${minutes}′${seconds}″`;
}

async function build() {
  const SQL = await initSqlJs();
  const db = new SQL.Database();
  try {
    db.exec(readFileSync(resolve(root, 'schema.sql'), 'utf8'));
    db.run('BEGIN');
    let sourceCount = 0;
    function source(type, id, field, value, url, locator, sourceType = 'authority', evidence = 'assignment') {
      sourceCount += 1;
      db.run(`INSERT INTO record_sources (
        source_ref_id, record_type, record_id, field_name, source_value, source_type,
        evidence_type, source_url, retrieved_on, locator
      ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      [`hu-pilot-${sourceCount}`, type, id, field, value, sourceType, evidence, url, retrievedOn, locator]);
    }

    const programmes = new Set();
    for (const row of rows) {
      const programmeId = `hu-${row.programme}`;
      const siteId = `hu-${row.site}`;
      const frequencyHz = Math.round(Number(row.mhz.replace(',', '.')) * 1_000_000);
      const transmissionId = `${siteId}-${frequencyHz}`;
      const registerUrl = registers[row.register];
      const plan = row.plan;

      if (!programmes.has(programmeId)) {
        db.run("INSERT INTO programmes (programme_id, name, country_code) VALUES (?, ?, 'HU')",
          [programmeId, row.name]);
        const nameLocator = row.register === 'public' ? 'Kossuth Rádió section heading' : row.locator;
        source('programme', programmeId, 'name', row.name, registerUrl, nameLocator);
        programmes.add(programmeId);
      }

      db.run(`INSERT INTO transmitter_sites
        (site_id, name, country_code, latitude_deg, longitude_deg) VALUES (?, ?, 'HU', ?, ?)`,
      [siteId, row.siteName ?? row.siteLabel, plan?.latitude ? decimalDegrees(plan.latitude) : null,
        plan?.longitude ? decimalDegrees(plan.longitude) : null]);
      source('transmitter_site', siteId, 'name', row.siteLabel, registerUrl, row.locator);
      if (row.siteName) {
        source('transmitter_site', siteId, 'name', row.siteName, publicServiceRegister,
          'Kossuth Rádió, terrestrial FM, Budapest 107.8 MHz');
      }

      db.run(`INSERT INTO fm_transmissions (
        transmission_id, programme_id, site_id, frequency_hz, pi, ecc, ecc_origin,
        pi_verification, erp_max_w, polarization, status
      ) VALUES (?, ?, ?, ?, ?, 0xE0, 'derived', 'verified', ?, ?, 'active')`,
      [transmissionId, programmeId, siteId, frequencyHz, Number.parseInt(row.pi, 16),
        plan?.watts ?? null, row.polarity]);
      for (const [field, value] of Object.entries({
        frequency_hz: `${row.mhz} MHz`, pi: row.pi, polarization: row.polarity,
        status: 'Listed with a valid radio licence',
      })) {
        source('fm_transmission', transmissionId, field, value, registerUrl, row.locator);
      }
      source('fm_transmission', transmissionId, 'ecc', 'E0', countryTable,
        'Page 10, Table 1, Hungary, PI country nibble B', 'standard', 'derived');

      if (plan) {
        source('fm_transmission', transmissionId, 'erp_max_w', plan.originalErp, plan.url,
          `${plan.locator}, maximum ERP`);
      }
      if (plan?.latitude) {
        const locator = `${plan.locator}, internationally coordinated site`;
        source('transmitter_site', siteId, 'latitude_deg', dms(plan.latitude), plan.url, locator);
        source('transmitter_site', siteId, 'longitude_deg', dms(plan.longitude), plan.url, locator);
      }
    }

    source('programme', 'hu-maria-regio', null,
      'Carries its own daily programme from 17:50 to 19:50 and carries Mária Rádió during the other 22 hours.',
      regionalDecision, 'Decision 427/2026, page 15, sections 5.2 and 5.4–5.7');
    db.run("UPDATE programmes SET website_url = ? WHERE programme_id = 'hu-maria-regio'", [mariaPlayer]);
    source('programme', 'hu-maria-regio', 'website_url', mariaPlayer, mariaPlayer,
      'Official player, Zalaegerszeg selector', 'broadcaster', 'reported');
    source('programme', 'hu-maria-regio', null, 'https://stream.mariaradio.hu:8000/mr_zalaegerszeg',
      mariaPlayer, 'Official player, Zalaegerszeg selector and stream configuration', 'broadcaster', 'reported');
    for (const match of streamMatches) {
      db.run(`INSERT INTO stream_matches (
        programme_id, radio_browser_uuid, rank, status, reviewed_on, evidence_url, stream_url, notes
      ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)`,
      [`hu-${match.programme}`, match.uuid, match.rank ?? null, match.rank ? 'approved' : 'candidate',
        retrievedOn, match.evidence, match.stream, match.notes]);
    }
    db.run('COMMIT');
    if (db.exec('PRAGMA foreign_key_check').length) throw new Error('Invalid foreign key');
    writeFileSync(resolve(root, 'docs/vox-station-db.sqlite'), db.export());
  } finally {
    db.close();
  }
}

build().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
