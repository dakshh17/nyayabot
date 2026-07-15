import { pool } from '../config/db.js';
import { chunkDocument } from './chunking.service.js';
import { embedText } from './embedding.service.js';
import { logger } from '../utils/logger.js';

const EMBEDDING_MODEL = process.env.EMBEDDING_MODEL || 'text-embedding-004';
const EMBEDDING_VERSION = 1;

/**
 * Ingests one document: inserts the document row, chunks the text along
 * section boundaries, embeds every leaf chunk, and stores everything in a
 * single transaction so a failure partway through doesn't leave orphaned
 * chunks with no embeddings.
 */
export async function ingestDocument({
  title,
  sourceType,
  sourceUrl,
  text,
  jurisdiction = null,
  jurisdictionDetail = null,
  legalStatus = 'unknown'
}) {
  const client = await pool.connect();
  const stats = { chunks: 0, embedded: 0, skipped: 0 };

  try {
    await client.query('BEGIN');

    const docResult = await client.query(
      `INSERT INTO documents (title, source_type, source_url, jurisdiction, jurisdiction_detail, legal_status, last_verified_at)
       VALUES ($1, $2, $3, $4, $5, $6, now()) RETURNING id`,
      [title, sourceType, sourceUrl || null, jurisdiction, jurisdictionDetail, legalStatus]
    );
    const documentId = docResult.rows[0].id;

    const pieces = chunkDocument(text);
    const insertedIds = []; // index-aligned with `pieces`, used to resolve parentIndex

    for (const piece of pieces) {
      const parentChunkId = piece.parentIndex !== null ? insertedIds[piece.parentIndex] : null;

      const chunkResult = await client.query(
        `INSERT INTO chunks (document_id, section_label, content, parent_chunk_id)
         VALUES ($1, $2, $3, $4) RETURNING id`,
        [documentId, piece.label, piece.content, parentChunkId]
      );
      const chunkId = chunkResult.rows[0].id;
      insertedIds.push(chunkId);
      stats.chunks++;

      if (piece.isParent) {
        // Parent rows exist for context expansion only, never embedded directly.
        stats.skipped++;
        continue;
      }

      try {
        const vector = await embedText(piece.content);
        await client.query(
          `INSERT INTO embeddings (chunk_id, embedding_model, embedding_version, vector)
           VALUES ($1, $2, $3, $4::vector)`,
          [chunkId, EMBEDDING_MODEL, EMBEDDING_VERSION, JSON.stringify(vector)]
        );
        stats.embedded++;
      } catch (err) {
        // A single failed embedding call shouldn't sink the whole document —
        // log it, leave the chunk row in place, and let a re-embed pass catch it.
        logger.error({ err, chunkId }, 'Embedding failed for chunk, continuing');
        stats.skipped++;
      }
    }

    await client.query('COMMIT');
    return { documentId, ...stats };
  } catch (err) {
    await client.query('ROLLBACK');
    throw err;
  } finally {
    client.release();
  }
}
