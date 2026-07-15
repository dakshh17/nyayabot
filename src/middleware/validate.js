/**
 * Wraps a zod schema into Express middleware. Validates and replaces
 * req.body with the parsed, coerced result so downstream code only ever
 * sees safe, shaped data — never raw user input.
 */
export function validateBody(schema) {
  return (req, res, next) => {
    const result = schema.safeParse(req.body);

    if (!result.success) {
      return res.status(400).json({
        error: 'Validation failed',
        details: result.error.issues.map((i) => ({
          path: i.path.join('.'),
          message: i.message
        }))
      });
    }

    req.body = result.data;
    next();
  };
}
