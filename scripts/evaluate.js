import 'dotenv/config';
import fs from 'node:fs/promises';
import path from 'node:path';
import { pool, query } from '../src/config/db.js';
import { evaluateResponse } from '../src/services/evaluation.service.js';
import { logger } from '../src/utils/logger.js';

/**
 * Usage:
 *   node scripts/evaluate.js --latest
 *   node scripts/evaluate.js --logId <uuid>
 *   node scripts/evaluate.js --logId <uuid> --groundTruth path/to/expected-answer.txt
 *
 * Reports are written to eval-reports/, one markdown file per run, so
 * scores are trackable over time rather than only visible in a terminal.
 */

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    if (argv[i].startsWith('--')) {
      const key = argv[i].slice(2);
      const next = argv[i + 1];
      args[key] = next && !next.startsWith('--') ? next : true;
    }
  }
  return args;
}

async function loadQueryLog({ logId, latest }) {
  const sql = logId
    ? 'SELECT * FROM query_logs WHERE id = $1'
    : 'SELECT * FROM query_logs ORDER BY created_at DESC LIMIT 1';
  const result = await query(sql, logId ? [logId] : []);
  if (result.rowCount === 0) throw new Error(logId ? `No query_log found for id ${logId}` : 'No query_logs exist yet');
  return result.rows[0];
}

async function loadChunks(chunkIds) {
  if (!chunkIds || chunkIds.length === 0) return [];
  const result = await query(
    `SELECT c.id, c.content, c.section_label, d.title AS document_title
     FROM chunks c JOIN documents d ON d.id = c.document_id
     WHERE c.id = ANY($1::uuid[])`,
    [chunkIds]
  );
  return result.rows;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));

  if (!args.logId && !args.latest) {
    console.error('Usage: node scripts/evaluate.js --latest');
    console.error('   or: node scripts/evaluate.js --logId <uuid> [--groundTruth <file>]');
    process.exit(1);
  }

  try {
    const log = await loadQueryLog({ logId: args.logId, latest: args.latest });

    if (!log.answer_text) {
      logger.warn(
        { logId: log.id },
        'This log has no stored answer_text (logged before the schema was updated) — evaluation needs it'
      );
      process.exit(1);
    }

    const retrievedChunks = await loadChunks(log.retrieved_chunk_ids);
    const groundTruth = args.groundTruth ? await fs.readFile(args.groundTruth, 'utf-8') : null;

    logger.info({ logId: log.id, query: log.query_text }, 'Running evaluation');

    const { report } = await evaluateResponse({
      userQuery: log.query_text,
      retrievedChunks,
      generatedResponse: log.answer_text,
      citations: log.cited_chunk_ids,
      groundTruth
    });

    await fs.mkdir('eval-reports', { recursive: true });
    const filename = `eval-reports/${new Date().toISOString().replace(/[:.]/g, '-')}-${log.id.slice(0, 8)}.md`;
    const header = `# Evaluation report\n\n**Query log ID:** ${log.id}\n**Query:** ${log.query_text}\n**Generated:** ${new Date().toISOString()}\n\n---\n\n`;
    await fs.writeFile(path.resolve(filename), header + report);

    console.log(`\nReport saved to ${filename}\n`);
    console.log(report);
  } catch (err) {
    logger.error({ err }, 'Evaluation failed');
    process.exitCode = 1;
  } finally {
    await pool.end();
  }
}

main();
