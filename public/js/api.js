/** Typed fetch wrapper with GET de-duplication, TTL cache, and 429 backoff. */

export class ApiError extends Error {
  constructor(message, status, retryAfter = 0) {
    super(message);
    this.status = status;
    this.retryAfter = retryAfter;
  }
}

const DEFAULT_TTL_MS = 60_000;
const cache = new Map();
const inflight = new Map();

export function clearApiCache(prefix = "") {
  for (const key of [...cache.keys()]) {
    if (!prefix || key.startsWith(prefix)) cache.delete(key);
  }
}

async function request(path, options) {
  const init = { ...options };
  if (init.body && !(init.body instanceof FormData)) {
    init.headers = { "Content-Type": "application/json", ...(init.headers || {}) };
  }
  const res = await fetch(path, init);
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {
      /* ignore */
    }
    const retryAfter = Number(res.headers.get("Retry-After") || 0);
    throw new ApiError(
      typeof detail === "string" ? detail : JSON.stringify(detail),
      res.status,
      retryAfter,
    );
  }
  const type = res.headers.get("content-type") || "";
  if (type.includes("application/json")) return res.json();
  return res;
}

export async function api(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  if (method !== "GET") {
    clearApiCache();
    return request(path, options);
  }

  // Collapse duplicate in-flight GETs (repeated renders) into one network call.
  const existing = inflight.get(path);
  if (existing) return existing;

  const promise = request(path, options).finally(() => inflight.delete(path));
  inflight.set(path, promise);
  return promise;
}

/** Cached GET — repeated reads during a demo never re-hit the server. */
export async function apiCached(path, ttlMs = DEFAULT_TTL_MS) {
  const hit = cache.get(path);
  if (hit && hit.expires > Date.now()) return hit.value;
  const value = await api(path);
  cache.set(path, { value, expires: Date.now() + ttlMs });
  return value;
}

/** Retry once after the server-provided Retry-After, capped so UX stays snappy. */
export async function apiWithBackoff(path, options = {}, maxWaitMs = 4000) {
  try {
    return await api(path, options);
  } catch (err) {
    if (err instanceof ApiError && err.status === 429) {
      const waitMs = Math.min(Math.max(err.retryAfter, 1) * 1000, maxWaitMs);
      await new Promise((resolve) => setTimeout(resolve, waitMs));
      return api(path, options);
    }
    throw err;
  }
}
