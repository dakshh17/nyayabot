import jwt from 'jsonwebtoken';

/**
 * Verifies a short-lived JWT access token from the Authorization header.
 * Never trust a token from a cookie or query string for API auth here —
 * header-based bearer tokens keep this stateless and CSRF-safe.
 */
export function requireAuth(req, res, next) {
  const header = req.headers.authorization;

  if (!header || !header.startsWith('Bearer ')) {
    return res.status(401).json({ error: 'Authentication required' });
  }

  const token = header.slice('Bearer '.length);

  try {
    const payload = jwt.verify(token, process.env.JWT_ACCESS_SECRET);
    req.user = { id: payload.sub, role: payload.role };
    next();
  } catch (err) {
    // Deliberately generic — don't reveal whether the token was expired,
    // malformed, or forged. That distinction is only useful to an attacker.
    return res.status(401).json({ error: 'Invalid or expired token' });
  }
}

/**
 * Role gate, applied after requireAuth. Composable: requireAuth, then requireRole('admin').
 */
export function requireRole(role) {
  return (req, res, next) => {
    if (req.user?.role !== role) {
      return res.status(403).json({ error: 'Insufficient permissions' });
    }
    next();
  };
}
