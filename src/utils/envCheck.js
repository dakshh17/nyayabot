import { logger } from './logger.js';

const REQUIRED = ['DATABASE_URL', 'JWT_ACCESS_SECRET', 'GEMINI_API_KEY', 'ALLOWED_ORIGIN'];

/**
 * Fails fast at boot if a required secret or config value is missing,
 * rather than letting the server start successfully and then fail
 * unpredictably per-request (every login 500ing, CORS behaving
 * undefined) — a deploy-time crash here is far cheaper to catch than a
 * runtime one discovered by a user.
 */
export function assertRequiredEnv() {
  const missing = REQUIRED.filter((key) => !process.env[key] || process.env[key].trim() === '');

  if (missing.length > 0) {
    logger.fatal({ missing }, 'Missing required environment variables — refusing to start');
    console.error(`\nMissing required environment variables: ${missing.join(', ')}`);
    console.error('Copy .env.example to .env and fill these in before starting the server.\n');
    process.exit(1);
  }

  if (process.env.JWT_ACCESS_SECRET.length < 32) {
    logger.fatal('JWT_ACCESS_SECRET is too short — use at least 32 random characters');
    process.exit(1);
  }
}
