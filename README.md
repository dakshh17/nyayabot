# NyayaBot

**A citation-grounded, RAG-based legal research assistant for Indian law that refuses to guess.**

NyayaBot answers legal questions using only what it can retrieve from a real, ingested
corpus of acts, judgments, and amendments — and when it can't find enough to answer
confidently, it says so instead of inventing a plausible-sounding section number. Every
claim in every answer is checked against what was actually retrieved before it's shown
to the user.

---

## The idea

Most legal-chatbot demos optimize for confident, fluent answers. That's the wrong
target for a legal domain: a fluent but wrong citation is more dangerous than an honest
"I don't know," because it's the kind of error a non-lawyer has no way to catch. NyayaBot
is built around the opposite bias — grounding and refusal are first-class, not an
afterthought bolted on with a system-prompt disclaimer.

Concretely, that shows up in three places most RAG tutorials skip:

1. **Citations are verified, not trusted.** The model is required to tag every claim
   with `[chunk:<id>]`. After generation, the backend checks each tag against the chunk
   IDs that were *actually retrieved* for that query. Any citation that doesn't match
   gets dropped, and the response is flagged `grounded: false` — this is enforced in
   code (`generation.service.js`), not just requested in the prompt.
2. **Jurisdiction and legal status are reported from real metadata, never inferred.**
   Every ingested document is tagged `central`/`state`/`international` and
   `in_force`/`amended`/`repealed`/`unknown` at ingestion time. The model is instructed
   to say "not specified" rather than guess from the surrounding text — because
   inferring jurisdiction from prose is exactly the kind of unsupported claim this
   system exists to prevent.
3. **Structure-aware chunking with context expansion.** Legal sections don't split
   cleanly on fixed character counts — a 3,000-character section gets a non-embedded
   *parent* chunk (full section text, for context) plus overlapping *child* chunks that
   are actually embedded and searchable. At query time, a child chunk's parent gets
   pulled back in as extra context for generation, without ever becoming a separate
   citable source. This means retrieval precision doesn't get diluted by giant vectors,
   but generation still sees the full section when it needs to.

None of this is patented or claimed as novel in a legal sense — "is this patentable" is
a question for an actual patent attorney, not an AI, and the honest answer is that
citation verification and RAG grounding techniques exist elsewhere in various forms.
What's specific to this build is the *combination* and the fact that every piece above
is enforced in code and covered by an integration test, not just described in a
prompt.

---

## System design

```
                     OFFLINE: INGESTION                          LIVE: QUERY
                     ─────────────────                          ───────────

  document ──▶ section-aware   ──▶ embedding   ──▶  ┌──────────────────┐
  (act/judg-    chunking            generation       │   Postgres +      │◀── hybrid retrieval
  ment/amend-   (parent/child       (versioned,       │   pgvector         │    (0.7 vector sim
  ment, tagged  split on            tagged with       │   documents        │     + 0.3 keyword
  jurisdiction  oversized           embedding_model)  │   chunks           │     rank)
  + status)     sections)                             │   embeddings       │
                                                        │   users            │        │
                                                        │   refresh_tokens   │        ▼
                                                        │   query_logs       │  parent-context
                                                        └──────────────────┘  expansion
                                                                                        │
                                                                                        ▼
  Client (React) ──▶ API layer (Express)                                    citation-grounded
    JWT in memory,      helmet → CORS → rate limit                          generation
    refresh token in    → auth → validation → route                              │
    httpOnly cookie          │                                                   ▼
                              ├── /api/auth (signup, login,                citation verification
                              │    rotating refresh, theft                 (drop unverified,
                              │    detection, logout-all)                  flag grounded/not)
                              └── /api/query (ask, history —                     │
                                   IDOR-safe: scoped to                          ▼
                                   req.user.id only)                        response + audit
                                                                              log entry
```

**Single-entry-point discipline:** nothing talks to the database or the LLM provider
except through the API layer, and nothing reaches the API layer except through auth and
validation. That's what makes the security posture below actually enforceable instead
of aspirational.

