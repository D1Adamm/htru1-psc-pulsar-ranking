# Pulsar candidate ranking: from HTRU1 to the Pulsar Search Collaboratory

Radio telescopes produce millions of "candidates" that might be pulsars. Almost all of
them are radio interference (RFI) or empty noise, and people review them by hand. This
project asks one question: **can a machine-learning model help reviewers look at the
likely pulsars first?**

We trained a small CNN on a public dataset (**HTRU1**, Parkes telescope) and tested it
on labeled candidates from the **Pulsar Search Collaboratory (PSC)**, which come from
two other surveys: **AO327** (Arecibo) and **GBNCC** (Green Bank). Then we built a
browser extension that shows PSC reviewers a priority score next to simple physical
measurements of each candidate.

The tool is decision support. It never rejects a candidate, and its scores are not
probabilities.

## What we found

1. **The HTRU1 model does not carry over to new telescopes.** It tells pulsars from
   noise, but not from interference. A one-line statistic (how wide the pulse is, called
   *duty cycle*) does better on the same images.
2. **Our early "fixes" looked great but were not real.** Fine-tuning reached 0.97 to
   0.998, but the test sets shared pulsars with training. Worse, the labeled data is
   confounded: on Green Bank, the dispersion measure (DM) alone separates pulsars from
   RFI perfectly, and on Arecibo the period alone separates pulsars from noise. A model
   can score well without looking at the pulse at all.
3. **With a strict evaluation, there is no evidence the CNN learned what a pulsar looks
   like.** A CNN trained on scrambled images scored as well as the real one, and simple
   physical features matched it.
4. **The most useful product is a careful tool, not a better score.** The extension
   shows the physical evidence first, says when a candidate is outside what the model
   has seen, and keeps the score as one input among several.

The biggest lesson is about evaluation: the same model looked excellent, mediocre, or
no better than a shortcut, depending only on how we split and checked the data.

## The browser extension (PSC Candidate Assistant)

<img src="paper_figures/m6_ui/overview-light.png" width="280" align="right"
     alt="Side panel overview on a synthetic candidate">

A Chrome/Edge side panel for PSC reviewers. When you open a candidate on the PSC site, it:

- reads that one candidate's plot data, using your own PSC login;
- measures the signal (pulse width, signal-to-noise, whether it is steady across time
  and frequency, the DM curve);
- shows a **review priority** from the model, compared with held-out examples;
- names the class the candidate most resembles (pulsar, RFI or noise), with the
  evidence behind it;
- **withholds the score** when the candidate is unlike the training data (for example a
  different frequency band) and says why.

It runs entirely in your browser. It talks only to the PSC site, stores nothing, and
loads no code from anywhere else (tests enforce this). Screenshots in
[`paper_figures/m6_ui/`](paper_figures/m6_ui/) use synthetic test candidates.

**Try it without a PSC account** (Node 20+):

```bash
cd extension
npm ci && npm run vendor
node tools/preview-server.mjs
```

Then open
`http://127.0.0.1:8765/src/sidepanel/sidepanel.html?preview=narrow_pulse_200_bins`.

**Load it in Chrome:** `chrome://extensions`, turn on Developer mode, *Load unpacked*,
pick the `extension/` folder. Details, design notes and milestone records are in
[`extension/README.md`](extension/README.md).

<br clear="right">

## The experiments

Numbers are ROC-AUC (1.0 = perfect ranking, 0.5 = coin flip) unless marked as
accuracy. They use the corrected values from the
[research audit](research_audit/ERRATA.md). Full records are in
[`experiments/`](experiments/).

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

**Research audit (December 2026).** We recomputed every reported number from the saved
files with independent code. It found the period shortcut from EXP-005 onward, the
leaky early splits, and the after-the-fact model choice in EXP-016. Fixing the leak
alone changed EXP-008's numbers by at most 0.02: the confounded sample, not the leak,
was the main problem. See [`research_audit/RESEARCH_AUDIT.md`](research_audit/RESEARCH_AUDIT.md)
and the corrections in [`research_audit/ERRATA.md`](research_audit/ERRATA.md).

## Limitations

- Every result since EXP-009 reuses the same 2,746 labeled candidates. There is no
  independent test set yet.
- The labeled sample is confounded (period and DM separate the classes), and noise
  comes from one night per survey.
- PSC labels are crowd-sourced, often by a single grader.
- Nobody has yet tested whether the extension actually helps reviewers.

## What's in the repository

| Folder | Contents |
|---|---|
| `src/` | Data loaders, models (`BaselineCNN`, `ThreeClassCNN`), physical features, metrics |
| `scripts/` | One script per experiment step (train, evaluate, rank, audit) |
| `experiments/` | Protocol and results write-up for each experiment |
| `outputs/` | Saved models, metrics and reports cited by the experiment records |
| `extension/` | The browser extension, its tests and design records |
| `research_audit/` | The December audit: findings, errata, tables, figures and scripts |
| `paper_figures/`, `poster_assets/` | Figures for the paper and poster |
| `data/psc/` | Candidate lists, labels, source identities and folds (no raw plot data) |
| `tests/` | Python unit tests |

## Running it

Python 3.13 with PyTorch, NumPy and scikit-learn:

```bash
pip install -r requirements.txt
```

```bash
python -m unittest discover -s tests
```

```bash
cd extension && npm ci && npm test
```

Reproduce EXP-008's per-survey metrics from the saved model (evaluation only):

```bash
python scripts/evaluate_psc_multisurvey.py
```

## Data not included

The raw data is too large for GitHub and stays local: HTRU1 (download it from
[Zenodo record 3205409](https://zenodo.org/records/3205409) and unpack it to
`data/raw/htru1-batches-py/`), and the cached PSC candidate plots (about 1 GB,
`data/psc/raw/`). Note that `scripts/train_baseline.py` overwrites the saved EXP-001
model, so back it up before retraining.
Experiments that rescore candidates need that cache. The extension's deployed model is
fitted on PSC data and built locally with `python scripts/export_extension_model.py`;
the committed fallback model `hybrid_E2` works without it (see
[`extension/MILESTONE5.md`](extension/MILESTONE5.md#7-rolling-back-to-hybrid_e2)).
PSC data use is described in [`DATA_USE.md`](DATA_USE.md).
