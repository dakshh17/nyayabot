# NyayaBot

RAG-based Indian legal chatbot with structure-aware chunking, hybrid retrieval, and citation-grounded generation. Built security-first: JWT auth with rotating refresh tokens, least-privilege DB role, rate limiting, and input validation on every route.

## Architecture

```
frontend (React + Vite)
        │  JWT in memory, refresh token in httpOnly cookie
        ▼
backend (Express)
  helmet → cors → rate limit → auth → validation → route
        │
        ├── auth (bcrypt, JWT, rotating refresh tokens)
        └── query
              ├── embed question
              ├── hybrid retrieve (vector + keyword, pgvector)
              ├── expand parent context for oversized sections
              └── grounded generation (verifies every citation)
        ▼
Postgres + pgvector (least-privilege app role)

offline: scripts/ingest.js → chunk → embed → store
```

See `SECURITY.md` for the full security checklist this implements.

## Quickest path: Docker Compose

```bash
cp .env.example .env   # fill in GEMINI_API_KEY, JWT secrets — never commit .env
docker compose up -d --build
docker compose exec backend npm run migrate   # applies schema.sql once
```

Frontend: http://localhost:5173
Backend health check: http://localhost:4000/health

## Manual setup (no Docker)

**Database**
```bash
createdb nyayabot
psql -d postgres -c "CREATE EXTENSION IF NOT EXISTS vector;" -d nyayabot
npm run migrate    # applies src/db/schema.sql
```
Then run the least-privilege role commands at the bottom of `src/db/schema.sql` once, as a superuser, and point `DATABASE_URL` in `.env` at the `nyayabot_app` role, not the superuser.

**Backend**
```bash
npm install
cp .env.example .env    # fill in real values
npm run dev              # http://localhost:4000
```

**Frontend**
```bash
cd frontend
npm install
npm run dev               # http://localhost:5173, proxies /api to :4000
```

## Ingesting documents

Ingestion runs offline as a CLI tool, deliberately not exposed as an HTTP route:

```bash
node scripts/ingest.js --file constitution-131st-amendment.txt \
  --title "Constitution (131st Amendment) Bill" --type act

node scripts/ingest.js --dir docs/acts --type act   # bulk mode
```

## Response format

`generation.service.js` prompts the model for a structured response: direct
answer, per-statement citations in `[chunk:<id>]` form, quoted source text,
jurisdiction and legal status per source, distinguished facts/reasoning/
assumptions, a confidence level, a source list, conflict resolution, a
closing checklist, and a self-audit. If the retrieved chunks don't support
an answer, it's required to say so rather than infer a missing provision.

This only works if documents are ingested **with** jurisdiction and status
metadata — otherwise the model is instructed to say "not specified" rather
than guess, which is correct but less useful. Always pass `--jurisdiction`
and `--status` when ingesting:

```bash
node scripts/ingest.js --file act.txt --title "..." --type act \
  --jurisdiction central --status in_force
```

## Evaluating responses

Every query is logged with its retrieved chunks and final answer. To score a
past response against the full legal-RAG rubric (groundedness, hallucination
detection, citation accuracy, legal risk, and more):

```bash
node scripts/evaluate.js --latest
node scripts/evaluate.js --logId <uuid> --groundTruth expected-answer.txt
```

Reports are saved to `eval-reports/` as markdown, one file per run, so
quality is trackable over time rather than a one-off claim. See
`src/eval/rubric.js` for the scoring criteria.

## Testing

**Without an API key** (mocked LLM, full pipeline exercised for real against a real Postgres):
```bash
bash test/run-all.sh     # auth, headers, CORS, validation, rate limiting
bash test/run-part2.sh   # token security, IDOR, ingestion, query grounding
bash test/run-part3.sh   # token theft simulation, rate limits, migrations, eval harness
```
These boot a real server against a real database and only intercept the outbound Gemini calls — everything else (auth, SQL, rate limiting, citation verification logic) runs unmocked.

**With a real API key** (actually calls Gemini, costs real credits):
```bash
# .env needs a real GEMINI_API_KEY and a running, migrated database first
bash test/run-live.sh
```
This ingests a real test document, asks a real question, prints the full real
model response for you to judge manually (the automated tests above already
covered the structural/grounding *logic* — this is about judging actual
answer quality, which only a real model call can tell you), tests the
insufficient-evidence case with a question about a law that was never
ingested, and runs a real LLM-as-judge evaluation.

## Project structure

```
src/
  config/db.js           parameterized query helper, connection pool
  middleware/              auth, rate limiting, validation, error handling
  routes/                  auth.routes.js, query.routes.js
  controllers/              request handling, including /me for session restore
  services/
    chunking.service.js    section-aware splitting with parent/child chunks
    ingestion.service.js   transactional document + chunk + embedding insert
    retrieval.service.js   hybrid vector + keyword search, parent-context expansion
    generation.service.js  prompt construction, citation verification
    embedding.service.js   swappable embedding provider
    evaluation.service.js  runs the LLM-as-judge rubric against a logged response
  eval/rubric.js          the evaluation prompt template
  db/
    schema.sql             tables + least-privilege role setup
    migrate.js              applies schema.sql
scripts/
  ingest.js               CLI ingestion tool
  evaluate.js             CLI evaluation tool
eval-reports/              generated evaluation reports (markdown)
frontend/                  React app: auth pages, chat interface, citation display
```

## Not yet built

- Admin UI for managing documents (currently CLI-only, by design)
- Automated test suite
- Re-embedding pipeline for when the embedding model version changes
