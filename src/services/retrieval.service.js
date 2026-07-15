import { query } from '../config/db.js';

/**
 * Hybrid retrieval: vector similarity (pgvector) combined with keyword
 * matching (Postgres full-text search), so an exact section number matches
 * as reliably as a semantically similar phrase.
 *
 * queryEmbedding: number[] — computed by the embedding service before this is called.
 */
export async function hybridRetrieve(queryText, queryEmbedding, limit = 8) {
  const result = await query(
    `
    SELECT c.id, c.content, c.section_label, c.parent_chunk_id,
           d.title AS document_title, d.source_type, d.source_url,
           d.jurisdiction, d.jurisdiction_detail, d.legal_status, d.last_verified_at,
           1 - (e.vector <=> $1::vector) AS vector_score,
           ts_rank(to_tsvector('english', c.content), plainto_tsquery('english', $2)) AS keyword_score
    FROM chunks c
    JOIN embeddings e ON e.chunk_id = c.id
    JOIN documents d ON d.id = c.document_id
    WHERE e.embedding_model = $3
    ORDER BY (0.7 * (1 - (e.vector <=> $1::vector)) + 0.3 * ts_rank(to_tsvector('english', c.content), plainto_tsquery('english', $2))) DESC
    LIMIT $4
    `,
    [JSON.stringify(queryEmbedding), queryText, process.env.EMBEDDING_MODEL || 'text-embedding-004', limit]
  );

  return result.rows;
}

/**
 * For any retrieved chunk that came from an oversized section (i.e. has a
 * parent_chunk_id), pulls in the parent's full section text as extra
 * context. The chunk itself stays the citation target — the model just
 * gets more surrounding text to reason with, so a mid-section child chunk
 * doesn't lose the section's opening clause that defines its terms.
 */
export async function expandWithParentContext(chunks) {
  const parentIds = [...new Set(chunks.filter((c) => c.parent_chunk_id).map((c) => c.parent_chunk_id))];
  if (parentIds.length === 0) return chunks;

  const result = await query('SELECT id, content FROM chunks WHERE id = ANY($1::uuid[])', [parentIds]);
  const parentById = new Map(result.rows.map((r) => [r.id, r.content]));

  return chunks.map((c) =>
    c.parent_chunk_id && parentById.has(c.parent_chunk_id)
      ? { ...c, context: parentById.get(c.parent_chunk_id) }
      : c
  );
}
