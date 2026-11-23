// Static guarantees: minimal permissions, no remote code, and PSC is the only host contacted.
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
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
  assert.match(manifest.content_security_policy.extension_pages, /connect-src 'self'/);
  assert.doesNotMatch(manifest.content_security_policy.extension_pages, /unsafe-eval|https?:/);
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
  for (const path of sources) {
    const text = read(path);
    const name = relative(root, path);
    assert.doesNotMatch(text, /XMLHttpRequest|WebSocket|sendBeacon|EventSource|importScripts|new Function|\beval\s*\(/, name);
    const fetches = text.match(/\bfetch\s*\(/g) || [];
    if (name === join("src", "content", "detector.js")) {
      assert.equal(fetches.length, 1, "one fetch call");
      assert.match(text, /url = plotJsonUrl\(id\)/);
      assert.match(text, /fetch\(url,/);
    } else {
      assert.equal(fetches.length, 0, `${name} must not fetch`);
    }
  }
});

test("no hard-coded host other than PSC, and no remote scripts or styles", () => {
  for (const path of sources) {
    const urls = read(path).match(/https?:\/\/[^\s"'`)]+/g) || [];
    for (const url of urls) assert.ok(url.startsWith("https://pulsars.nanograv.org"), `${relative(root, path)}: ${url}`);
  }
  const html = read(join(root, manifest.side_panel.default_path));
  for (const [, src] of html.matchAll(/(?:src|href)="([^"]+)"/g)) assert.ok(!/^[a-z]+:/i.test(src), src);
});

test("nothing is persisted: no storage permission or storage API use", () => {
  for (const path of sources) assert.doesNotMatch(read(path), /chrome\.storage|localStorage|indexedDB/, relative(root, path));
});
