// Copy the pinned ONNX Runtime Web files from node_modules into vendor/ort/, verifying
// sha256 hashes from vendor-ort.lock.json. The extension loads ONNX Runtime only from
// these local files, never from a CDN.
//
//   npm ci          installs onnxruntime-web at the exact version in package-lock.json
//   npm run vendor  copies and verifies the two files the extension uses
//
// vendor/ is git-ignored: the wasm binary is about 15 MB.
import { createHash } from "node:crypto";
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const lock = JSON.parse(readFileSync(`${root}vendor-ort.lock.json`, "utf8"));
const pkg = JSON.parse(readFileSync(`${root}node_modules/onnxruntime-web/package.json`, "utf8"));
const sha256 = (path) => createHash("sha256").update(readFileSync(path)).digest("hex");

if (pkg.version !== lock.version) {
  console.error(`node_modules has onnxruntime-web ${pkg.version}; the lock pins ${lock.version}. Run npm ci.`);
  process.exit(1);
}
mkdirSync(`${root}vendor/ort`, { recursive: true });
for (const [name, expected] of Object.entries(lock.files)) {
  const source = `${root}node_modules/onnxruntime-web/dist/${name}`;
  const actual = sha256(source);
  if (actual !== expected) {
    console.error(`${name}: sha256 ${actual} does not match the lock (${expected}). Not copied.`);
    process.exit(1);
  }
  copyFileSync(source, `${root}vendor/ort/${name}`);
  console.log(`vendored ${name}`);
}
writeFileSync(
  `${root}vendor/ort/NOTICE.txt`,
  `ONNX Runtime Web ${pkg.version} (${pkg.license}), (c) Microsoft Corporation.\nCopied unmodified from the npm package onnxruntime-web; see https://github.com/microsoft/onnxruntime.\n`,
);
console.log(`ONNX Runtime Web ${pkg.version} vendored into vendor/ort/`);
