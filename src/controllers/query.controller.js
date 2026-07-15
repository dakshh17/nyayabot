import { query } from '../config/db.js';
import { embedText } from '../services/embedding.service.js';
import { hybridRetrieve, expandWithParentContext } from '../services/retrieval.service.js';
import { generateGroundedAnswer } from '../services/generation.service.js';

export async function askQuestion(req, res, next) {
  try {
    const { question } = req.body;

    const embedding = await embedText(question);
    const rawChunks = await hybridRetrieve(question, embedding);

    if (rawChunks.length === 0) {
      return res.json({
        answer: 'No relevant sources were found for this question.',
        citations: [],
        grounded: true
      });
    }

    const chunks = await expandWithParentContext(rawChunks);
    const result = await generateGroundedAnswer(req.user.id, question, chunks);
    res.json(result);
  } catch (err) {
    next(err);
  }
}

/**
 * Returns the caller's own query history — and only their own.
 *
 * The user ID comes exclusively from req.user.id, set by requireAuth after
 * verifying the JWT signature. There is deliberately no userId field read
 * from the request body, query string, or params here: accepting a
 * client-supplied ID for "whose data to return" is exactly how IDOR bugs
 * get introduced. If this ever needs an admin "view any user's history"
 * mode, that must be a separate route gated by requireRole('admin'), not
 * a parameter on this one.
 */
export async function getHistory(req, res, next) {
  try {
    const limit = Math.min(Number(req.query.limit) || 20, 100);

    const result = await query(
      `SELECT id, query_text, grounded, created_at
       FROM query_logs
       WHERE user_id = $1
       ORDER BY created_at DESC
       LIMIT $2`,
      [req.user.id, limit]
    );

    res.json({ history: result.rows });
  } catch (err) {
    next(err);
  }
}
