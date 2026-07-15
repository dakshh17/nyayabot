import 'dotenv/config';
import express from 'express';
import helmet from 'helmet';
import cors from 'cors';
import cookieParser from 'cookie-parser';
import pinoHttp from 'pino-http';

import path from 'node:path';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const publicDir = path.join(__dirname, '..', 'public');
const hasFrontendBuild = fs.existsSync(path.join(publicDir, 'index.html'));

import { logger } from './utils/logger.js';
import { assertRequiredEnv } from './utils/envCheck.js';

assertRequiredEnv();

import { apiLimiter } from './middleware/rateLimiter.js';
import { errorHandler, notFoundHandler } from './middleware/errorHandler.js';
import authRoutes from './routes/auth.routes.js';
import queryRoutes from './routes/query.routes.js';
import { query } from './config/db.js';

const app = express();

// Behind a reverse proxy (Docker, nginx, most hosting platforms), every
// request otherwise looks like it comes from the proxy's IP — which
// silently breaks per-IP rate limiting (everyone shares one bucket).
// '1' trusts exactly one hop, matching a typical single reverse-proxy setup.
if (process.env.TRUST_PROXY === 'true') {
  app.set('trust proxy', 1);
}

// A single unexpected throw outside a route's try/catch, or an unhandled
// promise rejection, should never silently corrupt state or crash without
// a trace. Log it, then exit so the process manager (Docker, PM2) restarts
// cleanly rather than continuing in a possibly-broken state.
process.on('uncaughtException', (err) => {
  logger.fatal({ err }, 'Uncaught exception — shutting down');
  process.exit(1);
});
process.on('unhandledRejection', (err) => {
  logger.fatal({ err }, 'Unhandled promise rejection — shutting down');
  process.exit(1);
});

// --- Security middleware, applied before anything touches a route ---
app.use(helmet());
app.use(
  cors({
    origin: process.env.ALLOWED_ORIGIN,
    credentials: true
  })
);
app.use(express.json({ limit: '100kb' })); // small limit — this API never needs large payloads
app.use(cookieParser());
app.use(pinoHttp({ logger }));
app.use(apiLimiter);

// --- Routes ---
app.use('/api/auth', authRoutes);
app.use('/api/query', queryRoutes);

app.get('/health', async (req, res) => {
  try {
    await query('SELECT 1');
    res.json({ status: 'ok', db: 'connected' });
  } catch (err) {
    logger.error({ err }, 'Health check: database unreachable');
    res.status(503).json({ status: 'degraded', db: 'unreachable' });
  }
});

if (hasFrontendBuild) {
  app.use(express.static(publicDir));
  app.get('*', (req, res, next) => {
    if (req.path.startsWith('/api') || req.path === '/health') return next();
    res.sendFile(path.join(publicDir, 'index.html'));
  });
}

// --- Error handling, always last ---
app.use(notFoundHandler);
app.use(errorHandler);

const port = process.env.PORT || 4000;
app.listen(port, () => {
  logger.info(`NyayaBot API listening on port ${port}`);
});
