import pino from 'pino';

// Redact anything that could leak secrets or credentials into logs.
export const logger = pino({
  level: process.env.NODE_ENV === 'production' ? 'info' : 'debug',
  redact: {
    paths: [
      'req.headers.authorization',
      'req.headers.cookie',
      'password',
      'password_hash',
      'token',
      'refreshToken',
      'accessToken',
      '*.apiKey',
      '*.GEMINI_API_KEY'
    ],
    censor: '[redacted]'
  }
});
