import 'dotenv/config';
import fs from 'node:fs/promises';
import path from 'node:path';
import { ingestDocument } from '../src/services/ingestion.service.js';
import { pool } from '../src/config/db.js';
import { logger } from '../src/utils/logger.js';

/**
 * Usage:
 *   node scripts/ingest.js --file docs/constitution-131st-amendment.txt \
 *     --title "Constitution (131st Amendment) Bill" --type act \
 *     --jurisdiction central --status in_force
 *
 *   node scripts/ingest.js --dir docs/acts --type act --jurisdiction central --status in_force
 *     (bulk mode — one document per .txt file, title = filename)
 *
 * This is a CLI tool, not an HTTP route, deliberately. Ingestion is an
 * offline/admin operation — keeping it off the API surface means there's
 * no ingest endpoint to lock down, rate limit, or worry about someone
 * hitting with a crafted payload.
 */

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i += 2) {
    const key = argv[i]?.replace(/^--/, '');
    if (key) args[key] = argv[i + 1];
  }
  return args;
}

async function ingestOne(filePath, { title, type, url, jurisdiction, jurisdictionDetail, status }) {
  const text = await fs.readFile(filePath, 'utf-8');
  const docTitle = title || path.basename(filePath, path.extname(filePath));

  if (!jurisdiction) {
    logger.warn(
      { file: filePath },
      'No --jurisdiction given — the assistant will have to say "not specified" for this document rather than guessing, which is correct but less useful. Consider re-ingesting with --jurisdiction.'
    );
  }

  logger.info({ file: filePath, title: docTitle }, 'Ingesting document');
  const result = await ingestDocument({
    title: docTitle,
    sourceType: type || 'act',
    sourceUrl: url,
    text,
    jurisdiction: jurisdiction || null,
    jurisdictionDetail: jurisdictionDetail || null,
    legalStatus: status || 'unknown'
  });

  logger.info(result, `Done: ${docTitle}`);
  return result;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));

  if (!args.file && !args.dir) {
    console.error('Usage: node scripts/ingest.js --file <path> --title "..." --type act');
    console.error('   or: node scripts/ingest.js --dir <folder> --type act');
    process.exit(1);
  }

  try {
    if (args.file) {
      await ingestOne(args.file, args);
    } else {
      const files = (await fs.readdir(args.dir)).filter((f) => f.endsWith('.txt'));
      if (files.length === 0) {
        logger.warn({ dir: args.dir }, 'No .txt files found');
      }
      for (const file of files) {
        await ingestOne(path.join(args.dir, file), args);
      }
    }
  } catch (err) {
    logger.error({ err }, 'Ingestion failed');
    process.exitCode = 1;
  } finally {
    await pool.end();
  }
}

main();
