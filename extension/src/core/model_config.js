// The deployed model, in one place. Replacing the model after scientific validation
// means: add its scorer module and artifacts, register a factory for it in
// sidepanel/model_runtime.js, update DEPLOYED_MODEL (tests check the hashes against
// the files, the model card and the score reference), and regenerate the score
// reference for the new model. Cache keys include modelKey(), so results computed by
// a previous model are never shown under a new one.

export const DEPLOYED_MODEL = Object.freeze({
  scorer: "hybrid_E2",
  sourceRun: "E2_a0_f0_s42",
  featureVersion: "exp011-v1",
  files: Object.freeze({
    onnx: "models/hybrid_e2/cnn_e2.onnx",
    stacker: "models/hybrid_e2/stacker.json",
    card: "models/hybrid_e2/model_card.json",
  }),
  artifacts: Object.freeze({
    onnx_sha256: "78b88d0f84d42e2865b6124e37a825d4404e1419764dd686b0acc53de53b7aef",
    stacker_sha256: "2b8b811066f2cfb6ccc7df8fe7fcb979a967d29e033e3dfdb86c46914377507c",
  }),
});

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
