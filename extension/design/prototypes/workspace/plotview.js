// Plots tab of the Research Workspace prototype: one large view at a time, chosen with a
// segmented control, plus a phase cursor that marks the same pulse phase on a heatmap and
// on the profile beneath it. Display only: the cursor never changes the data.

import { heatmap, linePlot, peakPhase, profileOf } from "../shared/plots.js";
import { maskedRows } from "../shared/data.js";

export const PLOT_VIEWS = [
  { id: "fvp", label: "Frequency–phase" },
  { id: "tvp", label: "Time–phase" },
  { id: "profile", label: "Profile" },
  { id: "dm", label: "DM curve" },
];

const h = (tag, attrs = {}, ...children) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") n.className = v;
    else if (k === "text") n.textContent = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? "" : String(v));
  }
  n.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return n;
};

const f1 = (v) => (v < 0 ? `−${Math.abs(v).toFixed(1)}` : v.toFixed(1));
const NB = "\u00a0"; // no-break space before units

/** Area of the profile, for captions: phase of the peak and level at a phase. */
function profileStats(profile) {
  const lo = Math.min(...profile);
  const hi = Math.max(...profile);
  return { lo, hi, peak: peakPhase(profile) };
}

/**
 * Build the Plots view for one result. Returns {root, draw} where draw() repaints every
 * canvas at its current size (call on resize, theme change and when the tab is shown).
 */
