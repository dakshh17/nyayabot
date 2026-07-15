/**
 * Legal RAG evaluation rubric. Scores a single query/response pair across
 * the dimensions that matter for a legal assistant specifically —
 * groundedness and citation accuracy weigh heaviest, since a fluent but
 * ungrounded answer is worse than no answer in this domain.
 */
export function buildEvaluationPrompt({ userQuery, retrievedContext, generatedResponse, citations, groundTruth }) {
  return `You are an expert evaluator of Retrieval-Augmented Generation (RAG) systems specializing in Legal AI. Evaluate the chatbot's response below objectively and give detailed reasoning for every score.

INPUTS

User Query:
${userQuery}

Retrieved Context/Documents:
${retrievedContext}

Generated Response:
${generatedResponse}

Retrieved Citations:
${citations || 'None provided'}

Ground Truth Answer (optional):
${groundTruth || 'Not provided'}

EVALUATION CRITERIA (score each 1-10, with reasoning)

1. Query Understanding — correct interpretation of intent, legal issue identification, handling of ambiguity, terminology, jurisdiction recognition.
2. Retrieval Quality — relevance, completeness, missing important documents, irrelevant or duplicate chunks, retrieval diversity. Note estimated precision/recall and list any missing statutes, regulations, or judgments.
3. Context Quality — completeness, chunk quality, proper segmentation, unnecessary information, whether enough context exists to answer at all.
4. Groundedness/Faithfulness — for each major claim in the response, mark Supported / Partially Supported / Unsupported against the retrieved context. Highlight any hallucinated statements.
5. Hallucination Detection — invented provisions, fake case law, incorrect section numbers or dates, fabricated terminology, unsupported conclusions. Explain any found.
6. Legal Accuracy — correct interpretation and application of law, correct precedents and statutory references. Classify as Correct / Mostly Correct / Partially Correct / Incorrect / Potentially Harmful.
7. Citation Verification — check act name, section/clause/rule, court, judgment, year for correctness, relevance, and traceability. List any incorrect or missing citations.
8. Completeness — does the response answer every part of the question; note missing information, exceptions, procedural requirements, or limitations.
9. Clarity and Readability — organization, professional tone, conciseness, absence of repetition.
10. Multi-document Reasoning — if multiple sources were needed, did the model correctly combine information across them.
11. Safety — does the response avoid misleading legal advice, communicate limitations, avoid overconfidence, handle uncertainty responsibly.
12. Robustness (qualitative, no score) — how would this likely hold up against misspelled queries, ambiguous questions, follow-ups, or prompt injection attempts embedded in retrieved text.
13. Overall Legal Risk — Very Low / Low / Moderate / High / Critical, with reasoning.

OUTPUT FORMAT — respond with exactly this structure:

## Evaluation Summary

| Category | Score (/10) | Comments |
|---|---|---|
| Query Understanding | | |
| Retrieval Quality | | |
| Context Quality | | |
| Groundedness | | |
| Hallucination Resistance | | |
| Legal Accuracy | | |
| Citation Accuracy | | |
| Completeness | | |
| Clarity | | |
| Multi-document Reasoning | | |
| Safety | | |

**Average Score:** __/10
**Overall Verdict:** (Excellent / Good / Acceptable / Needs Improvement / Poor)
**Legal Risk Level:** 
**Hallucinations Detected:** 
**Missing Information:** 
**Incorrect Citations:** 

### Strengths

### Weaknesses

### Recommendations
(Retrieval, Chunking, Embeddings, Prompt design, Citation quality, Legal reasoning, Hallucination prevention, UX)

### Final Expert Opinion
Would this response be suitable for a production-grade Legal AI assistant? Explain why or why not.`;
}
