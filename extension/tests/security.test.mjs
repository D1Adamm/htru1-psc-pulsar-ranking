// Static guarantees: minimal permissions, no remote code, and PSC is the only host contacted.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const root = fileURLToPath(new URL("..", import.meta.url));
const manifest = JSON.parse(readFileSync(join(root, "manifest.json"), "utf8"));

function walk(dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? walk(path) : [path];
  });
}
const sources = walk(join(root, "src")).filter((p) => /\.(js|html|css)$/.test(p));
const read = (p) => readFileSync(p, "utf8");

test("manifest is MV3 with only the side panel permission and the PSC host", () => {
  assert.equal(manifest.manifest_version, 3);
  assert.deepEqual(manifest.permissions, ["sidePanel"]);
  assert.deepEqual(manifest.host_permissions, ["https://pulsars.nanograv.org/*"]);
  assert.equal(manifest.optional_permissions, undefined);
  assert.equal(manifest.externally_connectable, undefined);
  for (const script of manifest.content_scripts) assert.deepEqual(script.matches, ["https://pulsars.nanograv.org/*"]);
  // Milestone 2 adds exactly one thing: 'wasm-unsafe-eval', which ONNX Runtime's wasm
  // backend needs. Network access stays limited to the extension itself.
  assert.equal(manifest.content_security_policy.extension_pages, "script-src 'self' 'wasm-unsafe-eval'; object-src 'self'; connect-src 'self'");
});

test("every file the manifest names exists", () => {
  const paths = [
    manifest.background.service_worker,
    manifest.side_panel.default_path,
    ...manifest.content_scripts.flatMap((s) => s.js),
    ...manifest.web_accessible_resources.flatMap((r) => r.resources),
  ];
  for (const path of paths) assert.ok(statSync(join(root, path)).isFile(), path);
});

test("the only network call is the content script's fetch of the PSC plot URL", () => {
  // Milestone 5: the panel also reads its own packaged model files, by extension-local URL
  // only (connect-src 'self'), to check their sha256 before loading them.
  const runtimeFile = join("src", "sidepanel", "model_runtime.js");
  for (const path of sources) {
    const text = read(path);
    const name = relative(root, path);
    assert.doesNotMatch(text, /XMLHttpRequest|WebSocket|sendBeacon|EventSource|importScripts|new Function|\beval\s*\(/, name);
    const fetches = text.match(/\bfetch\s*\(/g) || [];
    if (name === join("src", "content", "detector.js")) {
      assert.equal(fetches.length, 1, "one fetch call");
      assert.match(text, /url = plotJsonUrl\(id\)/);
      assert.match(text, /fetch\(url,/);
    } else if (name === runtimeFile) {
      assert.equal(fetches.length, 1, "one extension-local read");
      assert.match(text, /fetch\(chrome\.runtime\.getURL\(path\)\)/);
    } else {
      assert.equal(fetches.length, 0, `${name} must not fetch`);
    }
  }
});

test("no hard-coded host other than PSC, and no remote scripts or styles", () => {
  for (const path of sources) {
    const urls = read(path).match(/https?:\/\/[^\s"'`)]+/g) || [];
    // The SVG namespace is an identifier, not a request.
    for (const url of urls) assert.ok(url.startsWith("https://pulsars.nanograv.org") || url === "http://www.w3.org/2000/svg", `${relative(root, path)}: ${url}`);
  }
  const html = read(join(root, manifest.side_panel.default_path));
  for (const [, src] of html.matchAll(/(?:src|href)="([^"]+)"/g)) assert.ok(!/^[a-z]+:/i.test(src), src);
});

test("nothing is persisted: no storage permission or storage API use", () => {
  for (const path of sources) assert.doesNotMatch(read(path), /chrome\.storage|localStorage|indexedDB/, relative(root, path));
});

const sha256 = (path) => createHash("sha256").update(readFileSync(path)).digest("hex");

test("ONNX Runtime is loaded only from the vendored copy, single-threaded, with no proxy", () => {
  const runtime = read(join(root, "src", "sidepanel", "model_runtime.js"));
  assert.match(runtime, /import\("\.\.\/\.\.\/vendor\/ort\/ort\.wasm\.bundle\.min\.mjs"\)/);
  assert.match(runtime, /chrome\.runtime\.getURL\("vendor\/ort\/ort-wasm-simd-threaded\.wasm"\)/);
  assert.match(runtime, /numThreads = 1/);
  assert.match(runtime, /proxy = false/);
  for (const path of sources) assert.doesNotMatch(read(path), /onnxruntime-web["']|cdn\.|jsdelivr|unpkg/, relative(root, path));
});

test("vendored ONNX Runtime files, when present, match the pinned hashes", () => {
  const lock = JSON.parse(read(join(root, "vendor-ort.lock.json")));
  const pkg = JSON.parse(read(join(root, "package.json")));
  assert.equal(pkg.devDependencies["onnxruntime-web"], lock.version, "package.json and the lock pin the same version");
  for (const [name, expected] of Object.entries(lock.files)) {
    const path = join(root, "vendor", "ort", name);
    if (existsSync(path)) assert.equal(sha256(path), expected, name);
  }
});

test("model files match the model card and stacker fixtures", () => {
  const card = JSON.parse(read(join(root, "models", "hybrid_e2", "model_card.json")));
  assert.equal(sha256(join(root, "models", "hybrid_e2", "cnn_e2.onnx")), card.cnn.onnx_sha256);
  assert.match(card.status, /not a probability/);
});

test("Milestone 5: every model card says the score is not a probability, and holds no candidate data", () => {
  for (const dir of readdirSync(join(root, "models"))) {
    const cardPath = join(root, "models", dir, "model_card.json");
    if (!existsSync(cardPath)) continue;
    const text = read(cardPath);
    const card = JSON.parse(text);
    assert.match(card.status, /not a probability/, dir);
    assert.doesNotMatch(text, /plot_id|"\d{7,9}"/, `${dir}: no plot IDs`);
    assert.doesNotMatch(text, /https?:\/\//, `${dir}: no URLs`);
  }
});

test("Milestone 4: core modules stay pure (no browser, storage or network APIs)", () => {
  for (const path of walk(join(root, "src", "core")).filter((p) => p.endsWith(".js"))) {
    const text = read(path);
    assert.doesNotMatch(text, /\bchrome\.|\bdocument\.|\bwindow\.|\bfetch\s*\(|localStorage|indexedDB|\bcaches\.(open|match|keys|delete)\b/, relative(root, path));
  }
});

test("Milestone 4: the content script's fetch is cancellable, time-limited and size-capped", () => {
  const text = read(join(root, "src", "content", "detector.js"));
  assert.match(text, /AbortSignal\.timeout\(FETCH_TIMEOUT_MS\)/);
  assert.match(text, /fetch\(url, \{.*\bsignal \}\)/);
  assert.match(text, /MAX_RESPONSE_CHARS/);
  assert.match(text, /validRequestId\(message\.requestId\)/);
  assert.doesNotMatch(text, /method:\s*["'](POST|PUT|DELETE|PATCH)/i, "GET only");
  // The panel cancels through a message, never by contacting PSC itself.
  const panel = read(join(root, "src", "sidepanel", "sidepanel.js"));
  assert.match(panel, /type: "psc:cancel-fetch"/);
});
