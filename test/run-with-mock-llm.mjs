/**
 * Boots the real server with generativelanguage.googleapis.com calls
 * intercepted and answered by a controlled mock — everything else (DB,
 * auth, rate limiting, validation, routing) runs for real. Useful for
 * local development/testing without spending API credits, and for CI.
 *
 * This is deliberately NOT wired into `npm start` — it's a dev/test tool.
 * Run with: node test/run-with-mock-llm.mjs
 */

const realFetch = globalThis.fetch;

globalThis.fetch = async (url, options) => {
  const urlStr = String(url);

  if (!urlStr.includes('generativelanguage.googleapis.com')) {
    return realFetch(url, options);
  }

  const body = JSON.parse(options.body);

  if (urlStr.includes('embedContent')) {
    // embedContent's body shape is { content: { parts: [{ text }] } } —
    // singular "content", not the "contents" array generateContent uses.
    const promptText = body.content?.parts?.[0]?.text || '';
    const seed = [...promptText].reduce((sum, ch) => sum + ch.charCodeAt(0), 0);
    const values = Array.from({ length: 768 }, (_, i) => Math.sin(seed + i) * 0.1);
    return jsonResponse({ embedding: { values } });
  }

  const promptText = body.contents[0].parts[0].text;

  if (urlStr.includes('generateContent')) {
    if (promptText.includes('expert evaluator of Retrieval-Augmented Generation')) {
      return jsonResponse(mockEvaluationResponse());
    }
    return jsonResponse(mockGenerationResponse(promptText));
  }

  return jsonResponse({ error: 'unmocked endpoint' }, 404);
};

function jsonResponse(obj, status = 200) {
  return {
    ok: status < 400,
    status,
    json: async () => obj
  };
}

function mockGenerationResponse(promptText) {
  // Test hook: a question containing this marker gets a response citing a
  // chunk ID that was never retrieved, to exercise the ungrounded path.
  if (promptText.includes('UNGROUNDED_TEST_TRIGGER')) {
    return {
      candidates: [
        {
          content: {
            parts: [
              {
                text: 'DIRECT ANSWER: This is a deliberately fabricated citation for testing. [chunk:00000000-0000-0000-0000-000000000000]\n\nCHECKLIST:\n[Question answered: yes]\n[All citations provided: yes]\n[No unsupported claims: no]\n[Ambiguities disclosed: no]\n[Missing information identified: no]'
              }
            ]
          }
        }
      ]
    };
  }

  const match = promptText.match(/\[chunk:([a-f0-9-]{36})\]/);
  const chunkId = match ? match[1] : '00000000-0000-0000-0000-000000000000';

  return {
    candidates: [
      {
        content: {
          parts: [
            {
              text: `DIRECT ANSWER: Based on the retrieved sources, this is a mock grounded answer for testing purposes. [chunk:${chunkId}]

LEGAL REASONING: This is mock reasoning text connecting the source to the question.

CONFIDENCE: 85% — directly supported by the retrieved source chunk.

CHECKLIST:
[Question answered: yes]
[All citations provided: yes]
[No unsupported claims: yes]
[Ambiguities disclosed: yes]
[Missing information identified: yes]

SELF-AUDIT: No unsupported claims identified. This response relies only on the provided source chunk.`
            }
          ]
        }
      }
    ]
  };
}

function mockEvaluationResponse() {
  return {
    candidates: [
      {
        content: {
          parts: [
            {
              text: `## Evaluation Summary

| Category | Score (/10) | Comments |
|---|---|---|
| Query Understanding | 8 | Mock evaluation for testing |
| Retrieval Quality | 7 | Mock evaluation for testing |
| Groundedness | 9 | Mock evaluation for testing |

**Average Score:** 8/10
**Overall Verdict:** Good (mock response for testing)`
            }
          ]
        }
      }
    ]
  };
}

// Boot the real server with the mock in place.
await import('../src/server.js');
