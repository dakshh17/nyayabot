import { logger } from '../utils/logger.js';

export function errorHandler(err, req, res, _next) {
  logger.error({ err, path: req.path, method: req.method }, 'Unhandled error');

  const isProd = process.env.NODE_ENV === 'production';

  res.status(err.statusCode || 500).json({
    error: isProd ? 'Internal server error' : err.message,
    // Stack traces only ever go to server logs, never to the client.
    ...(isProd ? {} : { stack: err.stack })
  });
}

export function notFoundHandler(req, res) {
  res.status(404).json({ error: 'Route not found' });
}
