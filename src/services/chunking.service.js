const MAX_CHUNK_CHARS = 1500;
const OVERLAP_CHARS = 200;

// Matches common Indian legal document section markers:
// "Section 15.", "Article 21A.", "Chapter IV", "Clause (a)"
const SECTION_BOUNDARY = /^(?:(Section|Article|Chapter|Clause)\s+[\dIVXLC]+[A-Za-z]?\.?\s*[-—:]?\s*.*)$/gm;

/**
 * Splits raw document text into section-labeled blocks. Falls back to
 * treating the whole document as one section if no markers are found,
 * rather than silently losing content.
 */
function splitBySections(text) {
  const matches = [...text.matchAll(SECTION_BOUNDARY)];

  if (matches.length === 0) {
    return [{ label: null, content: text.trim() }];
  }

  const sections = [];
  for (let i = 0; i < matches.length; i++) {
    const start = matches[i].index;
    const end = i + 1 < matches.length ? matches[i + 1].index : text.length;
    const block = text.slice(start, end).trim();
    const label = matches[i][0].trim().slice(0, 120);
    if (block.length > 0) sections.push({ label, content: block });
  }
  return sections;
}

/**
 * Splits an oversized section into overlapping sub-chunks, breaking on
 * whitespace so words are never cut in half. Overlap keeps context from
 * being lost right at a chunk boundary.
 */
function splitOversized(content) {
  if (content.length <= MAX_CHUNK_CHARS) return [content];

  const pieces = [];
  let start = 0;

  while (start < content.length) {
    let end = Math.min(start + MAX_CHUNK_CHARS, content.length);

    // Don't cut mid-word: back off to the last whitespace before `end`.
    if (end < content.length) {
      const lastSpace = content.lastIndexOf(' ', end);
      if (lastSpace > start) end = lastSpace;
    }

    pieces.push(content.slice(start, end).trim());
    start = end - OVERLAP_CHARS;
    if (start <= 0 || end === content.length) start = end;
  }

  return pieces.filter((p) => p.length > 0);
}

/**
 * Produces a flat list of { label, content, isParent, parentIndex }.
 * Parent rows hold the full section text for context expansion later;
 * only leaf rows get embedded, since embedding a huge parent chunk would
 * dilute the vector and hurt retrieval precision.
 */
export function chunkDocument(text) {
  const sections = splitBySections(text);
  const result = [];

  sections.forEach((section) => {
    const pieces = splitOversized(section.content);

    if (pieces.length === 1) {
      // Section fits in one chunk — no parent/child split needed.
      result.push({ label: section.label, content: pieces[0], isParent: false, parentIndex: null });
      return;
    }

    // Oversized section: store the full text as a non-embedded parent,
    // then embeddable overlapping child chunks pointing back to it.
    const parentIndex = result.length;
    result.push({ label: section.label, content: section.content, isParent: true, parentIndex: null });

    pieces.forEach((piece) => {
      result.push({ label: section.label, content: piece, isParent: false, parentIndex });
    });
  });

  return result;
}
