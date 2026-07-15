import 'dotenv/config';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import pg from 'pg';
import { logger } from '../src/utils/logger.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

/**
 * Usage:
 *   node scripts/migrate.js up 0001
 *   node scripts/migrate.js down 0001
 *
 * Applies migrations/<number>_*.up.sql or .down.sql with a privileged
 * connection. Deliberately simple — no version-tracking table yet, this
 * is meant to make every future schema change reversible by convention
 * (an up/down pair, both committed, both runnable), not to be a full
 * migration framework. If this project grows past a handful of
 * migrations, replace this with node-pg-migrate or umzug.
 */
async function main() {
  const [, , direction, number] = process.argv;

  if (!['up', 'down'].includes(direction) || !number) {
    console.error('Usage: node scripts/migrate.js <up|down> <migration-number>');
    console.error('Example: node scripts/migrate.js up 0001');
    process.exit(1);
  }

  const dir = path.join(__dirname, '..', 'migrations');
  const files = await fs.readdir(dir);
  const match = files.find((f) => f.startsWith(number) && f.endsWith(`.${direction}.sql`));

  if (!match) {
    console.error(`No ${direction} migration found for ${number} in migrations/`);
    process.exit(1);
  }

  const sql = await fs.readFile(path.join(dir, match), 'utf-8');
  const client = new pg.Client({
    connectionString: process.env.MIGRATION_DATABASE_URL || process.env.DATABASE_URL,
    ssl: process.env.DATABASE_SSL === 'true' ? { rejectUnauthorized: true } : false
  });

  try {
    await client.connect();
    await client.query(sql);
    logger.info({ file: match }, `Applied ${direction} migration`);
  } finally {
    await client.end();
  }
}

main().catch((err) => {
  logger.error({ err }, 'Migration failed');
  process.exitCode = 1;
});
