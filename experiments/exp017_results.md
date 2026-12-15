# EXP-017: interpretation audit. Results (exploratory, 2026-12-07)

> **Correction (research audit, 2026-12-13).** The fold used here is held out from training and fitting, but it took part in EXP-016's model selection. Call these examples "held out from training", not "independent". The text below is left as originally written. Details: [`research_audit/ERRATA.md`](../research_audit/ERRATA.md) (E-35).

Protocol: [`exp017_interpretation_audit_protocol.md`](exp017_interpretation_audit_protocol.md),
written before the run.

- Script: `scripts/run_exp017_interpretation_audit.py`
- Output: `outputs/exp017/audit/report.json` (aggregates only)
- Model: deployed `hybrid_area_rownorm_v1`, files checked against the model card's sha256
- Data: assignment 0, fold 0, label-uncertain rows excluded; 521 rows (AO327 297, GBNCC 224)

**Exploratory, on reused EXP-009 rows.** Units on the fold:

| Survey | Known-pulsar sources | RFI nights | Noise observations |
|---|---|---|---|
| AO327 | 7 | 23 | 1 |
| GBNCC | 12 | 12 | 3 |

Noise comes from one night per survey. None of this is evidence about new PSC data; it
decides only what the panel may honestly say.

## Answers

### A1. Can the panel say pulsar-like, RFI-like or noise-like?

**Yes, as the model's own three-way output ("most similar to"), not as a verdict.** The
deployed stacker is a three-class model. Its arg-max class on the untouched fold:

| | Pulsar recall | RFI recall | Noise recall |
|---|---|---|---|
| AO327 rows | 0.96 | 0.80 | 0.94 |
| GBNCC rows | 0.77 | 0.76 | 0.94 |
| All units (18 / 35 / 4) | 1.00 | 0.94 | 1.00 |

Row-level confusions:
- **AO327:** 22 of 109 RFI rows were called noise.
- **GBNCC:** 12 pulsar rows were called RFI, and 12 RFI rows were called pulsar.

This passes the pre-specified rule: unit recall is as good as the score reference
implies. The panel may name the most similar class.

### A2. Can the existing model tell RFI from noise?

**On this fold, mostly yes, but the evidence cannot carry the claim.**
- Rows: ROC-AUC of `logit_rfi − logit_noise` is 0.88 on AO327 and 0.97 on GBNCC. Two-class
  agreement is 0.86 and 0.93.
- Units: there are 1 and 3 noise units, too few to interpret.

All noise comes from one night per survey. The separation may reflect that night (its
system, sky and RFI environment) rather than "noise" in general.

**Decision:** the panel may say interference-like or noise-like as the model's most similar
class. The one-night limitation goes in Model information. No separate classification
component is built now. A trustworthy one would need noise from many nights per survey,
which is the new data EXP-012 is designed to collect, not a new model.

### A3. Do the physical measurements, read alone, point to the right class?

**Not reliably enough to phrase them as class evidence.** For each validated indicator, the
table shows how often the class whose training median is nearest matches the label:

| | Pulse width | Profile S/N | Freq. consistency | Time persistence |
|---|---|---|---|---|
| AO327 | 0.67 (0.33 elsewhere) | 0.67 (0.33) | 0.63 (0.37) | 0.53 (0.47) |
| GBNCC | 0.47 (0.38; 0.14 ties) | 0.48 (0.52) | 0.68 (0.32) | 0.58 (0.42) |

The majority of the four indicators matches the label in 60% (AO327) and 59% (GBNCC) of
rows. It points elsewhere in 24% and 21%, and is mixed in 16% and 20%. The model does much
better (A1).

**Decision:** measurements are shown as **descriptions relative to training medians**, for
example "narrower than the typical AO327 known pulsar". They are never shown as "this
measurement says pulsar". No indicator gets a class verdict.

### A4. Can the panel explain why a candidate got its ranking?

**Yes, exactly.** For a logistic stacker, the difference between the pulsar logit and the
stronger rival logit is a sum of per-input terms. Their mean share across held-out rows
(both surveys) is:

| Input | Share |
|---|---|
| Native duty cycle | 0.24 |
| CNN pulsar log-odds | 0.17 |
| Time coherence | 0.14 |
| Frequency coverage | 0.11 |
| Area duty cycle | 0.10 |
| Frequency coherence | 0.10 |
| Profile S/N | 0.06 |
| Persistence | 0.04 |
| Survey flag | 0.03 |

The single largest term is the native duty cycle in 49% of rows, the CNN in 23% and time
coherence in 18%.

**Decision:** the panel's "why" names the two largest terms, with their direction, from
this decomposition. It is model-faithful and needs no new heuristic. The CNN term is
described as "image pattern (CNN)", because it has no physical meaning on its own.

### A5. Can the score be communicated more intuitively?

**Yes, by where it falls relative to held-out examples, with no tuned cut-off.** Held-out
unit score ranges:

| | Known pulsars | RFI | Noise |
|---|---|---|---|
| AO327 | 3.67 to 6.20 | −11.93 to −4.36 | −7.32 |
| GBNCC | 0.50 to 7.27 | −6.56 to 2.89 | −7.61 to −6.67 |

- **AO327:** every pulsar unit is above every RFI and noise unit.
- **GBNCC:** 10 of 12 pulsar units are above every RFI unit, and 1 RFI unit is above the
  lowest pulsar unit.

**Decision (review priority, three bands, defined only by the held-out reference of the
candidate's survey):**
- **Higher:** above every held-out RFI and noise unit, and at or above the lowest
  known-pulsar unit.
- **Lower:** below every held-out known-pulsar unit, and at or below the highest RFI or
  noise unit.
- **Unclear:** anything else. That means the overlap zone, or the empty gap between the
  groups.

These bands come from the reference itself, so they move with it. They are shown with
the reference on the ruler, never as a percentage. A score outside coverage gets no band.

## Assessment rule for the panel

This rule was fixed after the results. Per the protocol, the part that differs from the
pre-specified rule is a dated amendment.

1. **Unsupported** (no assessment). The score is withheld (outside coverage), the
   telescope is not covered, or no model is installed. The panel says what was measured
   and why there is no assessment.
2. **Inconclusive.** Any of these is true:
   - the measurement majority (A3) exists and points to a different class than the model;
   - the model's most similar class and the priority band disagree: pulsar but the band is
     not "Higher", or RFI or noise but the band is "Higher";
   - the score was computed outside coverage on request.
3. **Otherwise**, the model's most similar class:
   - **pulsar-like**;
   - **interference-like**;
   - **noise-like (no clear periodic signal)**.

**Amendment (2026-12-07, after results):** the pre-specified rule had two triggers for
"inconclusive": evidence disagreement and out of coverage. It added "class and band
disagree" (pulsar-like but not "Higher", or RFI or noise but "Higher"), and treats a
computed out-of-coverage score as inconclusive. That keeps the headline from naming a
class the held-out reference contradicts. The
addition uses no tuned number. Everything it governs is exploratory.

**What the panel must not say:**
- probabilities;
- "confidence";
- "likely pulsar";
- per-measurement class verdicts;
- RFI versus noise as established fact.

These limitations go in Model information, once:
- noise from one night per survey;
- reused data;
- RFI partly selected by low DM;
- the bursty and narrowband injection failures (EXP-016 A2).
