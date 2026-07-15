import { fetchWithTimeout } from '../utils/httpClient.js';

/**
 * Wraps embedding generation so the embedding provider/model can change
 * without touching retrieval or generation logic.
 */
export async function embedText(text) {
  const apiKey = process.env.GEMINI_API_KEY;
  if (!apiKey) throw new Error('Embedding provider is not configured');

  // Key goes in a header, not the URL — a URL with the key embedded can
  // end up in stack traces, proxy access logs, or browser-style history
  // far more easily than a header does.
  const response = await fetchWithTimeout(
    'https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'x-goog-api-key': apiKey },
      body: JSON.stringify({ content: { parts: [{ text }] } })
    },
    10000
  );

  if (!response.ok) {
    throw new Error(`Embedding provider error: ${response.status}`);
  }

  const data = await response.json();
  return data.embedding.values;
}
