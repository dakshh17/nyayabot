import { buildEvaluationPrompt } from '../eval/rubric.js';
import { fetchWithTimeout } from '../utils/httpClient.js';

/**
 * Runs the evaluator LLM call. A separate function from generation.service's
 * callLLM on purpose — evaluation prompts are long and deserve a larger
 * output budget and their own timeout, and keeping it separate means tuning
 * one never accidentally affects the other.
 */
async function callEvaluatorLLM(prompt) {
  const apiKey = process.env.GEMINI_API_KEY;
  if (!apiKey) throw new Error('LLM provider is not configured');

  const response = await fetchWithTimeout(
    'https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent',
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'x-goog-api-key': apiKey },
      body: JSON.stringify({
        contents: [{ parts: [{ text: prompt }] }],
        // Low temperature — this call is scoring/judging, not composing,
        // and scores should be as reproducible as possible run to run.
        generationConfig: { maxOutputTokens: 2048, temperature: 0.1 }
      })
    },
    20000
  );

  if (!response.ok) {
    throw new Error(`Evaluator LLM error: ${response.status}`);
  }

  const data = await response.json();
  return data.candidates?.[0]?.content?.parts?.[0]?.text ?? '';
}

/**
 * Evaluates one query/response pair against the rubric and returns the
 * raw markdown report alongside the inputs that produced it, so a report
 * file is self-contained and reproducible later.
 */
export async function evaluateResponse({ userQuery, retrievedChunks, generatedResponse, citations, groundTruth }) {
  const retrievedContext = retrievedChunks
    .map((c, i) => `[${i + 1}] (${c.document_title || 'unknown source'}, ${c.section_label || 'n/a'})\n${c.content}`)
    .join('\n\n');

  const citationText = citations && citations.length > 0 ? citations.join(', ') : null;

  const prompt = buildEvaluationPrompt({
    userQuery,
    retrievedContext,
    generatedResponse,
    citations: citationText,
    groundTruth
  });

  const report = await callEvaluatorLLM(prompt);
  return { report, prompt };
}
