import 'dotenv/config';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import pg from 'pg';
import { logger } from '../utils/logger.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

/**
 * Applies schema.sql directly. Run this once with a connection string that
 * has schema-creation rights (a superuser or DB owner) — NOT the
 * least-privilege nyayabot_app role, which schema.sql deliberately
 * restricts from DDL.
 */
async function migrate() {
  const client = new pg.Client({
    connectionString: process.env.MIGRATION_DATABASE_URL || process.env.DATABASE_URL,
    ssl: process.env.DATABASE_SSL === 'true' ? { rejectUnauthorized: true } : false
  });

  const sql = await fs.readFile(path.join(__dirname, 'schema.sql'), 'utf-8');

  try {
    await client.connect();
    await client.query(sql);
    logger.info('Migration applied successfully');
  } finally {
    await client.end();
  }
}

migrate().catch((err) => {
  logger.error({ err }, 'Migration failed');
  process.exitCode = 1;
});
