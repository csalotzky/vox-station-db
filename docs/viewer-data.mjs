export const pageSize = 100;

function quoteIdentifier(name) {
  return '"' + name.replaceAll('"', '""') + '"';
}

function query(db, sql, parameters = []) {
  return db.exec(sql, parameters)[0]?.values ?? [];
}

export function listTables(db) {
  return query(db, `
    SELECT name FROM sqlite_schema
    WHERE type IN ('table', 'view') AND name NOT GLOB 'sqlite_*'
    ORDER BY name COLLATE NOCASE
  `).flat();
}

function describeTable(db, name) {
  if (!name) return [];
  return query(db, `PRAGMA table_info(${quoteIdentifier(name)})`).map(
    ([, column, , , , primaryKeyOrder]) => ({ name: column, primaryKeyOrder }),
  );
}

function columnNamed(columns, name) {
  return columns.find(column => column.name.toLowerCase() === name)?.name;
}

function countryExpression(db, tables, columns) {
  const country = columnNamed(columns, 'country_code');
  if (country) return `entry.${quoteIdentifier(country)}`;

  const references = [];
  for (const [tableName, key] of [['programmes', 'programme_id'], ['transmitter_sites', 'site_id']]) {
    const table = tables.find(name => name.toLowerCase() === tableName);
    const localKey = columnNamed(columns, key);
    if (!table || !localKey) continue;

    const related = describeTable(db, table);
    const relatedKey = columnNamed(related, key);
    const relatedCountry = columnNamed(related, 'country_code');
    if (!relatedKey || !relatedCountry) continue;

    references.push(`(SELECT ref.${quoteIdentifier(relatedCountry)}
      FROM ${quoteIdentifier(table)} AS ref
      WHERE ref.${quoteIdentifier(relatedKey)} = entry.${quoteIdentifier(localKey)}
      LIMIT 1)`);
  }
  if (references.length < 2) return references[0];
  return `COALESCE(${references.join(', ')})`;
}

const hexWidths = { pi: 4, ecc: 2 };

// The text of a cell as the viewer shows it, so a filter matches what is on the screen
function textExpression(name) {
  const cell = `entry.${quoteIdentifier(name)}`;
  const width = hexWidths[name.toLowerCase()];
  if (!width) return `CAST(${cell} AS TEXT)`;
  return `CASE WHEN typeof(${cell}) = 'integer' AND ${cell} BETWEEN 0 AND ${16 ** width - 1}
    THEN printf('%0${width}X', ${cell}) ELSE CAST(${cell} AS TEXT) END`;
}

export function parsePi(input) {
  const value = input.trim();
  if (value === '') return null;
  if (!/^(?:0x)?[0-9a-f]{1,4}$/i.test(value)) {
    throw new Error('Enter one to four hexadecimal digits.');
  }
  return Number.parseInt(value, 16);
}

export function openTable(db, name, tables) {
  if (!tables.includes(name)) throw new Error('Unknown table.');

  const columns = describeTable(db, name);
  const country = countryExpression(db, tables, columns);
  const pi = columnNamed(columns, 'pi');
  const verification = ['pi_verification', 'verification_status', 'status']
    .map(field => columnNamed(columns, field)).find(Boolean);
  const verificationLabel = verification?.toLowerCase() === 'status'
    ? (name === 'stream_matches' ? 'Match status' : 'Status')
    : 'Verification';
  const verificationExpression = verification && `entry.${quoteIdentifier(verification)}`;
  const from = `FROM ${quoteIdentifier(name)} AS entry`;
  const primaryKey = columns.filter(column => column.primaryKeyOrder)
    .sort((a, b) => a.primaryKeyOrder - b.primaryKeyOrder)
    .map(column => `entry.${quoteIdentifier(column.name)}`);
  const columnNames = columns.map(column => column.name);
  // Lower case of any letter, not only ASCII as the lower() of SQLite
  db.create_function?.('vox_fold', value => (value === null ? null : String(value).toLowerCase()));

  function choices(expression) {
    if (!expression) return [];
    return query(db, `
      SELECT DISTINCT CAST(${expression} AS TEXT) AS value ${from}
      WHERE ${expression} IS NOT NULL AND CAST(${expression} AS TEXT) <> ''
      ORDER BY value COLLATE NOCASE
    `).flat();
  }

  return {
    columns: columns.map(column => column.name),
    countries: choices(country),
    hasPi: Boolean(pi),
    verificationLabel,
    verificationStates: choices(verificationExpression),
    readPage(filters, offset) {
      const conditions = [];
      const parameters = [];
      if (country && filters.country) {
        conditions.push(`CAST(${country} AS TEXT) = ?`);
        parameters.push(filters.country);
      }
      if (pi && filters.pi !== null) {
        const piExpression = `entry.${quoteIdentifier(pi)}`;
        const hex = filters.pi.toString(16);
        const textValues = Array.from({ length: 5 - hex.length }, (_, index) =>
          hex.padStart(hex.length + index, '0'),
        ).flatMap(value => [value, `0x${value}`]);
        conditions.push(`((typeof(${piExpression}) = 'integer' AND ${piExpression} = ?) OR
          (typeof(${piExpression}) = 'text' AND
           lower(trim(${piExpression})) IN (${textValues.map(() => '?').join(', ')})))`);
        parameters.push(filters.pi, ...textValues);
      }
      if (verificationExpression && filters.verification) {
        conditions.push(`CAST(${verificationExpression} AS TEXT) = ?`);
        parameters.push(filters.verification);
      }

      for (const [name, text] of Object.entries(filters.columns ?? {})) {
        if (!text || !columnNames.includes(name)) continue;
        conditions.push(`instr(vox_fold(${textExpression(name)}), ?) > 0`);
        parameters.push(text.toLowerCase());
      }

      const order = [];
      if (filters.sort && columnNames.includes(filters.sort.column)) {
        const direction = filters.sort.descending ? 'DESC' : 'ASC';
        order.push(`entry.${quoteIdentifier(filters.sort.column)} COLLATE NOCASE ${direction}`);
      }
      order.push(...primaryKey);
      const orderBy = order.length ? `ORDER BY ${order.join(', ')}` : '';

      const where = conditions.length ? `WHERE ${conditions.join(' AND ')}` : '';
      const [[total]] = query(db, `SELECT COUNT(*) ${from} ${where}`, parameters);
      const rows = query(db, `SELECT entry.* ${from} ${where} ${orderBy} LIMIT ? OFFSET ?`,
        [...parameters, pageSize, offset]);
      return { rows, total };
    },
  };
}

export function cellText(column, value) {
  if (value === null) return '—';
  if (value instanceof Uint8Array) return `[${value.length} bytes]`;
  const field = column.toLowerCase();
  const width = field === 'pi' ? 4 : field === 'ecc' ? 2 : 0;
  if (width && Number.isInteger(value) && value >= 0 && value < 16 ** width) {
    return value.toString(16).toUpperCase().padStart(width, '0');
  }
  return String(value);
}

export function sourceLink(value) {
  if (typeof value !== 'string' || !/^https?:\/\//i.test(value)) return null;
  try {
    return new URL(value).href;
  } catch {
    return null;
  }
}
