import { Router } from 'express';
import { z } from 'zod';
import { validateBody } from '../middleware/validate.js';
import { loginLimiter, signupLimiter, refreshLimiter, lightLimiter } from '../middleware/rateLimiter.js';
import { requireAuth } from '../middleware/auth.js';
import { signup, login, refresh, logout, logoutAll, me } from '../controllers/auth.controller.js';

const router = Router();

const credentialsSchema = z.object({
  email: z.string().email().max(255),
  // Length bounds matter both for security and to stop absurd payloads
  // from reaching bcrypt, which is deliberately slow.
  password: z.string().min(10).max(128)
});

router.post('/signup', signupLimiter, validateBody(credentialsSchema), signup);
router.post('/login', loginLimiter, validateBody(credentialsSchema), login);
router.post('/refresh', refreshLimiter, refresh);
router.post('/logout', lightLimiter, logout);
router.post('/logout-all', requireAuth, lightLimiter, logoutAll);
router.get('/me', requireAuth, lightLimiter, me);

export default router;
