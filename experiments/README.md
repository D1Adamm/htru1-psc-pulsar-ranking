# The experiments

The short version of every experiment, in order. The tool these led to is described in the
[main README](../README.md).

Numbers are ROC-AUC (1.0 = perfect ranking, 0.5 = coin flip) unless marked as
accuracy. They use the corrected values from the
[research audit](../research_audit/ERRATA.md). Each record is in this
folder, named after its number.

| # | What we tried | What happened |
|---|---|---|
| 001 | Train a small CNN on HTRU1 (pulsar vs not). | Works on HTRU1's own test set: **0.975**. |
| 002 | Run it unchanged on 150 labeled Arecibo candidates. | Pulsar vs noise 0.95, but pulsar vs RFI only **0.62**, close to a coin flip. |
| 003 | Check whether our image processing was broken. | It wasn't. Duty cycle on the same images gets **0.94**. The model just doesn't transfer. |
| 004 | Collect a bigger, more varied sample (1,500). | Rejected: pulsars, RFI and noise sat in separate period ranges, so a model could cheat. *EXP-005 reused it by mistake.* |
| 005 | Fine-tune a 3-class model (pulsar / RFI / noise) on Arecibo. | 0.998, but the test set shared pulsars with training, and period alone gets 0.9998. Not a real result. |
| 006 | Try that Arecibo model on Green Bank. | Collapsed: called 17 of 19 RFI "pulsar". |
| 007 | Combine the CNN with duty cycle and a DM feature. | Still only 2 of 19 RFI right. |
| 008 | Train on both surveys (2,746 candidates). | Accuracy 0.97 Arecibo, 0.85 Green Bank. Reproducible, but same leaky split, and a scrambled-image model nearly matches it. |
| 009 | Redo it properly: no pulsar or RFI night in both train and test, claims written down first, 72 runs. | Green Bank pulsar vs RFI: CNN **0.88**, scrambled-image CNN **0.92**, period + DM alone **0.99**. No evidence the CNN learned pulsar shape. |
| 010 | Check whether the CNN reads image *shape* (all Green Bank RFI share one array size). | Too few sources to prove it. Better resizing raised duty cycle from 0.79 to 0.88 and dropped the scrambled model from 0.92 to 0.83. |
| 011 | Compare the CNN with 7 hand-made physical features. | Features alone match the CNN (about 0.88). A features + CNN hybrid gets 0.92. |
| 012 | Plan a test on brand-new PSC data. | Protocol frozen, but too few unused known pulsars are left (at most 3 Arecibo and 0 Green Bank, 30 needed). Not completed. |
| 013 | Inject fake pulses into real noise and RFI. | Duty cycle and the hybrid find pulses at signal-to-noise about 7. The CNN alone needs over 35 on Green Bank. Flipping the frequency axis moves 86% of its Green Bank rankings. |
| 014 | Ask directly: does the CNN add anything beyond features? | Not shown. The hybrid's gain appears only where image shape differs. |
| 015 | Make the CNN more robust (15 setups), improve features, check data quality. | Robust training helps somewhat. Classes can be guessed from artifacts alone (blank rows on Arecibo, array size on Green Bank). 73 to 93% of labels come from one grader. |
| 016 | Pick the model for the extension. | Chose `hybrid_area_rownorm_v1` (Green Bank 0.93) for robustness. All four finalists were statistically tied, and the choice was made after seeing test results, so it is an engineering choice, not "the best model". |
| 017 | Check what the extension can honestly say. | "Most similar class" is fair (pulsar / RFI / noise recall 0.96 / 0.80 / 0.94 Arecibo, 0.77 / 0.76 / 0.94 Green Bank). No single measurement is reliable enough to be a verdict, so the panel doesn't present one. |
| 018 | Retrain on the 2,746 labeled plots, with 19 labels corrected or marked uncertain, and let the model read the DM graph. Then try 592 new plots. | "Not clearly better" under the rule set beforehand: better on Arecibo, too many false alarms on Green Bank when counted against only 8 pulsar plots. Overall AUC did not improve (0.935 and 0.829, against 0.937 and 0.887). Many more Arecibo pulsars now get a Higher priority (58 of 71, was 9), and the owner chose to deploy it. |

## The research audit (December 2026)

We recomputed every reported number from the saved
files with independent code. It found the period shortcut from EXP-005 onward, the
leaky early splits, and the after-the-fact model choice in EXP-016. Fixing the leak
alone changed EXP-008's numbers by at most 0.02: the confounded sample, not the leak,
was the main problem. See [the full audit](../research_audit/RESEARCH_AUDIT.md)
and the corrections in [the list of corrections](../research_audit/ERRATA.md).

The audit came before EXP-018, so it does not cover it.

Older records mention `DATA_USE.md` and model files kept out of the repository. That file was
removed, and the current model added, on 2026-12-29.
