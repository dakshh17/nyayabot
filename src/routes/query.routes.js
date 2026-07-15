import { Router } from 'express';
import { z } from 'zod';
import { requireAuth } from '../middleware/auth.js';
import { validateBody } from '../middleware/validate.js';
import { queryLimiter, lightLimiter } from '../middleware/rateLimiter.js';
import { askQuestion, getHistory } from '../controllers/query.controller.js';

const router = Router();

const questionSchema = z.object({
  question: z.string().trim().min(3).max(1000)
});

router.post('/', requireAuth, queryLimiter, validateBody(questionSchema), askQuestion);
router.get('/history', requireAuth, lightLimiter, getHistory);

export default router;
