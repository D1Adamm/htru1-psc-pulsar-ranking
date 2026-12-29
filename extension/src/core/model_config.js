// The extension's models, in one place (Milestone 5).
//
// DEPLOYED_MODEL is what the panel loads. ROLLBACK_MODEL is the previous deployed model,
// kept byte-identical and tested on every run, so going back is a one-line change:
//
//     export const DEPLOYED_MODEL = ROLLBACK_MODEL;
//
// (see README.md, "Going back to the previous model"). Before loading, the panel checks the sha256 of each
// file below against `artifacts`, so only the exact, parity-tested files can run.
// Cache keys include modelKey(), so results computed by one model are never shown under
// another.
//
// Replacing the deployed model after a new scientific decision: add its scorer module,
// export its artifacts with a model card, add an entry here and a factory in
// sidepanel/model_runtime.js, and point DEPLOYED_MODEL at it (tests check the hashes
// against the files, the model card and the score reference).

const freeze = (entry) => Object.freeze({ ...entry, files: Object.freeze(entry.files), artifacts: Object.freeze(entry.artifacts) });

export const MODELS = Object.freeze({
  // The EXP-018 retrained model (experiments/exp018_results.md); it also reads the DM graph.
  // Deployed by the owner's decision on 2026-12-29. Built locally, like the one below.
  hybrid_dm_v2: freeze({
    scorer: "hybrid_dm_v2",
    sourceRun: "exp018_final_corrected",
    featureVersion: "exp011-v1",
    committed: false,
    build: "python scripts/export_retrained_model.py",
    files: {
      onnx: "models/hybrid_dm_v2/cnn_ensemble.onnx",
      stacker: "models/hybrid_dm_v2/stacker.json",
      scoreReference: "models/hybrid_dm_v2/score_reference.json",
      card: "models/hybrid_dm_v2/model_card.json",
    },
    artifacts: {
      onnx_sha256: "2bd8a05061085835ac20921b1c2fa2b371c91bda2994e6507f6b7a804dbfc4bf",
      stacker_sha256: "129958f33832c0636fc36845497de7f550d590b44bf7b1efcb7b5122c308e19e",
      score_reference_sha256: "4b2bebb70b14549047fb9fec8e78d7ebfa3a3db6108103aadedf4ca1b8e74b23",
    },
  }),
  // Deployed from Milestone 5 until 2026-12-29; now the rollback model. Selected in EXP-016
  // (experiments/exp016_model_selection.md): exploratory, from existing evidence only. Fitted on PSC data, so its files are built locally by
  // scripts/export_extension_model.py and are not committed (DATA_USE.md).
  hybrid_area_rownorm_v1: freeze({
    scorer: "hybrid_area_rownorm_v1",
    sourceRun: "area_rownorm_a0_f0",
    featureVersion: "exp011-v1",
    committed: false,
    build: "python scripts/export_extension_model.py",
    files: {
      onnx: "models/hybrid_area_rownorm_v1/cnn_area_rownorm.onnx",
      stacker: "models/hybrid_area_rownorm_v1/stacker.json",
      scoreReference: "models/hybrid_area_rownorm_v1/score_reference.json",
      card: "models/hybrid_area_rownorm_v1/model_card.json",
    },
    artifacts: {
      onnx_sha256: "397f7b5f2645f13c7d1b013e8091eb45d3c8e3c5b8bebd3261d3a9c1746475a4",
      stacker_sha256: "ad1a2a29ea5a67d71d1f6df46bcc321368ccff30fb9b483060fc32ff9ca41c25",
      score_reference_sha256: "26d14fed2c6d4aaed1cf935ce7fc6d113d67db7c5f05c6992dcd1dfb290f9de6",
    },
  }),
  // Deployed in Milestones 3 and 4 (EXP-011 v0 rule); kept, and still tested. Committed in Milestone 2, unchanged.
  hybrid_E2: freeze({
    scorer: "hybrid_E2",
    sourceRun: "E2_a0_f0_s42",
    featureVersion: "exp011-v1",
    committed: true,
    build: null,
    files: {
      onnx: "models/hybrid_e2/cnn_e2.onnx",
      stacker: "models/hybrid_e2/stacker.json",
      scoreReference: "src/core/score_reference_v1.json",
      card: "models/hybrid_e2/model_card.json",
    },
    artifacts: {
      onnx_sha256: "78b88d0f84d42e2865b6124e37a825d4404e1419764dd686b0acc53de53b7aef",
      stacker_sha256: "2b8b811066f2cfb6ccc7df8fe7fcb979a967d29e033e3dfdb86c46914377507c",
      score_reference_sha256: "4fa5277707e968ac330fbb1a68864477d625d2f10cb61d5a8ab1c3d5ee707ce4",
    },
  }),
});

export const ROLLBACK_MODEL = MODELS.hybrid_area_rownorm_v1;
export const DEPLOYED_MODEL = MODELS.hybrid_dm_v2;

/** A cache key that changes whenever the scorer, its version or its artifacts change. */
export function modelKey(scorer) {
  if (!scorer) return "none";
  const a = scorer.artifacts ?? {};
  return `${scorer.id}@${scorer.version}#${String(a.onnx_sha256 ?? "-").slice(0, 16)}.${String(a.stacker_sha256 ?? "-").slice(0, 16)}`;
}

/**
 * True only when the held-out score reference was made with exactly this scorer's
 * artifacts. Otherwise the panel shows no held-out comparison: comparing a new model's
 * score with an old model's held-out values would be meaningless.
 */
export function referenceMatches(scoreReference, scorer) {
  const a = scorer?.artifacts;
  return Boolean(
    scoreReference &&
      a &&
      scoreReference.scorer === scorer.id &&
      typeof a.onnx_sha256 === "string" &&
      scoreReference.onnx_sha256 === a.onnx_sha256 &&
      scoreReference.stacker_sha256 === a.stacker_sha256,
  );
}
