# PSC Candidate Assistant

A Chrome and Edge side panel for people who look for pulsars on the
[Pulsar Search Collaboratory](https://pulsars.nanograv.org) (PSC). Open a plot, and
it tells you whether the signal looks like a pulsar, interference or noise, how soon
it is worth a look, and why.

It is a student research project and still experimental. It gives a second opinion:
it never grades or hides a plot, and PSC did not make it.

![A PSC plot page with the side panel open next to it. The panel says Pulsar-like, review priority Higher, because of a clear peak in the DM graph and an image pattern like known pulsars.](docs/images/pulsar-like.png)

*The extension on a real PSC plot. This one is a known pulsar, B0523+11.*

[What it tells you](#what-it-tells-you) ·
[Install it](#install-it) ·
[How well it works](#how-well-it-works) ·
[What it can't do](#what-it-cant-do) ·
[The research behind it](#the-research-behind-it)

## Why it exists

A pulsar is a dead star that sweeps a radio beam past Earth like a lighthouse.
Telescopes record huge numbers of signals that might be one. Almost all of them
turn out to be radio interference from Earth or plain noise, and at PSC, people check
the plots by eye. This tool helps them decide where to look first.

## What it tells you

| In the panel | What it means |
|---|---|
| **The answer** | Pulsar-like, Interference-like or Noise-like. It says Inconclusive when the evidence disagrees, and Not assessed when the plot is unlike anything the model learned from. |
| **Review priority** | Higher, Unclear or Lower. This compares the plot with known pulsars, interference and noise, each scored by a copy of the model that had not seen it. It is not a probability. |
| **Why** | One or two plain sentences about what raised or lowered the priority, with a warning when the model is likely to be wrong. |
| **Four measurements** | How narrow and how strong the pulse is, and how steady it is across radio frequencies and over time. |

![Three panels side by side: Interference-like with priority Lower, Inconclusive with priority Lower, and Not assessed with no priority.](docs/images/other-answers.png)

- **Interference-like:** strongest at zero DM, which usually means it came from Earth.
- **Inconclusive:** it has some pulsar signs, but it is strongest at zero DM and comes
  and goes.
- **Not assessed:** the model never trained on this radio band, so it gives no score.

Buttons switch the graph between the signal over time, across the band, added
together, and against DM. **DM** (dispersion measure) is how much the signal was
spread out by gas in space. A real pulsar usually peaks away from zero.

![Three views of the same pulsar: Band, Profile and DM.](docs/images/graph-views.png)

## Install it

You need Chrome or Edge 116 or newer, and a PSC account that can open plots.

1. **Download** `psc-candidate-assistant-0.4.0.zip` from the
   [latest release](https://github.com/D1Adamm/htru1-psc-pulsar-ranking/releases/latest)
   and unzip it. The model is inside. Keep the folder, because the browser runs the
   extension from it.
2. **Load it.** Open `chrome://extensions` or `edge://extensions`, turn on
   **Developer mode**, click **Load unpacked** and pick the unzipped folder.
3. **Use it.** Sign in at [pulsars.nanograv.org](https://pulsars.nanograv.org), open a
   plot, and click the extension's button in the toolbar.

<details>
<summary><b>Run it from the code, or try it without a PSC account</b></summary>

You also need [Node](https://nodejs.org) 20 or newer.

```bash
git clone https://github.com/D1Adamm/htru1-psc-pulsar-ranking.git
```
```bash
cd htru1-psc-pulsar-ranking/extension && npm ci && npm run vendor
```

Load the `extension` folder as in step 2. To see the panel on made-up signals without
an account, run this in the same folder:

```bash
node tools/preview-server.mjs
```

Then open
`http://127.0.0.1:8765/src/sidepanel/sidepanel.html?preview=narrow_pulse_200_bins`.

</details>

**Your data stays with you.** The model runs inside your browser. The extension talks
only to the PSC site, using your own sign-in, and stores nothing.

More detail is in the [extension guide](extension/README.md).

## How well it works

The current model was retrained in December 2026 and tried on plots it had not trained
on, from the two surveys it knows. This is how many got a **Higher** priority:

| | Previous model | Current model |
|---|---:|---:|
| **AO327** (Arecibo): known pulsars | 9 of 71 | **58 of 71** |
| **AO327**: interference and noise | 0 of 134 | **0 of 134** |
| **GBNCC** (Green Bank): known pulsars | 1 of 8 | **6 of 8** |
| **GBNCC**: interference and noise | 10 of 133 | **12 of 133** |

**On AO327 it now picks out many more pulsars** without flagging any interference
or noise.

**On GBNCC it is still weak.** It gave a Higher priority to 12 plots that were not
pulsars, and 8 pulsar plots are too few to say how many it would catch.

Three things to know before quoting these numbers:

- **The retrained model did not pass its own test.** The rule written beforehand
  called it "not clearly better", because of GBNCC. Its overall ranking score did not
  improve either: 0.935 on AO327 and 0.829 on GBNCC, against 0.937 and 0.887 before
  (1.0 is perfect, 0.5 is a coin flip). Using it anyway was a judgment call.
- **The table is a follow-up look, not that test.** The previous model was compared
  with fewer reference plots, which may explain part of the jump.
- **Many of these pulsars were not new to it.** The plots were, but 40 of the 71 on
  AO327 and 5 of the 8 on GBNCC show pulsars it had already seen in other plots.

The full record is in [experiment 018](experiments/exp018_results.md).

## What it can't do

- **Judge every survey.** It knows AO327 and GBNCC. On others, such as GBT 820, it
  says Not assessed.
- **Handle signals that come and go.** It still scores them a bit too high. Be
  careful when "Over time" says Patchy.
- **Beat a simple rule everywhere.** On these new plots, pulse width alone ranked
  pulsars at least as well as the model did.
- **Show that it helps.** Nobody has tested yet whether people grade better with it.
- **Replace a grader.** Look at the plot yourself before you decide.

## The research behind it

The project began with a question: can a model trained on one telescope's data find
pulsars in another's? Eighteen experiments later, the main lessons are:

1. **It did not carry over.** A network trained on the public HTRU1 dataset scored
   0.975 there. On Arecibo plots it scored 0.62 at telling pulsars from interference,
   where 0.5 is a coin flip.
2. **Great scores can be fake.** Early fixes reached 0.97 to 0.998, but the same
   pulsars were in training and testing, and the model could get far on the pulse
   period or DM alone.
3. **Under a strict test, the network showed no sign of having learned what a pulsar
   looks like.** One trained on scrambled images did just as well.
4. **So the tool shows its evidence.** It combines the network with physical
   measurements, explains itself, and gives no score when it is out of its depth.

[All 18 experiments in one table](experiments/README.md) ·
[The audit that rechecked the numbers](research_audit/RESEARCH_AUDIT.md) ·
[Its corrections](research_audit/ERRATA.md)

## Where things are

| Folder | What is in it |
|---|---|
| `extension/` | The browser extension, its tests and [design rules](extension/DESIGN.md) |
| `experiments/` | The plan and results of each experiment |
| `src/`, `scripts/` | The Python code: data loading, models, measurements, and one script per step |
| `outputs/` | Saved models, scores and metrics that the experiments cite |
| `data/psc/` | Plot lists, labels and pulsar matches, without the raw plots |
| `research_audit/` | The December 2026 audit |
| `tests/` | Python tests |
| `docs/images/` | The pictures on this page and [how they were made](docs/images/README.md) |
| `docs/paper_figures/`, `poster_assets/` | Figures for the class paper and poster, from the earlier model |

## Run the tests

```bash
cd extension && npm ci && npm test
```

The Python code was run on Python 3.13:

```bash
pip install -r requirements.txt
```
```bash
python -m unittest discover -s tests
```

Tests that need the PSC plots or older model files are skipped if you don't have them.

## Data and reuse

- **PSC plots** are not included, apart from the pictures here and in
  `poster_assets/`. The models, plot lists and labels are.
- **HTRU1** is public
  ([Morello et al. 2014](https://arxiv.org/abs/1406.3627),
  [Keith et al. 2010](https://arxiv.org/abs/1006.5744)). Download it from
  [Zenodo](https://zenodo.org/records/3205409) and unpack it into
  `data/raw/htru1-batches-py/`. Training again with `scripts/train_baseline.py`
  overwrites the saved model, so back that up first.
- **Known pulsars** were matched with the
  [ATNF Pulsar Catalogue](https://www.atnf.csiro.au/research/pulsar/psrcat/)
  (Manchester et al. 2005, AJ, 129, 1993).
- **No license has been chosen yet**, so the code is here to read, not to reuse.
