import pg from 'pg';
import { logger } from '../utils/logger.js';

const { Pool } = pg;

if (!process.env.DATABASE_URL) {
  throw new Error('DATABASE_URL is not set. Copy .env.example to .env and fill it in.');
}

export const pool = new Pool({
  connectionString: process.env.DATABASE_URL,
  ssl: { rejectUnauthorized: false },
  max: 10,
  idleTimeoutMillis: 30000,
  statement_timeout: 10000,
  query_timeout: 10000,
  connectionTimeoutMillis: 5000
});

pool.on('error', (err) => {
  logger.error({ err }, 'Unexpected database pool error');
});

export async function query(text, params = []) {
  const start = Date.now();
  const result = await pool.query(text, params);
  logger.debug({ text, duration: Date.now() - start, rows: result.rowCount }, 'db query');
  return result;
}