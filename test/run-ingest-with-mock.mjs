const realFetch = globalThis.fetch;

globalThis.fetch = async (url, options) => {
  const urlStr = String(url);
  if (!urlStr.includes('generativelanguage.googleapis.com')) return realFetch(url, options);

  const body = JSON.parse(options.body);
  const text = body.content?.parts?.[0]?.text || '';
  const seed = [...text].reduce((sum, ch) => sum + ch.charCodeAt(0), 0);
  const values = Array.from({ length: 768 }, (_, i) => Math.sin(seed + i) * 0.1);

  return { ok: true, status: 200, json: async () => ({ embedding: { values } }) };
};

process.argv.splice(1, 1, '../scripts/ingest.js');
await import('../scripts/ingest.js');
