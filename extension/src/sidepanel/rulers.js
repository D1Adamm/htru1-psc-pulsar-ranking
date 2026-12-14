// Comparison rulers (DESIGN.md §2): one axis, a mark per class, the candidate as an ink tick.
// Display only. Ported from the Milestone 6 prototype (design/prototypes/shared/plots.js).
// Milestone 6 change: marks that would overlap are stacked instead of drawn on top of each
// other, and a measurement ruler can show its two end values.

export const CLASSES = [
  { key: "known_pulsar", name: "Known pulsar", short: "Pulsar", color: "--class-pulsar" },
  { key: "rfi", name: "RFI", short: "RFI", color: "--class-rfi" },
  { key: "noise", name: "Noise", short: "Noise", color: "--class-noise" },
];

const SVG = "http://www.w3.org/2000/svg";
export const svgEl = (name, attrs = {}) => {
  const node = document.createElementNS(SVG, name);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  return node;
};

/** A class mark: filled circle (known pulsar), cross (RFI) or ring (noise). */
export function mark(svg, key, cx, cy, r = 3.5) {
  const color = `var(${CLASSES.find((c) => c.key === key).color})`;
  if (key === "known_pulsar") svg.append(svgEl("circle", { cx, cy, r, fill: color, class: `m m-${key}` }));
  else if (key === "noise") svg.append(svgEl("circle", { cx, cy, r: r - 0.5, fill: "none", stroke: color, "stroke-width": 1.5, class: `m m-${key}` }));
  else {
    const g = svgEl("g", { stroke: color, "stroke-width": 1.6, class: `m m-${key}` });
    g.append(svgEl("line", { x1: cx - r, y1: cy - r, x2: cx + r, y2: cy + r }), svgEl("line", { x1: cx - r, y1: cy + r, x2: cx + r, y2: cy - r }));
    svg.append(g);
  }
}

/**
 * Assign each x a stacking level so that no two marks on the same level are closer than
 * `gap` px. Returns levels in the input order. Greedy, left to right, lowest free level.
 */
export function stackLevels(xs, gap, maxLevel = Infinity) {
  const order = xs.map((x, i) => [x, i]).sort((a, b) => a[0] - b[0]);
  const lastX = [];
  const levels = new Array(xs.length).fill(0);
  for (const [x, i] of order) {
    let level = lastX.findIndex((lx) => x - lx >= gap);
    if (level < 0) level = lastX.length < maxLevel + 1 ? lastX.length : lastX.indexOf(Math.min(...lastX));
    lastX[level] = x;
    levels[i] = level;
  }
  return levels;
}

/**
 * One measurement ruler. `refs` is {known_pulsar, rfi, noise} → number. Marks that fall
 * within one mark width of each other stack upward, so every class stays visible.
 * options: width (CSS px), domain [lo, hi], format (end labels), endLabels, struck.
 */
export function ruler({ value, refs, domain, label, width = 300, format = (v) => String(v), endLabels = true, struck = false }) {
  const r = 4;
  const step = 9;
  const [lo, hi] = domain;
  const pad = 6;
  const x = (v) => pad + ((Math.min(Math.max(v, lo), hi) - lo) / (hi - lo || 1)) * (width - 2 * pad);
  const marks = CLASSES.map((c) => [c.key, refs?.[c.key]]).filter(([, v]) => Number.isFinite(v));
  const levels = stackLevels(marks.map(([, v]) => x(v)), 2 * r + 2);
  const top = 4 + step * Math.max(0, ...levels);
  const axisY = top + 10;
  const height = axisY + (endLabels ? 14 : 5);
  const svg = svgEl("svg", { viewBox: `0 0 ${width} ${height}`, width: "100%", role: "img", "aria-label": label, class: "ruler", preserveAspectRatio: "none" });
  svg.style.height = `${height}px`;
  svg.append(svgEl("line", { x1: pad, x2: width - pad, y1: axisY + 0.5, y2: axisY + 0.5, class: "axis" }));
  marks.forEach(([key, v], i) => mark(svg, key, x(v), axisY - 5 - step * levels[i], r));
  if (Number.isFinite(value)) {
    const tx = Math.round(x(value)) + 0.5;
    svg.append(svgEl("line", { x1: tx, x2: tx, y1: 1, y2: axisY + 5, class: `tick${struck ? " struck" : ""}` }));
  }
  if (endLabels) {
    const a = svgEl("text", { x: pad, y: height - 2, class: "end" });
    a.textContent = format(lo);
    const b = svgEl("text", { x: width - pad, y: height - 2, "text-anchor": "end", class: "end" });
    b.textContent = format(hi);
    svg.append(a, b);
  }
  return svg;
}
