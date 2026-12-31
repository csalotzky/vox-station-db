import { cellText, listTables, openTable, pageSize, parsePi, sourceLink } from './viewer-data.mjs';

const fileInput = document.querySelector('#database');
const fileStatus = document.querySelector('#file-status');
const errorMessage = document.querySelector('#error');
const tableSelect = document.querySelector('#table');
const countrySelect = document.querySelector('#country');
const piInput = document.querySelector('#pi');
const piHelp = document.querySelector('#pi-help');
const verificationSelect = document.querySelector('#verification');
const verificationLabel = document.querySelector('#verification-label');
const resultStatus = document.querySelector('#result-status');
const previous = document.querySelector('#previous');
const next = document.querySelector('#next');
const results = document.querySelector('#results-table');
const tableScroll = document.querySelector('.table-scroll');
const pageParams = new URLSearchParams(location.search);

let sqlitePromise;
let db;
let tables = [];
let table;
let offset = 0;
let columnFilters = {};
let sort;
let filterTimer;

function setError(message = '') {
  errorMessage.textContent = message;
  errorMessage.hidden = !message;
}

function fillSelect(select, values, placeholder) {
  select.replaceChildren(new Option(placeholder, ''), ...values.map(value => new Option(value, value)));
  select.disabled = values.length === 0;
}

function clearResults(message) {
  resultStatus.textContent = message;
  results.tBodies[0].replaceChildren();
  results.hidden = true;
  previous.disabled = true;
  next.disabled = true;
}

function renderPage() {
  if (!table) {
    clearResults('No table selected.');
    return;
  }

  let pi;
  try {
    pi = parsePi(piInput.value);
    piHelp.textContent = '';
    piInput.removeAttribute('aria-invalid');
  } catch (error) {
    piHelp.textContent = error.message;
    piInput.setAttribute('aria-invalid', 'true');
    clearResults('Invalid PI filter.');
    return;
  }

  try {
    const { rows, total } = table.readPage({
      country: countrySelect.value,
      pi,
      verification: verificationSelect.value,
      columns: columnFilters,
      sort,
    }, offset);

    const body = document.createDocumentFragment();
    for (const row of rows) {
      const tr = document.createElement('tr');
      row.forEach((value, index) => {
        const td = tr.insertCell();
        const label = cellText(table.columns[index], value);
        const href = sourceLink(value);
        if (href) {
          const link = document.createElement('a');
          link.href = href;
          link.target = '_blank';
          link.rel = 'noopener noreferrer';
          link.textContent = label;
          td.append(link);
        } else {
          td.textContent = label;
        }
      });
      body.append(tr);
    }

    results.tBodies[0].replaceChildren(body);
    results.hidden = false;
    tableScroll.scrollTop = 0;
    const filtered = countrySelect.value || pi !== null || verificationSelect.value
      || Object.values(columnFilters).some(Boolean);
    resultStatus.textContent = total
      ? `${offset + 1}–${offset + rows.length} of ${total.toLocaleString()} rows`
      : (filtered ? 'No matching rows.' : 'No rows in this table.');
    previous.disabled = offset === 0;
    next.disabled = offset + pageSize >= total;
  } catch (error) {
    clearResults(`Unable to read rows. ${error.message}`);
  }
}

function selectTable() {
  table = undefined;
  offset = 0;
  columnFilters = {};
  sort = undefined;
  clearTimeout(filterTimer);
  fillSelect(countrySelect, [], 'All');
  fillSelect(verificationSelect, [], 'All');
  verificationLabel.textContent = 'Verification';
  piInput.value = '';
  piInput.disabled = true;
  piHelp.textContent = '';
  piInput.removeAttribute('aria-invalid');

  if (!tableSelect.value) {
    clearResults(tables.length ? 'No table selected.' : 'This database has no tables.');
    return;
  }

  try {
    table = openTable(db, tableSelect.value, tables);
    fillSelect(countrySelect, table.countries, 'All');
    const linkedCountry = pageParams.get('country');
    if (table.countries.includes(linkedCountry)) countrySelect.value = linkedCountry;
    fillSelect(verificationSelect, table.verificationStates, 'All');
    verificationLabel.textContent = table.verificationLabel;
    piInput.disabled = !table.hasPi;

    const head = document.createElement('tr');
    const filterRow = document.createElement('tr');
    filterRow.className = 'column-filters';
    for (const column of table.columns) {
      const th = document.createElement('th');
      th.scope = 'col';
      th.setAttribute('aria-sort', 'none');
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'sort';
      button.dataset.column = column;
      button.textContent = column;
      const arrow = document.createElement('span');
      arrow.className = 'sort-arrow';
      arrow.ariaHidden = 'true';
      button.append(arrow);
      th.append(button);
      head.append(th);

      const filterCell = document.createElement('th');
      const input = document.createElement('input');
      input.type = 'text';
      input.dataset.column = column;
      input.placeholder = 'Contains';
      input.autocomplete = 'off';
      input.spellcheck = false;
      input.setAttribute('aria-label', `Filter ${column}`);
      filterCell.append(input);
      filterRow.append(filterCell);
    }
    results.tHead.replaceChildren(head, filterRow);
    renderPage();
    // The second header row sticks right below the first
    results.style.setProperty('--head-height', `${head.offsetHeight}px`);
  } catch (error) {
    clearResults(`Unable to open table. ${error.message}`);
  }
}