---

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| Backend | Node.js (ESM) + Express | Simple, well-understood, easy to audit line by line |
| Database | PostgreSQL 16 + pgvector | One database for both relational data and vector search — no separate vector DB to operate |
| LLM / Embeddings | Google Gemini (`gemini-1.5-flash`, `text-embedding-004`) | Swappable behind a thin service layer (`embedding.service.js`, `generation.service.js`) — provider isn't load-bearing on the architecture |
| Frontend | React + Vite | JWT held in memory only (never localStorage — out of reach of XSS); refresh token in an httpOnly cookie |
| Reverse proxy | Caddy | Automatic HTTPS via Let's Encrypt with near-zero config — see Deployment below |
| Containerization | Docker Compose | One command brings up DB, backend, frontend, and TLS together |

---

## Workflow

**Ingesting a document** (offline, CLI-only by design — smaller attack surface than an
admin HTTP endpoint for something that's run rarely, by a trusted operator):
```bash
node scripts/ingest.js --file act.txt --title "..." --type act \
  --jurisdiction central --status in_force
```
→ chunked along section boundaries → embedded → stored with jurisdiction/status metadata.

**Asking a question** (live, authenticated):
```
POST /api/query  { "question": "..." }
```
→ embed the question → hybrid retrieve top chunks → expand parent context for any
oversized-section child chunks → generate a citation-grounded answer → verify every
citation against what was actually retrieved → log the query and return the response.

**Evaluating quality**:
```bash
node scripts/evaluate.js --latest
```
→ pulls a real logged query + its retrieved chunks + its answer → scores it against an
11-dimension legal-RAG rubric via LLM-as-judge → saves a markdown report to
`eval-reports/`.

---

## Security posture

Audited across multiple passes, with fixes verified rather than assumed (ran real
`npm audit` before/after, tested the least-privilege DB role's actual restrictions,
simulated an actual token-theft replay attack — see Testing below).

- bcrypt (cost 12) password hashing; short-lived JWT access tokens (15 min); rotating
  opaque refresh tokens stored hashed server-side
- **Token theft detection**: reusing an already-rotated refresh token revokes every
  session for that user, not just the compromised one
- Least-privilege database role for the app at runtime (no DDL rights); separate
  privileged role for migrations only
- Every route has its own rate limiter (signup, login, refresh, query, history each
  individually bounded — not just a shared global fallback)
- API keys sent in headers, never URLs; never reach the frontend; redacted from logs
- Parameterized SQL everywhere; helmet security headers; CORS allowlist; 100kb body limit
- Fail-fast startup validation for required secrets; process-level crash handlers with
  container restart policies
- IDOR-safe by pattern: user-scoped endpoints (like query history) filter by
  `req.user.id` from the verified JWT only, never a client-supplied ID
- Reversible migrations (paired up/down SQL files) plus real `pg_dump`/`psql`
  backup/restore scripts
- `npm audit`: 0 vulnerabilities (bcrypt bumped to clear a transitive `tar` CVE; an
  unused `uuid` dependency removed)

Full audit trail with severities, file locations, and fixes: `SECURITY.md`.

---

## Testing

A 43-test integration suite runs against a **real** Postgres+pgvector instance and the
**real** Express server — only the outbound Gemini calls are mocked, everything else
(auth, SQL, rate limiting, citation verification logic, migration reversibility) is
exercised for real:

```bash
bash test/run-all.sh     # auth, headers, CORS, validation, rate limiting
bash test/run-part2.sh   # token security, IDOR, ingestion, query grounding
bash test/run-part3.sh   # token theft simulation, rate limits, migrations, eval harness
```

For testing against the real Gemini API (costs real credits, run on your own machine
with a real key and network access):
```bash
bash test/run-live.sh
```

---

## Deployment: Render (recommended — easiest path)

Render can host the entire stack — Postgres+pgvector, backend, and frontend — from a
single `render.yaml` Blueprint already included in this repo. No server to SSH into, no
TLS certificates to manage.

### 1. Push this repo to GitHub (or GitLab/Bitbucket)
Render deploys from a Git repo, not a local folder.

### 2. Get a Gemini API key
From [Google AI Studio](https://aistudio.google.com/apikey), if you don't have one.

### 3. Create the Blueprint
In the Render Dashboard: **New → Blueprint**, connect the repo. Render reads
`render.yaml` at the root and shows you exactly what it's about to create: one Postgres
database, one backend web service, one frontend static site.

### 4. Fill in the one secret Render can't generate for you
During Blueprint creation, you'll be prompted for `GEMINI_API_KEY` (everything else —
the database connection string, the JWT secret — is wired up or generated
automatically by the Blueprint).

### 5. Deploy
Click **Deploy Blueprint**. Render builds the backend's Docker image, builds the
frontend, provisions Postgres, and — because of the `preDeployCommand` in
`render.yaml` — automatically runs the database migration on every deploy. No manual
migration step.

### 6. Enable pgvector on the database (one-time, one command)
Render Postgres supports pgvector, but you enable it yourself once:
- Open your database in the Render Dashboard → **Info** tab → copy the **PSQL Command**
- Run it in a terminal, then at the `psql` prompt:
  ```sql
  CREATE EXTENSION IF NOT EXISTS vector;
  ```
  (Our `migrate.js` also tries this via `schema.sql`, but Render's managed Postgres
  sometimes needs the database owner to enable extensions interactively the first
  time — if the migration step in #5 already succeeded, you can skip this.)

### 7. Ingest your first document
From the backend service's **Shell** tab in the Render Dashboard:
```bash
node scripts/ingest.js --file <path> --title "..." --type act \
  --jurisdiction central --status in_force
```
(Use the Shell tab's file upload, or paste small documents directly, since there's no
persistent disk to `scp` into by default.)

### 8. Verify
Visit `https://nyayabot-frontend.onrender.com` (or your custom domain, once added in
the frontend service's Settings), sign up, and ask a question.

### Optional hardening: least-privilege DB role
`render.yaml` uses Render's single database-owner connection for both the app and
migrations, for simplicity — Render doesn't hand you a second role by default the way
a self-managed Postgres install does. To match the least-privilege pattern documented
in `SECURITY.md`, run the role-creation SQL from the bottom of `src/db/schema.sql`
via the PSQL Command, then update the backend's `DATABASE_URL` env var (in the
Render Dashboard, not `render.yaml`) to that new role's connection string.

### Custom domain
Add it in the frontend static site's **Settings → Custom Domains** — Render issues and
renews the TLS certificate automatically, same as the Caddy setup below does for a
self-managed server.

### Cost note
The `starter` plan avoids cold starts; Render's `free` tier works too but spins down
after ~15 minutes of inactivity (first request after that takes ~50s to wake up).
Check current plan names and pricing in the dashboard — `render.yaml`'s `plan` field
values may need adjusting since Render's tier names change over time.

---

## Deployment: single server with Docker Compose (manual, more control)

If you'd rather run this on your own VPS instead of a managed platform:

### 1. Get a server
Any small VPS works — DigitalOcean, Hetzner, Linode, an AWS EC2 instance. 2GB RAM
minimum. Pick Ubuntu 22.04 or 24.04.

### 2. Point your domain at it
In your DNS provider, add an **A record** pointing your domain (e.g.
`nyayabot.example.com`) at the server's IP address. Caddy needs this to issue a TLS
certificate — do this before step 6.

### 3. SSH in and install Docker
```bash
ssh root@your-server-ip

curl -fsSL https://get.docker.com | sh
apt-get install -y docker-compose-plugin
```

### 4. Get the code onto the server
```bash
git clone <your-repo-url> nyayabot
cd nyayabot
```
(Or `scp` the project folder up if it's not in a git repo yet.)

### 5. Configure environment
```bash
cp .env.example .env
nano .env   # or vim, whatever you're comfortable with
```
Fill in for real:
- `DOMAIN` — your actual domain, no `https://` prefix
- `POSTGRES_PASSWORD` — a real, strong password (compose refuses to start without one)
- `JWT_ACCESS_SECRET` — generate one: `openssl rand -base64 48`
- `GEMINI_API_KEY` — your real key
- Leave `TRUST_PROXY=true` and `NODE_ENV=production` as set in `.env.example` — Caddy
  is the reverse proxy these assume.

### 6. Open the firewall — only 80, 443, and SSH
```bash
ufw allow 22
ufw allow 80
ufw allow 443
ufw enable
```
Nothing else needs to be open — Postgres, the backend, and the frontend are **not**
published to the host in this compose file; only Caddy is public, and it proxies to
the others over Docker's internal network.

### 7. Bring everything up
```bash
docker compose up -d --build
```
First run takes a few minutes (builds both images, pulls Postgres+pgvector and Caddy).
Caddy will automatically request a Let's Encrypt certificate for `DOMAIN` the first
time it sees traffic — no manual certbot step.

### 8. Run the database migration (once)
```bash
docker compose exec backend npm run migrate
```

### 9. Ingest your first document
```bash
docker compose exec backend node scripts/ingest.js \
  --file /app/some-act.txt --title "..." --type act \
  --jurisdiction central --status in_force
```
(Copy the file into the container first with `docker cp`, or mount a volume — whichever
is easier for your workflow.)

### 10. Verify
```bash
curl https://your-domain.example.com/health
```
Should return `{"status":"ok","db":"connected"}`. Then open
`https://your-domain.example.com` in a browser and sign up.

### Day-to-day operations
```bash
docker compose logs -f backend        # tail backend logs
docker compose restart backend        # restart just one service
docker compose down && docker compose up -d --build   # redeploy after a code change
bash scripts/backup.sh                # dump the database (run inside the backend container or point it at the DB directly)
```

### What you get for free with this setup
- HTTPS with auto-renewing certificates (Caddy)
- Containers restart automatically on crash or server reboot (`restart: unless-stopped`)
- Database not reachable from the internet at all
- Backend/frontend not directly reachable either — everything funnels through Caddy

### What this setup does *not* give you
- No horizontal scaling (one server, one Postgres instance) — fine for a portfolio or
  low-traffic deployment, not for production legal-tech traffic
- No automated backups on a schedule — `scripts/backup.sh` exists, but wiring it to
  cron is a step you still need to take
- No staging environment — test locally with `test/run-all.sh` before redeploying prod

---

## Not yet built

- Admin UI for document management (CLI-only, by design)
- Automated unit test suite (integration tests exist; no unit-test layer)
- Retry/backoff on LLM calls (single attempt, clean timeout)
- Server-wide LLM cost ceiling (per-IP limits exist; no aggregate spend cap)
- Monitoring/alerting hook (Sentry, uptime ping)
- Horizontal scaling / multi-instance rate-limit sharing

---

## Project structure

```
src/
  config/db.js            parameterized query helper, connection pool, statement timeouts
  utils/envCheck.js        fail-fast startup validation for required secrets
  middleware/               auth, rate limiting, validation, error handling
  routes/                   auth.routes.js, query.routes.js
  controllers/               request handling, including /me and logout-all
  services/
    chunking.service.js     section-aware splitting with parent/child chunks
    ingestion.service.js    transactional document + chunk + embedding insert
    retrieval.service.js    hybrid vector + keyword search, parent-context expansion
    generation.service.js   15-part structured prompt, citation verification
    embedding.service.js    swappable embedding provider
    evaluation.service.js   LLM-as-judge rubric scoring
  eval/rubric.js            the evaluation prompt template
  db/schema.sql             baseline schema
migrations/                 reversible up/down SQL pairs for every schema change since baseline
scripts/
  ingest.js                CLI ingestion tool
  evaluate.js               CLI evaluation tool
  migrate.js                 up/down migration runner
  backup.sh / restore.sh     real pg_dump/psql wrappers
test/
  run-all.sh, run-part2.sh, run-part3.sh   mocked-LLM integration suite
  run-live.sh                               real-API test script
frontend/                    React app: auth pages, chat interface, citation display
Caddyfile                    reverse proxy + automatic HTTPS config
docker-compose.yml           full stack: db, backend, frontend, Caddy
SECURITY.md                  full audit trail
```

---

## Current phase

Portfolio/resume-showcase build. Architecture and security were treated as first-class
concerns from the first commit, not retrofitted at the end — the goal is to demonstrate
system design judgment, not just a working demo.
