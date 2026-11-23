// Turn features into plain-language indicators beside training typical values.
// Indicators describe the plot; they are not a verdict and set no thresholds.

const pct = (x) => `${(100 * x).toFixed(x < 0.1 ? 1 : 0)}%`;
const r2 = (x) => x.toFixed(2);
const CLASS_LABELS = { known_pulsar: "known pulsars", rfi: "RFI", noise: "noise" };

function typical(reference, survey, feature, format) {
  const surveys = survey ? [survey] : Object.keys(reference.feature_medians);
  return surveys.map((s) => {
    const byClass = reference.feature_medians[s];
    const parts = Object.keys(CLASS_LABELS)
      .filter((c) => byClass[c])
      .map((c) => `${CLASS_LABELS[c]} ${format(byClass[c][feature])}`);
    return `${s.toUpperCase()}: ${parts.join(", ")}`;
  });
}

/**
 * @returns {{id, label, value, detail, help, typical: string[], caution?: string}[]}
 */
export function buildIndicators(features, summary, reference, survey) {
  const t = (feature, format) => typical(reference, survey, feature, format);
  const snr = 10 ** features.profile_snr - 1;
  const snrTypical = (x) => (10 ** x - 1).toFixed(1);
  const items = [
    {
      id: "pulse-width",
      label: "Pulse width",
      value: pct(features.duty_area32),
      detail: `of the pulse phase is above half the peak (32 phase bins, area-averaged); ${pct(features.duty_native)} at native resolution`,
      help: "Pulsars are usually narrow in phase. Broad profiles are common for interference and noise. This was the strongest single indicator in EXP-010/011.",
      typical: t("duty_area32", pct),
    },
    {
      id: "profile-snr",
      label: "Profile signal-to-noise",
      value: snr.toFixed(1),
      detail: "peak above the off-pulse median, in robust noise units, measured from the plot itself",
      help: "Higher means a clearer pulse. Strong interference can also score high.",
      typical: t("profile_snr", snrTypical),
    },
    {
      id: "frequency-coherence",
      label: "Consistency across frequency",
      value: r2(features.fvp_coherence),
      detail: `median correlation of each frequency band with the rest; pulse seen in ${Math.round(features.fvp_coverage * 8)} of 8 bands`,
      help: "A real pulsar is broadband and lines up across frequency. Narrowband interference does not. Mains-like RFI (common in the GBNCC training data) is also broadband, so this cannot separate it.",
      typical: t("fvp_coherence", r2),
    },
    {
      id: "time-persistence",
      label: "Persistence over time",
      value: r2(features.tvp_coherence),
      detail: `median correlation of each time block with the rest; pulse seen in ${Math.round(features.tvp_persistence * 8)} of 8 blocks`,
      help: "A real pulsar is usually present throughout the observation. Bursty interference appears in only a few blocks. Scintillation can make real pulsars patchy.",
      typical: t("tvp_coherence", r2),
    },
    {
      id: "dm-curve",
      label: "DM curve",
      value: features.dmc_peak_fraction === 0 ? "peaks at lowest trial DM" : `peaks at ${pct(features.dmc_peak_fraction)} of the searched range`,
      detail: summary.bestDm === null ? "" : `best DM ${summary.bestDm.toFixed(1)} pc cm⁻³${summary.dmRange ? ` (searched ${summary.dmRange[0].toFixed(1)}–${summary.dmRange[1].toFixed(1)})` : ""}`,
      help: "Terrestrial interference is undispersed and tends to peak at the lowest DM. Real pulsars peak at their own DM.",
      typical: t("dmc_peak_fraction", pct),
      caution: "Unvalidated: the training RFI was partly selected by low DM, so this indicator could not be tested fairly (EXP-011).",
    },
  ];
  return items;
}
