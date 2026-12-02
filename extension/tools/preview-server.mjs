// Local preview of the side panel without loading the extension (synthetic fixtures only).
//
//   node tools/preview-server.mjs [port]     then open
//   http://127.0.0.1:<port>/src/sidepanel/sidepanel.html?preview=narrow_pulse_200_bins
//
// Serves this folder on 127.0.0.1 and injects a minimal stand-in for the `chrome` APIs
// the panel touches, so the preview path (fixtures, the bundled model, the plots and
// the diagnostics panel) runs in any browser. No PSC data and no network beyond
// localhost; nothing here ships in the extension.

import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize, sep } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const port = Number(process.argv[2] ?? 8765);
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json", ".css": "text/css", ".wasm": "application/wasm", ".onnx": "application/octet-stream" };
const SHIM = `<script>
  window.chrome = {
    runtime: { id: "preview", getURL: (p) => location.origin + "/" + p, onMessage: { addListener() {} } },
    tabs: { query: async () => [], sendMessage: async () => ({}), onActivated: { addListener() {} }, onUpdated: { addListener() {} } },
  };
</script>`;

createServer(async (req, res) => {
  const path = normalize(decodeURIComponent(new URL(req.url, "http://x").pathname)).replace(/^([/\\])+/, "");
  const file = join(root, path);
  if (!file.startsWith(root) || path.split(sep).includes("node_modules")) {
    res.writeHead(403).end();
    return;
  }
  try {
    let body = await readFile(file);
    if (path === join("src", "sidepanel", "sidepanel.html")) body = body.toString().replace("<head>", `<head>${SHIM}`);
    res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream", "cache-control": "no-store" }).end(body);
  } catch {
    res.writeHead(404).end();
  }
}).listen(port, "127.0.0.1", () => console.log(`preview: http://127.0.0.1:${port}/src/sidepanel/sidepanel.html?preview=narrow_pulse_200_bins`));
