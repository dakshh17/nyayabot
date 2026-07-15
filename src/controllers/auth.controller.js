import bcrypt from 'bcrypt';
import jwt from 'jsonwebtoken';
import crypto from 'crypto';
import { query } from '../config/db.js';
import { logger } from '../utils/logger.js';

const SALT_ROUNDS = 12;

function issueAccessToken(user) {
  return jwt.sign({ sub: user.id, role: user.role }, process.env.JWT_ACCESS_SECRET, {
    expiresIn: process.env.JWT_ACCESS_EXPIRY || '15m'
  });
}

function hashToken(token) {
  // Refresh tokens are hashed before storage, same principle as passwords —
  // a stolen DB dump shouldn't hand out usable session tokens.
  return crypto.createHash('sha256').update(token).digest('hex');
}

export async function signup(req, res, next) {
  try {
    const { email, password } = req.body;

    const existing = await query('SELECT id FROM users WHERE email = $1', [email]);
    if (existing.rowCount > 0) {
      // Same generic message pattern as login — don't confirm which emails exist.
      return res.status(409).json({ error: 'Could not create account' });
    }

    const passwordHash = await bcrypt.hash(password, SALT_ROUNDS);
    const result = await query(
      'INSERT INTO users (email, password_hash) VALUES ($1, $2) RETURNING id, email, role',
      [email, passwordHash]
    );

    const user = result.rows[0];
    const accessToken = issueAccessToken(user);
    const refreshToken = crypto.randomBytes(40).toString('hex');

    await query(
      `INSERT INTO refresh_tokens (user_id, token_hash, expires_at)
       VALUES ($1, $2, now() + interval '7 days')`,
      [user.id, hashToken(refreshToken)]
    );

    setRefreshCookie(res, refreshToken);
    res.status(201).json({ accessToken, user: { id: user.id, email: user.email } });
  } catch (err) {
    next(err);
  }
}

export async function login(req, res, next) {
  try {
    const { email, password } = req.body;

    const result = await query(
      'SELECT id, email, password_hash, role FROM users WHERE email = $1',
      [email]
    );

    // Constant-shape response whether the email exists or not — timing
    // differences are a smaller leak but bcrypt.compare against a dummy
    // hash keeps this from being a fast no-op for unknown emails.
    const user = result.rows[0];
    const hashToCheck = user?.password_hash ?? '$2b$12$invalidsaltinvalidsaltinvalidsaltinvalidsalt';
    const valid = await bcrypt.compare(password, hashToCheck);

    if (!user || !valid) {
      return res.status(401).json({ error: 'Invalid credentials' });
    }

    const accessToken = issueAccessToken(user);
    const refreshToken = crypto.randomBytes(40).toString('hex');

    await query(
      `INSERT INTO refresh_tokens (user_id, token_hash, expires_at)
       VALUES ($1, $2, now() + interval '7 days')`,
      [user.id, hashToken(refreshToken)]
    );

    setRefreshCookie(res, refreshToken);
    res.json({ accessToken, user: { id: user.id, email: user.email } });
  } catch (err) {
    next(err);
  }
}

export async function refresh(req, res, next) {
  try {
    const token = req.cookies?.refreshToken;
    if (!token) return res.status(401).json({ error: 'No refresh token provided' });

    const tokenHash = hashToken(token);

    // Look up the token regardless of revoked/expired state, so a reused
    // (already-revoked) token can be distinguished from one that never
    // existed — that distinction is what makes theft detection possible.
    const found = await query(
      `SELECT rt.id, rt.user_id, rt.revoked_at, rt.expires_at, u.role
       FROM refresh_tokens rt
       JOIN users u ON u.id = rt.user_id
       WHERE rt.token_hash = $1`,
      [tokenHash]
    );

    if (found.rowCount === 0) {
      return res.status(401).json({ error: 'Invalid or expired refresh token' });
    }

    const row = found.rows[0];

    if (row.revoked_at) {
      // This exact token was already used once and rotated out. Being
      // presented again means either the legitimate user's browser retried
      // a stale request, or — more seriously — an attacker has a copy of
      // a token that's already been rotated past. Since we can't tell
      // those apart, treat it as a compromise signal: kill every active
      // session for this user, forcing a fresh login everywhere.
      await revokeAllUserTokens(row.user_id);
      logger.warn({ userId: row.user_id }, 'Refresh token reuse detected — all sessions revoked');
      res.clearCookie('refreshToken', { path: '/api/auth' });
      return res.status(401).json({ error: 'Session invalid. Please log in again.' });
    }

    if (new Date(row.expires_at) <= new Date()) {
      return res.status(401).json({ error: 'Invalid or expired refresh token' });
    }

    // Rotate: revoke the used token and issue a new one, so a leaked
    // refresh token can only be replayed once before detection.
    await query('UPDATE refresh_tokens SET revoked_at = now() WHERE id = $1', [row.id]);

    const newRefreshToken = crypto.randomBytes(40).toString('hex');
    await query(
      `INSERT INTO refresh_tokens (user_id, token_hash, expires_at)
       VALUES ($1, $2, now() + interval '7 days')`,
      [row.user_id, hashToken(newRefreshToken)]
    );

    setRefreshCookie(res, newRefreshToken);
    const accessToken = issueAccessToken({ id: row.user_id, role: row.role });
    res.json({ accessToken });
  } catch (err) {
    next(err);
  }
}

/**
 * Revokes every active refresh token for a user in one shot — used on
 * detected token-reuse, and reusable later for "log out everywhere" or
 * a password-change flow.
 */
async function revokeAllUserTokens(userId) {
  await query(
    'UPDATE refresh_tokens SET revoked_at = now() WHERE user_id = $1 AND revoked_at IS NULL',
    [userId]
  );
}

export async function me(req, res, next) {
  try {
    const result = await query('SELECT id, email, role FROM users WHERE id = $1', [req.user.id]);
    if (result.rowCount === 0) return res.status(404).json({ error: 'User not found' });
    res.json({ user: result.rows[0] });
  } catch (err) {
    next(err);
  }
}

export async function logoutAll(req, res, next) {
  try {
    await revokeAllUserTokens(req.user.id);
    res.clearCookie('refreshToken', { path: '/api/auth' });
    res.status(204).send();
  } catch (err) {
    next(err);
  }
}

export async function logout(req, res, next) {
  try {
    const token = req.cookies?.refreshToken;
    if (token) {
      await query('UPDATE refresh_tokens SET revoked_at = now() WHERE token_hash = $1', [
        hashToken(token)
      ]);
    }
    res.clearCookie('refreshToken', { path: '/api/auth' });
    res.status(204).send();
  } catch (err) {
    next(err);
  }
}

function setRefreshCookie(res, token) {
  res.cookie('refreshToken', token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === 'production',
    sameSite: 'strict',
    maxAge: 7 * 24 * 60 * 60 * 1000,
    path: '/api/auth'
  });
}
