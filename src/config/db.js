import pg from 'pg';
import { logger } from '../utils/logger.js';

const { Pool } = pg;

const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  ssl: {
    rejectUnauthorized: false
  }
});

if (!process.env.DATABASE_URL) {
  throw new Error('DATABASE_URL is not set. Copy .env.example to .env and fill it in.');
}

export const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  ssl: process.env.DATABASE_SSL === 'true' ? { rejectUnauthorized: true } : false,
  max: 10,
  idleTimeoutMillis: 30000,
  // Without these, one expensive or accidentally-unbounded query (e.g. a
  // vector search with a bad plan) can hold a connection forever and
  // starve the whole pool — a single bad query taking down every request.
  statement_timeout: 10000,
  query_timeout: 10000,
  connectionTimeoutMillis: 5000
});

pool.on('error', (err) => {
  // A background connection error should never crash the whole process silently.
  logger.error({ err }, 'Unexpected database pool error');
});

/**
 * The only way the app is allowed to touch the database.
 * Always parameterized ($1, $2, ...) — never string-concatenated SQL.
 */
export async function query(text, params = []) {
  const start = Date.now();
  const result = await pool.query(text, params);
  logger.debug({ text, duration: Date.now() - start, rows: result.rowCount }, 'db query');
  return result;
}
