// Bounded in-memory LRU cache. Pure; no browser APIs, nothing persisted.
//
// Bounded three ways: entry count, an approximate byte budget, and an optional
// time-to-live. Recency is the Map's insertion order (get() re-inserts).

/**
 * @param {object} [options]
 * @param {number} [options.maxEntries=50]
 * @param {number} [options.maxBytes=Infinity]  budget over the `bytes` given to set()
 * @param {number} [options.ttlMs=Infinity]     entries older than this are misses
 * @param {() => number} [options.now]
 */
export function createLru({ maxEntries = 50, maxBytes = Infinity, ttlMs = Infinity, now = () => Date.now() } = {}) {
  if (!(maxEntries >= 1)) throw new Error("maxEntries must be at least 1");
  const map = new Map(); // key -> { value, bytes, at }
  let bytes = 0;
  const counters = { hits: 0, misses: 0, evictions: 0, expirations: 0, rejected: 0 };

  const drop = (key) => {
    const entry = map.get(key);
    if (!entry) return false;
    bytes -= entry.bytes;
    map.delete(key);
    return true;
  };
  const expired = (entry) => now() - entry.at > ttlMs;

  function evict() {
    for (const key of map.keys()) {
      if (map.size <= maxEntries && bytes <= maxBytes) break;
      drop(key);
      counters.evictions++;
    }
  }

  return {
    get(key) {
      const entry = map.get(key);
      if (!entry) {
        counters.misses++;
        return undefined;
      }
      if (expired(entry)) {
        drop(key);
        counters.expirations++;
        counters.misses++;
        return undefined;
      }
      map.delete(key);
      map.set(key, entry);
      counters.hits++;
      return entry.value;
    },
    /** True when present and not expired; does not change recency or counters. */
    has(key) {
      const entry = map.get(key);
      return Boolean(entry) && !expired(entry);
    },
    /** Returns false (and stores nothing) when one value alone exceeds the byte budget. */
    set(key, value, { bytes: size = 0 } = {}) {
      drop(key);
      if (size > maxBytes) {
        counters.rejected++;
        return false;
      }
      map.set(key, { value, bytes: size, at: now() });
      bytes += size;
      evict();
      return true;
    },
    delete: drop,
    /** Delete every entry for which `predicate(key, value)` is true; returns the count. */
    deleteWhere(predicate) {
      let n = 0;
      for (const [key, entry] of [...map]) if (predicate(key, entry.value) && drop(key)) n++;
      return n;
    },
    clear() {
      map.clear();
      bytes = 0;
    },
    get size() {
      return map.size;
    },
    keys: () => [...map.keys()],
    stats: () => ({ entries: map.size, bytes, maxEntries, maxBytes, ttlMs, ...counters }),
  };
}
