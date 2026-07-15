const realFetch = globalThis.fetch;

globalThis.fetch = async (url, options) => {
  const urlStr = String(url);
  if (!urlStr.includes('generativelanguage.googleapis.com')) return realFetch(url, options);

  return {
    ok: true,
    status: 200,
    json: async () => ({
      candidates: [
        {
          content: {
            parts: [
              {
                text: `## Evaluation Summary

| Category | Score (/10) | Comments |
|---|---|---|
| Query Understanding | 8 | Mock evaluation for testing |
| Groundedness | 9 | Mock evaluation for testing |

**Average Score:** 8.5/10
**Overall Verdict:** Good (mock response for testing)`
              }
            ]
          }
        }
      ]
    })
  };
};

await import('../scripts/evaluate.js');
