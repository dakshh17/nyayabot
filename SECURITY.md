# NyayaBot Security Checklist

A reference checklist for building NyayaBot security-first. Use this as a living document, check items off as they're implemented, and keep it in the repo root so it's part of the deliverable, not just a claim in the README.

---

## 1. API key and secrets management

- [ ] No API keys, DB credentials, or tokens ever committed to git
- [ ] `.env` listed in `.gitignore` from the very first commit
- [ ] `.env.example` committed with placeholder keys only (e.g. `GEMINI_API_KEY=your_key_here`)
- [ ] LLM API keys (Gemini/Claude) live server-side only, never sent to or readable by the frontend
- [ ] All LLM calls proxied through your own backend route, frontend never calls the provider API directly
- [ ] Production secrets stored in a secrets manager or platform env vars (Railway, Render, AWS Secrets Manager, Doppler), not a `.env` file sitting on the server
- [ ] Keys scoped to minimum required permissions on the provider dashboard
- [ ] Key rotation schedule defined, even if manual (e.g. every 90 days)
- [ ] `git log --all -p | grep -i "api_key"` run before any public push, to catch accidental leaks in history
- [ ] If a key is ever leaked, it's revoked and rotated immediately, not just removed from the latest commit (git history still has it)

## 2. Database security

- [ ] All queries parameterized (`$1, $2` placeholders or an ORM's query builder), never string-concatenated SQL
- [ ] App's Postgres role has least privilege: only `SELECT`/`INSERT`/`UPDATE` on the exact tables it needs, no `SUPERUSER`, no `DROP`
- [ ] Separate DB roles for read-heavy retrieval paths vs. write paths, if feasible
- [ ] Connection string stored in env vars, never hardcoded in source
- [ ] SSL/TLS enabled on DB connections if the database is remote
- [ ] Row-level constraints and foreign keys enforced at the schema level, not just in application code
- [ ] Regular backups configured, with a tested restore process (a backup you've never restored isn't a backup)
- [ ] No direct DB access exposed to the internet; DB only reachable from the app server or via a bastion/VPC

## 3. Authentication

- [ ] Passwords hashed with bcrypt or argon2, never MD5/SHA1/plaintext
- [ ] Salt handled automatically by the hashing library, never rolled by hand
- [ ] JWT access tokens short-lived (15 minutes to 1 hour), paired with a longer-lived refresh token
- [ ] Refresh tokens stored server-side (or as HttpOnly cookies) so they can be revoked
- [ ] Session/auth cookies set with `HttpOnly`, `Secure`, and `SameSite=Strict` or `Lax`
- [ ] Login endpoint rate-limited to block brute-force attempts (e.g. 5 attempts per 15 minutes per IP)
- [ ] Generic error messages on login failure ("invalid credentials") — never reveal whether the email exists
- [ ] Password reset tokens single-use and time-limited (e.g. 15 minutes)
- [ ] Optional but strong for a portfolio piece: 2FA support, even if basic TOTP

## 4. Application-layer hardening

- [ ] Input validation on every route (a library like `zod` or `joi`, not ad hoc checks)
- [ ] Special attention to the query endpoint, since it's the one route that reaches both the LLM and the DB
- [ ] Output encoding/escaping so retrieved legal text can never execute as HTML or script when rendered
- [ ] CORS locked to your actual frontend origin(s), never `Access-Control-Allow-Origin: *` in production
- [ ] `helmet` (or equivalent) applied for standard HTTP security headers (CSP, X-Frame-Options, etc.)
- [ ] Global rate limiting on the API (e.g. `express-rate-limit`) to prevent abuse and protect your LLM quota
- [ ] Request size limits set (a huge payload shouldn't be able to choke the server or the LLM call)
- [ ] Dependency vulnerabilities checked regularly (`npm audit`, or Dependabot/Snyk in CI)
- [ ] No stack traces or internal error details ever returned to the client in production; log them server-side instead
- [ ] HTTPS enforced everywhere, HTTP requests redirected

## 5. LLM-specific security (RAG systems have their own attack surface)

- [ ] Prompt injection awareness: user input is never concatenated directly into a system prompt without boundaries; use clear delimiters and treat retrieved chunks as data, not instructions
- [ ] Citation verification step confirms generated citations map to real retrieved chunks, both for accuracy and so the model can't be tricked into fabricating authoritative-sounding sources
- [ ] Output length and content limits to prevent the LLM being used as an unrelated general-purpose proxy (e.g. someone trying to use your legal chatbot to generate unrelated content)
- [ ] Logging of queries and responses (with PII considerations) so abuse patterns are visible after the fact

## 6. Operational practices

- [ ] Environment separation: distinct `dev`, `staging`, and `production` configs, never testing against production data
- [ ] CI pipeline runs lint, tests, and `npm audit` before merge
- [ ] Structured logging (not `console.log` scattered everywhere) with sensitive fields (passwords, tokens, full API keys) redacted
- [ ] Uptime/error monitoring in place (even a free tier of Sentry or similar) so failures are visible, not silent

---

## Audit log

Reviewed against six failure-mode questions: authorization, rate limiting, secrets, access control, token security, resilience. Findings and fixes:

| # | Question | Finding | Fix |
|---|---|---|---|
| 1 | Authorization (IDOR) | No endpoint fetched another user's data yet, but no enforced pattern either | Added `GET /api/query/history`, scoped exclusively to `req.user.id` from the verified JWT — never a client-supplied ID. Documented as the required pattern for any future per-user endpoint. |
| 2 | Rate limiting | `trust proxy` was never set — behind Docker/nginx every request shares one IP bucket, silently defeating per-IP limits | Added `TRUST_PROXY` env flag wired to `app.set('trust proxy', 1)`. Noted limitation: the rate-limit store is in-memory, so it resets on restart and doesn't share state across multiple instances — a Redis-backed store is the next step if this scales past one process. |
| 3 | Secrets management | Gemini API key was in the request **URL** (`?key=...`) — URLs leak into stack traces and proxy logs far more easily than headers | Moved the key to the `x-goog-api-key` header in both `embedding.service.js` and `generation.service.js`. |
| 4 | Access control | JWT role claims are server-signed and can't be forged without the secret | No change needed — verified as sound. |
| 5 | Token security | Refresh tokens rotate, but a reused (already-revoked) token just failed silently — no theft signal, no response | `refresh()` now distinguishes "never existed" from "already used once" — the second case is treated as a compromise signal and revokes every active session for that user. Added `POST /api/auth/logout-all` so a user can trigger the same thing manually. |
| 6 | Resilience | Outbound `fetch()` calls to the LLM/embedding provider had no timeout; Postgres pool had no `statement_timeout` — either could hang a request or starve the whole connection pool | Added `fetchWithTimeout` (10s embeddings, 15s generation) and `statement_timeout`/`query_timeout` on the pool. Also added process-level `uncaughtException`/`unhandledRejection` handlers so an unexpected error logs and restarts cleanly instead of silently corrupting state. |

**What's still an open risk, by scope not oversight:** the in-memory rate-limit store won't survive horizontal scaling; there's no CAPTCHA or account lockout independent of IP for login brute-forcing; and there's no automated test coverage for any of the above, so regressions would currently only be caught by re-running this audit by hand.

### Follow-up pass: API key exposure + full rate-limit coverage

- **API keys:** grepped the entire codebase for `key=` in URLs, hardcoded secret patterns, and any frontend reference. Nothing found beyond the two intentional `process.env.GEMINI_API_KEY` reads (already header-based, already redacted in logs). `.env` confirmed gitignored, `.env.example` confirmed placeholder-only.
- **Rate limiting, real gap found:** `/auth/signup` and `/auth/refresh` had no dedicated limiter, riding only on the loose global 100/15min. Added `signupLimiter` (10/hour/IP) and `refreshLimiter` (30/15min/IP) — refresh tokens are unguessable, so this isn't about brute force, it's about not letting an attacker hammer the DB and token-rotation logic for free.
- Every route now has an explicit limiter, not just the global fallback: `/logout`, `/logout-all`, `/me`, and `/query/history` got a shared `lightLimiter` (60/min) since none of them are free to call even when authenticated.
- Quick scan for other common holes: no `dangerouslySetInnerHTML`, `eval()`, or shell-exec calls anywhere in the codebase. CORS, helmet, and the body-size limit all confirmed still in place.

### Pre-deployment audit (senior-engineer pass, 6 categories)

**Fixed this pass:**

| Sev | Finding | Fix |
|---|---|---|
| Critical | `docker-compose.yml` published Postgres to the host with hardcoded `postgres`/`postgres` credentials | Removed the host port mapping, credentials now required via `.env` with no default (`POSTGRES_PASSWORD:?...` fails the compose run if unset) |
| High | No startup validation for `JWT_ACCESS_SECRET`, `GEMINI_API_KEY`, `ALLOWED_ORIGIN` — app booted successfully with any of them missing | Added `src/utils/envCheck.js`, fails fast at boot with a clear message |
| High | No `restart` policy on any container — a single crash left the backend down until someone noticed | `restart: unless-stopped` on every service |
| High | `npm audit`: bcrypt→node-tar (3× High, path traversal) + unused `uuid` package (Moderate). Confirmed `uuid` is never imported anywhere in source | Removed `uuid`, bumped `bcrypt` to `^6.0.0` (verified hash/compare API unchanged, `npm audit` now reports 0 vulnerabilities) |
| High | `query_logs` had no index on `(user_id, created_at)` despite `getHistory` filtering and sorting by exactly that | Added the index to `schema.sql`, and as a real up/down pair in `migrations/0001_*` |
| High | No reversible migrations — schema changes had no revert path beyond manual SQL | Introduced `migrations/` convention (up/down `.sql` pairs) plus `scripts/migrate.js` runner |
| High | Backup/restore was a checklist line, not a real process | `scripts/backup.sh` / `scripts/restore.sh`, wrapping `pg_dump`/`psql` |
| Medium | No root `package-lock.json` — Docker build used unpinned `npm install` | Generated and committed the lockfile, Dockerfile now uses `npm ci` |
| Medium | `/health` always returned `ok` regardless of DB reachability | Now runs `SELECT 1` and returns 503 if the DB is unreachable |
| Medium | No React error boundary — a render crash white-screened the whole app | Added `ErrorBoundary`, wraps the app root |
| Low | `clearCookie('refreshToken')` didn't repeat the `path` option used when the cookie was set, so some browsers wouldn't actually clear it | All three call sites now pass `{ path: '/api/auth' }` |

**Documented but not fixed this pass, by scope:**

- **Medium** — no retry/backoff on LLM/embedding calls; a single transient network blip becomes a user-facing failure.
- **Medium** — `ingestion.service.js` holds one of 10 pool connections for the full duration of a large document's embed+insert loop, which could starve concurrent query traffic during a big ingest run.
- **Medium** — no server-wide cap on aggregate LLM spend; per-IP limits don't bound total cost if traffic comes from many distinct IPs.
- **Medium** — no monitoring/alerting hook (Sentry, uptime ping) wired up.
- **Medium** — no staging environment or pre-prod check; `docker-compose.yml` is the only environment definition.
- **Low** — `secure` cookie flag depends entirely on `NODE_ENV=production` being set correctly; a misconfigured deploy would ship the refresh cookie over plain HTTP.
- **Low** — `.env.example` documents an unused `JWT_REFRESH_SECRET` (refresh tokens are hashed opaque random bytes, not JWTs) — harmless but misleading.
- **Info** — no image tagging/rollback runbook exists yet; recommend tagging Docker builds by git SHA once this is on a real registry.