async function loadDatabase(label, readBytes) {
  setError();
  const previousStatus = fileStatus.textContent;
  fileStatus.textContent = `Opening ${label}…`;
  fileInput.disabled = true;
  let loadedDatabase;
  try {
    const bytes = new Uint8Array(await readBytes());
    const header = new TextDecoder().decode(bytes.subarray(0, 16));
    if (header !== 'SQLite format 3\0') throw new Error('Choose a valid SQLite database file.');

    const SQL = await (sqlitePromise ??= window.initSqlJs({
      locateFile: filename => new URL(`./vendor/sql.js/${filename}`, import.meta.url).href,
    }).catch(error => {
      sqlitePromise = undefined;
      throw error;
    }));
    loadedDatabase = new SQL.Database(bytes);
    loadedDatabase.run('PRAGMA trusted_schema = OFF; PRAGMA query_only = ON;');
    const loadedTables = listTables(loadedDatabase);

    db?.close();
    db = loadedDatabase;
    loadedDatabase = undefined;
    tables = loadedTables;
    fileStatus.textContent = label;
    fillSelect(tableSelect, tables, 'Select a table');
    tableSelect.value = [pageParams.get('table'), 'fm_overview', 'fm_transmissions']
      .find(name => tables.includes(name))
      ?? tables[0] ?? '';
    selectTable();
  } catch (error) {
    loadedDatabase?.close();
    fileStatus.textContent = previousStatus;
    setError(`Could not open ${label}. ${error.message}`);
    if (!db) clearResults('Database unavailable.');
  } finally {
    fileInput.value = '';
    fileInput.disabled = false;
  }
}

if (pageParams.get('local') === '1') {
  fileInput.closest('.file-picker').hidden = false;
  fileStatus.textContent = 'Open a local SQLite file to browse its tables.';
  fileInput.addEventListener('change', () => {
    const [file] = fileInput.files;
    if (file) void loadDatabase(file.name, () => file.arrayBuffer());
  });
} else {
  void loadDatabase('Published database', async () => {
    const databaseUrl = new URL('./vox-station-db.sqlite.gz', import.meta.url);
    databaseUrl.search = new URL(import.meta.url).search;
    const response = await fetch(databaseUrl, { cache: 'no-store' });
    if (!response.ok) throw new Error(`Download returned HTTP ${response.status}.`);
    const payload = await response.arrayBuffer();
    const [first, second] = new Uint8Array(payload, 0, Math.min(2, payload.byteLength));
    if (first !== 0x1f || second !== 0x8b) return payload;
    const sqlite = new Blob([payload]).stream().pipeThrough(new DecompressionStream('gzip'));
    return new Response(sqlite).arrayBuffer();
  });
}

tableSelect.addEventListener('change', selectTable);
for (const [control, event] of [[countrySelect, 'change'], [piInput, 'input'], [verificationSelect, 'change']]) {
  control.addEventListener(event, () => {
    offset = 0;
    renderPage();
  });
}
results.tHead.addEventListener('click', event => {
  const button = event.target.closest('button.sort');
  if (!button || !table) return;
  const column = button.dataset.column;
  sort = { column, descending: sort?.column === column && !sort.descending };
  for (const header of results.tHead.querySelectorAll('button.sort')) {
    const mark = header.dataset.column === column ? (sort.descending ? 'descending' : 'ascending') : 'none';
    header.parentElement.setAttribute('aria-sort', mark);
    header.querySelector('.sort-arrow').textContent = mark === 'none' ? '' : (sort.descending ? ' ▼' : ' ▲');
  }
  offset = 0;
  renderPage();
});
results.tHead.addEventListener('input', event => {
  const input = event.target.closest('input[data-column]');
  if (!input || !table) return;
  columnFilters = { ...columnFilters, [input.dataset.column]: input.value };
  clearTimeout(filterTimer);
  filterTimer = setTimeout(() => {
    offset = 0;
    renderPage();
  }, 200);
});
previous.addEventListener('click', () => {
  offset = Math.max(0, offset - pageSize);
  renderPage();
});
next.addEventListener('click', () => {
  offset += pageSize;
  renderPage();
});
