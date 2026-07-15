/**
 * Wraps fetch with a hard timeout via AbortController. Without this, a
 * slow or hung external API (embedding or LLM provider) ties up the
 * request indefinitely — under load that exhausts server resources and
 * takes the whole app down for everyone, not just the slow request.
 */
export async function fetchWithTimeout(url, options = {}, timeoutMs = 10000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } catch (err) {
    if (err.name === 'AbortError') {
      throw new Error(`Request timed out after ${timeoutMs}ms`);
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}
