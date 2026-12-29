// Build the ready-to-load release zip: only the files the browser needs, with the
// deployed model and ONNX Runtime Web included.
//
//   npm ci && npm run vendor && npm run package
//
// Every model and runtime file is checked against its pinned sha256 first. The zip and
// its unpacked folder go to dist/ (git-ignored).
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { cpSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { DEPLOYED_MODEL } from "../src/core/model_config.js";

const root = fileURLToPath(new URL("..", import.meta.url));
const { version } = JSON.parse(readFileSync(join(root, "manifest.json"), "utf8"));
const lock = JSON.parse(readFileSync(join(root, "vendor-ort.lock.json"), "utf8"));
const dist = join(root, "dist");
const name = "psc-candidate-assistant";
const zip = `${name}-${version}.zip`;

const hashOf = (key) => DEPLOYED_MODEL.artifacts[`${key.replace(/[A-Z]/g, (c) => `_${c.toLowerCase()}`)}_sha256`];
const pinned = Object.entries(DEPLOYED_MODEL.files)
  .filter(([key]) => hashOf(key))
  .map(([key, file]) => [file, hashOf(key)]);
for (const [file, hash] of Object.entries(lock.files)) pinned.push([`vendor/ort/${file}`, hash]);
for (const [file, hash] of pinned) {
  const actual = createHash("sha256").update(readFileSync(join(root, file))).digest("hex");
  if (actual !== hash) throw new Error(`${file}: sha256 ${actual} is not the pinned ${hash}`);
}

const files = ["manifest.json", "src", ...Object.values(DEPLOYED_MODEL.files), ...Object.keys(lock.files).map((f) => `vendor/ort/${f}`)];
rmSync(join(dist, name), { recursive: true, force: true });
rmSync(join(dist, zip), { force: true });
for (const file of files) {
  const target = join(dist, name, file);
  mkdirSync(dirname(target), { recursive: true });
  cpSync(join(root, file), target, { recursive: true, filter: (path) => !path.endsWith(".DS_Store") });
}
writeFileSync(join(dist, name, "vendor/ort/LICENSE.txt"), `ONNX Runtime Web ${lock.version} (https://github.com/microsoft/onnxruntime)

MIT License

Copyright (c) Microsoft Corporation

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
`);
execFileSync("zip", ["-qrX", zip, name], { cwd: dist });
console.log(`dist/${zip}: ${pinned.length} pinned files checked`);
