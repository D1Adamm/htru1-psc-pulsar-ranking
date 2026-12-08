// Screenshot matrix and accessibility check for the design workflow (DESIGN.md §11).
//
//   node tools/design-check.mjs --url <file:// or http://127.0.0.1 URL> --out <dir>
//        [--widths 320,360,420,560] [--themes light,dark] [--height 900] [--forced]
//        [--name <label>] [--hash <#fragment>[,<#fragment>...]]
//
// Launches headless Chrome with a throwaway profile, renders the page at each width and
// colour scheme, saves a full-page PNG, and runs axe-core (pinned dev dependency,
// node_modules/axe-core) against WCAG 2.2 A/AA plus best practices. Writes
// <out>/axe.json with every violation and prints a one-line summary per render.
//
// Local pages only: the URL must be file:// or http(s)://127.0.0.1 / localhost, so this
// can never be pointed at PSC. Test tooling only; the extension never loads axe-core.

import { spawn } from "node:child_process";
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, a, i, all) => (a.startsWith("--") ? [...acc, [a.slice(2), all[i + 1]?.startsWith("--") || all[i + 1] === undefined ? "1" : all[i + 1]]] : acc), []),
);
const url = new URL(args.url ?? "");
if (!(url.protocol === "file:" || (/^https?:$/.test(url.protocol) && ["127.0.0.1", "localhost"].includes(url.hostname)))) {
  throw new Error("design-check renders local pages only (file:// or http://127.0.0.1)");
}
const out = args.out ?? "design-check-out";
const widths = (args.widths ?? "320,360,420,560").split(",").map(Number);
const themes = (args.themes ?? "light,dark").split(",");
const height = Number(args.height ?? 900);
const hashes = args.hash ? args.hash.split(",") : [""];
const name = args.name ?? "page";
const chrome = process.env.CHROME ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const axeSource = readFileSync(join(root, "node_modules", "axe-core", "axe.min.js"), "utf8");
mkdirSync(out, { recursive: true });

const profile = mkdtempSync(join(tmpdir(), "design-check-"));
const port = 9400 + Math.floor(Math.random() * 400);
const proc = spawn(chrome, ["--headless=new", `--remote-debugging-port=${port}`, "--remote-debugging-address=127.0.0.1", `--user-data-dir=${profile}`, "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--hide-scrollbars", "about:blank"], { stdio: "ignore" });
let cleaned = false;
const cleanup = () => {
  if (cleaned) return;
  cleaned = true;
  proc.kill();
  try {
    rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
  } catch {
    // Chrome may still be flushing its throwaway profile; the OS temp folder clears it.
  }
};
process.on("exit", cleanup);

let target;
for (let i = 0; i < 50 && !target; i++) {
  await new Promise((r) => setTimeout(r, 200));
  try {
    target = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === "page");
  } catch {}
}
if (!target) throw new Error("headless Chrome did not start");
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let id = 0;
const pending = new Map();
const waiters = [];
ws.onmessage = (e) => {
  const m = JSON.parse(e.data);
  if (pending.has(m.id)) {
    pending.get(m.id)(m);
    pending.delete(m.id);
  } else if (m.method) waiters.filter((w) => w.method === m.method).forEach((w) => w.resolve(m));
};
const send = (method, params = {}) =>
  new Promise((resolve, reject) => {
    const i = ++id;
    pending.set(i, (m) => (m.error ? reject(new Error(`${method}: ${m.error.message}`)) : resolve(m.result)));
    ws.send(JSON.stringify({ id: i, method, params }));
  });
const once = (method) => new Promise((resolve) => waiters.push({ method, resolve }));
await send("Page.enable");

const report = { url: String(url), axe: (await import(join(root, "node_modules", "axe-core", "package.json"), { with: { type: "json" } })).default.version, renders: [] };
for (const hash of hashes) {
  for (const theme of themes) {
    for (const forced of args.forced ? [false, true] : [false]) {
      for (const width of widths) {
        await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 2, mobile: false });
        await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: theme }, { name: "forced-colors", value: forced ? "active" : "none" }, { name: "prefers-reduced-motion", value: "reduce" }] });
        const loaded = once("Page.loadEventFired");
        await send("Page.navigate", { url: String(url).replace(/#.*$/, "") + hash });
        await Promise.race([loaded, new Promise((r) => setTimeout(r, 4000))]);
        await new Promise((r) => setTimeout(r, 400)); // let canvases and fonts settle
        const metrics = await send("Runtime.evaluate", { expression: "({ scrollWidth: document.documentElement.scrollWidth, clientWidth: document.documentElement.clientWidth, height: document.documentElement.scrollHeight })", returnByValue: true });
        const shot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
        const label = `${name}${hash ? "-" + hash.replace(/[^a-z0-9-]/gi, "") : ""}-${width}-${theme}${forced ? "-forced" : ""}`;
        writeFileSync(join(out, `${label}.png`), Buffer.from(shot.data, "base64"));
        await send("Runtime.evaluate", { expression: axeSource });
        const axe = await send("Runtime.evaluate", {
          expression: `axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"] }, resultTypes: ["violations", "incomplete"] }).then((r) => ({ violations: r.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.length, targets: v.nodes.slice(0, 4).map((n) => n.target.join(" ")) })), incomplete: r.incomplete.map((v) => ({ id: v.id, nodes: v.nodes.length })) }))`,
          awaitPromise: true,
          returnByValue: true,
        });
        const m = metrics.result.value;
        const r = { label, width, theme, forced, hash, horizontalOverflow: m.scrollWidth > m.clientWidth, pageHeight: m.height, ...axe.result.value };
        report.renders.push(r);
        console.log(`${label}: ${r.violations.length} violation(s)${r.violations.length ? " [" + r.violations.map((v) => `${v.id}×${v.nodes}`).join(", ") + "]" : ""}${r.horizontalOverflow ? " HORIZONTAL OVERFLOW" : ""}`);
      }
    }
  }
}
writeFileSync(join(out, "axe.json"), JSON.stringify(report, null, 2) + "\n");
ws.close();
cleanup();
process.exit(0);
