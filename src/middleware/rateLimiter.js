import rateLimit from 'express-rate-limit';

const windowMs = Number(process.env.RATE_LIMIT_WINDOW_MS) || 15 * 60 * 1000;

// General limiter — protects the whole API, and by extension your LLM quota.
export const apiLimiter = rateLimit({
  windowMs,
  max: Number(process.env.RATE_LIMIT_MAX) || 100,
  standardHeaders: true,
  legacyHeaders: false,
  message: { error: 'Too many requests, please try again later.' }
});

// Signup, looser than login since it's not a brute-force target in the same
// way, but still needs a ceiling — otherwise mass account creation is free.
export const signupLimiter = rateLimit({
  windowMs: 60 * 60 * 1000,
  max: Number(process.env.SIGNUP_RATE_LIMIT_MAX) || 10,
  standardHeaders: true,
  legacyHeaders: false,
  message: { error: 'Too many accounts created from this address. Please try again later.' }
});

// Refresh tokens are effectively unguessable (40 random bytes), so this
// isn't about blocking brute force — it's about stopping an attacker from
// hammering the DB and token-rotation logic for free, which is a real cost
// even without a valid token.
export const refreshLimiter = rateLimit({
  windowMs: 15 * 60 * 1000,
  max: Number(process.env.REFRESH_RATE_LIMIT_MAX) || 30,
  standardHeaders: true,
  legacyHeaders: false,
  message: { error: 'Too many refresh attempts. Please log in again.' }
});

// Tighter limiter on login specifically, to blunt brute-force attempts.
// Keyed on IP + email so one IP can't lock out every account, and one
// attacker can't hammer a single account from many IPs unnoticed.
export const loginLimiter = rateLimit({
  windowMs,
  max: Number(process.env.LOGIN_RATE_LIMIT_MAX) || 5,
  standardHeaders: true,
  legacyHeaders: false,
  keyGenerator: (req) => `${req.ip}:${req.body?.email ?? 'unknown'}`,
  message: { error: 'Too many login attempts. Please wait before trying again.' }
});

// A general light-touch limiter for authenticated, low-cost actions
// (reading history, logging out everywhere) — not a brute-force target,
// but still bounded so nothing here is free to hammer.
export const lightLimiter = rateLimit({
  windowMs: 60 * 1000,
  max: 60,
  standardHeaders: true,
  legacyHeaders: false,
  message: { error: 'Too many requests. Please slow down.' }
});
// The query endpoint reaches both the DB and the LLM provider — worth its
// own budget so a single user can't exhaust the shared LLM quota.
export const queryLimiter = rateLimit({
  windowMs: 60 * 1000,
  max: 20,
  standardHeaders: true,
  legacyHeaders: false,
  message: { error: 'Query rate limit exceeded. Please slow down.' }
});