export function buildPlots(result, { plot, onPlotChange }) {
  const { payload, summary } = result;
  const profile = payload.profile ?? profileOf(payload.FvP);
  const stats = profileStats(profile);
  const nBins = profile.length;
  let phase = Math.round(stats.peak * 1000) / 1000; // cursor starts at the profile peak
  let current = PLOT_VIEWS.some((v) => v.id === plot) ? plot : "fvp";

  const root = h("div", { class: "plots" });
  const seg = h("div", { class: "segmented", role: "group", "aria-label": "Plot shown" });
  const stage = h("div", { class: "plot-stage" });
  root.append(seg, stage);

  const buttons = PLOT_VIEWS.map((v) =>
    h("button", { type: "button", class: "seg", "aria-pressed": String(v.id === current), "data-plot": v.id, text: v.label, onclick: () => select(v.id, true) }),
  );
  seg.append(...buttons);

  let painters = [];
  let cursorTargets = [];

  const xHeat = (p, w) => (p / 2) * w;
  // linePlot maps sample i of the 2-cycle series to pad + i/(2n-1) * (w - 2 pad); bin b
  // is centred on phase (b + 0.5) / n, so phase p sits at sample p*n - 0.5.
  const xLine = (p, w) => 4 + ((p * nBins - 0.5) / (2 * nBins - 1)) * (w - 8);

  function levelAt(p) {
    const bin = Math.min(nBins - 1, Math.max(0, Math.floor((p % 1) * nBins)));
    return (profile[bin] - stats.lo) / (stats.hi - stats.lo || 1);
  }

  function placeCursor() {
    for (const { el, frame, map } of cursorTargets) el.style.transform = `translateX(${map(phase, frame.clientWidth)}px)`;
    const out = root.querySelector(".cursor-readout");
    if (out) out.textContent = `Phase ${phase.toFixed(2)} (cycle ${phase < 1 ? 1 : 2}). Profile at ${Math.round(100 * levelAt(phase))}% of its range.`;
    const range = root.querySelector(".cursor-range");
    if (range && Number(range.value) !== phase) range.value = String(phase);
  }

  function attachPointer(frame, map) {
    const set = (e) => {
      const r = frame.getBoundingClientRect();
      const w = r.width;
      // invert the frame's own phase mapping
      const x = Math.min(Math.max(e.clientX - r.left, 0), w);
      let p = map === xHeat ? (2 * x) / w : ((x - 4) / (w - 8)) * (2 * nBins - 1) / nBins + 0.5 / nBins;
      phase = Math.round(Math.min(Math.max(p, 0), 2) * 200) / 200;
      placeCursor();
    };
    frame.addEventListener("pointermove", (e) => (e.pointerType === "mouse" || e.buttons) && set(e));
    frame.addEventListener("pointerdown", set);
  }

  function frameFor(canvas, map, heat) {
    const cursor = map ? h("div", { class: heat ? "cursor cursor-heat" : "cursor cursor-line", "aria-hidden": "true" }) : null;
    const frame = h("div", { class: "plot-frame" }, canvas, cursor);
    if (map) {
      cursorTargets.push({ el: cursor, frame, map });
      attachPointer(frame, map);
    }
    return frame;
  }

  const phaseTicks = () =>
    h("div", { class: "x-ticks", "aria-hidden": "true" }, ...["0", "0.5", "1", "1.5", "2"].map((t, i) => h("span", { style: `left:${i * 25}%`, text: t })));

  function yAxis(top, bottom, title) {
    return h("div", { class: "y-axis", "aria-hidden": "true" }, h("span", { text: top }), h("span", { class: "y-title", text: title }), h("span", { text: bottom }));
  }

  function heatFigure(kind) {
    const array = kind === "fvp" ? payload.FvP : payload.TvP;
    const masked = maskedRows(array).filter(Boolean).length;
    const rows = array.length;
    const peak = stats.peak.toFixed(2);
    const canvas = h("canvas", { width: 520, height: 300, role: "img" });
    const freq = summary.frequencyMHz;
    let top, bottom, title, axisText;
    if (kind === "fvp") {
      [bottom, top] = freq ? freq.map((f) => `${f.toFixed(0)}`) : ["1", String(rows)];
      title = freq ? "MHz" : "subband";
      axisText = freq ? `frequency ${freq[0].toFixed(0)}–${freq[1].toFixed(0)}${NB}MHz upward (${rows} subbands, lowest at the bottom)` : `subbands 1–${rows} upward`;
    } else {
      bottom = "1";
      top = String(rows);
      title = "subint";
      const secs = summary.observationSeconds;
      axisText = `subintegrations 1–${rows} upward, first at the bottom${secs ? ` (${secs.toFixed(0)}${NB}s in all)` : ""}`;
    }
    const name = kind === "fvp" ? "Frequency versus phase" : "Time versus phase";
    canvas.setAttribute(
      "aria-label",
      `${name}: ${rows} ${kind === "fvp" ? "subbands" : "subintegrations"} by ${array[0].length} phase bins, two cycles. Profile peak near phase ${peak}. ${masked ? `${masked} masked ${masked === 1 ? "row" : "rows"}, tinted.` : "No masked rows."}`,
    );
    const profCanvas = h("canvas", { width: 520, height: 120, role: "img", "aria-label": profileLabel() });
    const fig = h(
      "figure",
      { class: "plot-figure" },
      h("div", { class: "plot-grid" }, yAxis(top, bottom, title), frameFor(canvas, xHeat, true), h("span", { class: "y-axis y-axis-empty" }), frameFor(profCanvas, xLine, false), h("span"), phaseTicks()),
      h(
        "figcaption",
        {},
        h("strong", { text: kind === "fvp" ? "Frequency–phase. " : "Time–phase. " }),
        `Vertical: ${axisText}. Horizontal: pulse phase over two cycles (0–2), with the profile beneath on the same phase axis. Darker is brighter, as on PSC. `,
        masked ? h("span", { class: "masked-note" }, h("span", { class: "swatch", "aria-hidden": "true" }), `${masked} masked ${masked === 1 ? "row is" : "rows are"} tinted, not hidden. `) : "No masked rows. ",
        `Area-averaged for display from ${rows}${NB}×${NB}${array[0].length}.`,
      ),
    );
    painters.push(() => heatmap(canvas, array), () => linePlot(profCanvas, profile, { cycles: 2 }));
    return fig;
  }

  function profileLabel() {
    return `Pulse profile, two cycles: peak near phase ${stats.peak.toFixed(2)}, ${nBins} phase bins.`;
  }

  function profileFigure() {
    const canvas = h("canvas", { width: 520, height: 260, role: "img", "aria-label": profileLabel() });
    painters.push(() => linePlot(canvas, profile, { cycles: 2 }));
    return h(
      "figure",
      { class: "plot-figure" },
      h("div", { class: "plot-grid" }, yAxis("peak", "min", "relative"), frameFor(canvas, xLine, false), h("span"), phaseTicks()),
      h(
        "figcaption",
        {},
        h("strong", { text: "Profile. " }),
        `Mean of the frequency–phase array over frequency (${nBins} phase bins, native resolution), drawn for two cycles (0–2) with a faint divider. Vertical: relative intensity, no units.`,
      ),
    );
  }

  function dmFigure() {
    const dmc = payload.DMc;
    const range = summary.dmRange;
    const best = summary.bestDm;
    const n = dmc.length;
    const marker = range && best !== null ? ((best - range[0]) / (range[1] - range[0] || 1)) * (n - 1) : null;
    let peakIdx = 0;
    dmc.forEach((v, i) => (v > dmc[peakIdx] ? (peakIdx = i) : null));
    const peakDm = range ? range[0] + (peakIdx / (n - 1)) * (range[1] - range[0]) : null;
    const canvas = h("canvas", {
      width: 520,
      height: 240,
      role: "img",
      "aria-label": `DM curve over ${n} trial DMs${range ? ` from ${f1(range[0])} to ${f1(range[1])} pc cm⁻³` : ""}: highest at ${peakDm !== null ? `${f1(peakDm)} pc cm⁻³` : `trial ${peakIdx + 1}`}${best !== null ? `; best DM ${f1(best)} pc cm⁻³${range && !(best >= range[0] && best <= range[1]) ? ", outside the searched range" : " marked"}` : ""}.`,
    });
    const markerShown = marker !== null && marker >= 0 && marker <= n - 1;
    painters.push(() => linePlot(canvas, dmc, { cycles: 1, marker: markerShown ? marker : null }));
    const ticks = range
      ? h("div", { class: "x-ticks", "aria-hidden": "true" }, h("span", { style: "left:0%", text: f1(range[0]) }), h("span", { style: "left:100%", text: f1(range[1]) }))
      : h("span");
    return h(
      "figure",
      { class: "plot-figure" },
      h("div", { class: "plot-grid" }, yAxis("high", "low", "relative"), frameFor(canvas, null, false), h("span"), ticks),
      h(
        "figcaption",
        {},
        h("strong", { text: "DM curve. " }),
        `Horizontal: trial DM${range ? `, ${f1(range[0])}–${f1(range[1])}${NB}pc${NB}cm⁻³` : ""} (${n} trials). Vertical: relative signal strength as PSC stores it, no units. `,
        best === null
          ? ""
          : markerShown
            ? `The dashed line marks the best DM, ${f1(best)}${NB}pc${NB}cm⁻³.`
            : `The stated best DM, ${f1(best)}${NB}pc${NB}cm⁻³, lies outside the searched range, so it is not marked.`,
      ),
    );
  }

  function cursorControl(both) {
    const id = "cursor-range";
    return h(
      "div",
      { class: "cursor-control" },
      h("label", { for: id, text: "Phase cursor" }),
      h("input", {
        id,
        class: "cursor-range",
        type: "range",
        min: 0,
        max: 2,
        step: 0.005,
        value: phase,
        "aria-describedby": "cursor-readout",
        oninput: (e) => {
          phase = Number(e.target.value);
          placeCursor();
        },
      }),
      h("p", { id: "cursor-readout", class: "cursor-readout" }),
      h("p", { class: "hint", text: both ? "Display only. Move the pointer over a plot, or use the slider, to mark one phase on both plots: ticks at the heatmap edges, a dashed line on the profile. It starts at the profile peak." : "Display only. Move the pointer over the plot, or use the slider, to read one phase. It starts at the profile peak." }),
    );
  }

  function select(id, user) {
    current = id;
    buttons.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.plot === id)));
    painters = [];
    cursorTargets = [];
    const fig = id === "fvp" || id === "tvp" ? heatFigure(id) : id === "profile" ? profileFigure() : dmFigure();
    stage.replaceChildren(fig, id === "dm" ? h("span") : cursorControl(id !== "profile"));
    draw();
    if (user) onPlotChange?.(id);
  }

  function draw() {
    if (!root.isConnected || root.offsetParent === null) return; // hidden tab: draw when shown
    painters.forEach((p) => p());
    placeCursor();
  }

  select(current, false);
  return { root, draw, setPlot: (id) => PLOT_VIEWS.some((v) => v.id === id) && id !== current && select(id, false) };
}


