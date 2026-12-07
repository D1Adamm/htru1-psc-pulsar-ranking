// Artifact integrity (Milestone 5): the panel loads a model file only if its sha256 matches
// the value in core/model_config.js. The deployed model's files are built locally rather
// than committed, so this guarantees that what runs is exactly what was parity-tested.
// Pure: uses only the Web Crypto API, which browsers and Node both provide.

/** Lower-case hex sha256 of bytes (Uint8Array or ArrayBuffer). */
export async function sha256Hex(bytes) {
  const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}

/** Resolve to `bytes` if their sha256 is `expected`; otherwise reject with a reviewer-readable message. */
export async function verifiedBytes(bytes, expected, what) {
  if (typeof expected !== "string" || !/^[0-9a-f]{64}$/.test(expected)) throw new Error(`no expected sha256 for ${what}`);
  const actual = await sha256Hex(bytes);
  if (actual !== expected) {
    throw new Error(`${what} is not the tested version (sha256 ${actual.slice(0, 12)}…, expected ${expected.slice(0, 12)}…)`);
  }
  return bytes;
}
