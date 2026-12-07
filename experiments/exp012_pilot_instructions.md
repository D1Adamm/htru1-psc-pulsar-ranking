# EXP-012P pilot: how to collect, check and grade candidates

> **Resumed 2026-12-07 with AI-assisted review (Amendment 2,
> `experiments/exp012_amendment_02_ai_assisted.md`).** Claude navigates PSC in the owner's
> signed-in browser, imports listings with this tracker, and records **provisional** AI
> grades with `ai-grades`. The owner grades only what `sheet --ai-audit` lists: AI grades
> flagged for review (with Claude's note) and a blind audit sample. AI grades count only in
> a survey × class cell whose audit passes the gate; `ai-report` shows where things stand.
> Grading criteria: `experiments/exp012_grading_criteria.md`. The manual steps below
> still work unchanged.

These steps follow Amendment 1 (`experiments/exp012_amendment_01_pilot.md`, including the
access record in section 15).

- **The tool:** `scripts/exp012_pilot_tracker.py`.
- **Where data goes:** everything it stores goes in `data/exp012/pilot/`. Git ignores that
  folder, so nothing you paste, grade or fetch ends up in GitHub.

**The goal:** about 400 candidates, split by survey:

| | AO327 | GBNCC |
|---|---|---|
| New pulsar sources (≤ 2 detections each) | 50 | 50 |
| RFI nights (≤ 2 rows each) | 50 | 50 |
| Noise nights (≤ 4 rows each) | 5 | 5 |

A survey needs at least **30 sources and 30 RFI nights** for the formal test. Below that,
it is reported as descriptive only.

## Quick reference: the whole loop

The tracker command used below is `python scripts/exp012_pilot_tracker.py`.

| You want to | Run |
|---|---|
| See what's already used (skip those pages) | `guide` |
| Preview a pasted page (stores nothing) | `check FILE --survey S --tab T` |
| Keep it | `import FILE --survey S --tab T` |
| See progress | `status` |
| Get a grading sheet | `sheet --limit 40` |
| Store your grades | `grades data/exp012/pilot/sheets/sheet_NNN.csv` |
| When `status` shows "Targets met: yes" and "To grade: 0" | `fetch-list`, then `fetch` (repeat), then `freeze` |

Surveys are `ao327` and `gbncc`. Tabs are `known_pulsars`, `new_pulsars`, `rfi` and
`noise`.

## Before you start (once)

1. **Open a terminal** in the project folder and activate the environment:

   ```bash
   cd ~/htru1-psc-pulsar-ranking
   ```

   ```bash
   source .venv/bin/activate
   ```

2. **Check the authorization.** Your verbal permission from the person who runs PSC was
   recorded on 2026-12-02. It is recorded as **verbal**, not written. Confirm with:

   ```bash
   python scripts/exp012_pilot_tracker.py status
   ```

   It should print `Authorization recorded (verbal): listing_imports yes, plot_fetch yes`.

   - **If you remember the date of the conversation,** record it. This replaces the
     record and keeps the old one in history:

     ```bash
     python scripts/exp012_pilot_tracker.py authorize --kind verbal --granted-by "the person who runs PSC" --listing yes --fetch yes --evidence "Verbal, in a direct conversation with me: permission to use PSC data for this research" --date 2026-11-20
     ```

     Also put the date in `DATA_USE.md`.
   - **If she later confirms by email,** record it again with `--kind written`, and quote
     the email in `--evidence`.

3. **See what is already used:**

   ```bash
   python scripts/exp012_pilot_tracker.py guide
   ```

   It prints the 88 pulsars and the MJD ranges, per survey, that earlier experiments used.
   Candidates from those pulsars or on those nights are rejected automatically, so skip
   listing pages made up of them.

4. **Turn the extension off** in the browser you use for PSC, or use a browser profile
   without it. Do this for **all** pilot work. The extension shows model scores, and your
   grades must not see them.

## Step 1: copy one listing page from PSC

Do this in your normal PSC session, with the extension off.

1. Open **PSRsearch**, and choose AO327 or GBNCC.
2. Open one tab: **Known Pulsars**, **New Pulsars**, **RFI** or **Noise**.
3. Select the table rows on the page and copy them. Including the header row is fine.
4. Paste them into a **plain-text** file, and save it outside the project. A good place is
   a folder such as `~/Desktop/psc_pastes/`, with names like `gbncc_rfi_p07.tsv`.
   - In TextEdit, choose Format → Make Plain Text before pasting. VS Code also works.
   - **Use one file per page and tab.** Never mix tabs or surveys in one file.

**What to copy first (most units per minute):**
1. **RFI:** each night counts once, and only 2 rows per night are used. A page spanning
   **many different dates** is worth far more than 30 rows from one night.
2. **Known Pulsars / New Pulsars:** bright pulsars repeat, and many are already used.
   Pages sorted by name or position, away from the names `guide` lists, give the most new
   sources. AO327 sources are the hardest to find, so start early.
3. **Noise:** only 5 nights per survey are needed. One or two pages from different dates
   usually cover it.
4. **Periods:** `status` shows how each class's periods are spread. Steer later pages
   toward period bands that are thin.

## Step 2: check, then import

Preview what the file would add. **This stores nothing.**

```bash
python scripts/exp012_pilot_tracker.py check ~/Desktop/psc_pastes/gbncc_rfi_p07.tsv --survey gbncc --tab rfi
```

It reports:
- how many rows are new;
- the reason for every rejection;
- how many units the file would add toward the targets.

**If it would add units,** import the file:

```bash
python scripts/exp012_pilot_tracker.py import ~/Desktop/psc_pastes/gbncc_rfi_p07.tsv --survey gbncc --tab rfi
```

**If it would add nothing,** delete the file and copy a different page.

**Import rules:**
- Imports are stored unchanged.
- Re-importing the same file is refused.
- Rows repeated from earlier imports are skipped.
- Candidates chosen earlier never change when you import more.

## Step 3: see where you are

```bash
python scripts/exp012_pilot_tracker.py status
```

| Column | Meaning |
|---|---|
| imported / eligible | rows you pasted / rows that passed every check |
| el.units | distinct pulsars or nights among the eligible rows |
| selected | units chosen so far (up to the target) |
| final | units with a final label |
| to grade | rows waiting for your grade (with an estimate in minutes) |

**Rejection reasons** (the "Ineligible" line):

| Reason | Meaning |
|---|---|
| `plot_already_used`, `night_already_used`, `pulsar_already_used` | Used by an earlier experiment |
| `near_unidentified_existing_source` | An unidentified existing source is nearby |
| `known_tab_without_accepted_atnf_match` | The catalogue cross-match didn't confirm it |
| `rfi_or_noise_row_matches_catalogued_pulsar` | An "RFI" row that lines up with a real pulsar |
| `grade_does_not_match_tab` | Probably imported with the wrong `--tab` |
| `listed_under_two_tabs_or_surveys` | The same plot appears under two tabs or surveys |

To see every row's status, add `--rows`. That writes `data/exp012/pilot/rows.csv`.

## Step 4: grade (only the rows that need it)

**You never grade:**
- already-used candidates, which are rejected before any sheet is made;
- known pulsars with a strong catalogue match, which are accepted automatically;
- crowd labels with recorded agreement (step 5), apart from a 20% audit sample.

**Once: clickable links.** Open any candidate's page in PSC and copy its address. Replace
the plot number in it with `{plot_id}`, then run:

```bash
python scripts/exp012_pilot_tracker.py config --plot-url-template "https://pulsars.nanograv.org/<the page address with {plot_id}>"
```

**Each grading session (about 20 minutes for 40 rows):**

1. Make a sheet:

   ```bash
   python scripts/exp012_pilot_tracker.py sheet --limit 40
   ```

2. Open the new `data/exp012/pilot/sheets/sheet_NNN.csv` in Numbers or Excel. For each
   row, click the link (extension off), look at the plot, and fill two columns.

   **`label`, when `kind` is `pool`** (is it interference, nothing, or a pulsar?):

   | Label | Use it for |
   |---|---|
   | `rfi` | Terrestrial interference: zero-DM peak, narrowband or broadband bursts, mains harmonics, drifting signals |
   | `noise` | Nothing coherent; random fluctuations only |
   | `pulsar_like` | A real dispersed periodic signal. It is set aside for PSC, not used. |
   | `uncertain` | You can't tell |

   **`label`, when `kind` is `confirm`** (is this detection the catalogued pulsar named in
   `atnf_name`?): `confirmed`, `harmonic`, `sidelobe`, `wrong_dm`, `not_source` or
   `uncertain`.

   **`seen_before`:**
   - `no`;
   - `graded_in_psc`: you graded this candidate on PSC before;
   - `seen_with_extension`: you looked at it with the extension on.

   Either of the last two removes the row, and the tracker picks a replacement.

   **Out of time?** Leave the remaining rows **completely blank**. They return on the
   next sheet.

3. Save as CSV in the same place, then store it:

   ```bash
   python scripts/exp012_pilot_tracker.py grades data/exp012/pilot/sheets/sheet_001.csv
   ```

4. Run `status`. Import more pages if units are short, or make the next sheet.

**While grading:**
- **Never submit grades in PSC.** Record them only in the sheet.
- **Grade from the plot alone.** If the page shows the crowd grade, try not to let it
  decide.
- **Disagreeing with the crowd is fine.** The row becomes `uncertain`, a replacement is
  chosen, and the row is kept for a sensitivity analysis. Don't try to match the crowd.

## Step 5 (optional): crowd grade breakdowns

Only do this if PSC shows how many graders gave each grade. A crowd label is accepted
without your grade only when **at least 2 graders** gave the consensus grade **and** they
make up **at least 75%** of its grades. The "Count" column alone never qualifies.

Write a CSV with the columns `plot_id,agreeing,total`, then store it:

```bash
python scripts/exp012_pilot_tracker.py agreement ~/Desktop/psc_pastes/breakdowns_01.csv
```

If PSC shows no breakdowns, skip this step. You grade those rows instead: about 240 in
all, roughly 2 hours over several sessions.

## Step 6: fetch the plots and freeze the set

Start this when `status` shows **"Targets met: yes"** and **"To grade: 0"**.

1. **Fix the list.** It holds the final-label rows plus your `uncertain` rows, which are
   kept for the sensitivity analysis:

   ```bash
   python scripts/exp012_pilot_tracker.py fetch-list
   ```

2. **Fetch.** Plots come one at a time, 3 seconds apart, 50 per run. Repeat until it says
   every plot is fetched; each run takes about 2.5 minutes.

   ```bash
   python scripts/exp012_pilot_tracker.py fetch
   ```

   It stops at the first error. If PSC refuses a request, stop and ask.

3. **Freeze:**

   ```bash
   python scripts/exp012_pilot_tracker.py freeze
   ```

   - It checks and seals every file, and computes the shape and artifact gates.
   - It decides each survey's role (confirmatory or descriptive) from the counts alone.
   - It writes `outputs/exp012/pilot_freeze/summary.json`, which holds counts and no plot
     IDs.
   - If you can't reach the targets, `freeze --accept-shortfall` freezes what exists and
     records that it fell short.

4. **Commit the summary.** This releases the sealed set to the evaluation:

   ```bash
   git add outputs/exp012/pilot_freeze/summary.json && git commit -m "EXP-012P data freeze"
   ```

## Step 7: evaluate (once)

The evaluation script is built, committed, and tested on synthetic data only. Run it a
single time:

```bash
python scripts/exp012_pilot_evaluate.py
```

**What it does:**
- It refuses to run if its code is uncommitted, if the freeze summary isn't committed, if
  any sealed plot has changed, or if a report already exists.
- It scores every row once with the four frozen models, duty cycle (native and on the
  CNN input), the C1 row-shuffled control, and the metadata and artifact forests.
- It runs the usefulness test (`hybrid_E2` first, then the fixed sequence, both surveys)
  and every descriptive analysis.
- It writes the required wording for each model.
- It takes about 10 minutes.

Commit the report:

```bash
git add outputs/exp012/pilot_eval/report.json outputs/exp012/pilot_eval/report.md && git commit -m "EXP-012P evaluation"
```

`data/exp012/pilot/eval_scores.csv` holds per-row scores and stays local.

**Reading the result:**
- "Validated (pilot)" applies only to a model that passes in **both** surveys.
- Everything else is "preliminary".
- Quote the wording the report gives.

## If something goes wrong

| Message | What to do |
|---|---|
| `Not authorized for …` | The authorization record is missing. Rerun the `authorize` command in "Before you start". |
| `this exact file was already imported` | Nothing to do; it is already in. |
| `no rows recognised` | The paste lost its tabs or grades. Copy again into a plain-text file. |
| Many `grade_does_not_match_tab` | The file was imported with the wrong `--tab`. Import the right file; the wrong one stays harmlessly ineligible. |
| `import … changed after it was stored` | A stored import was edited. Restore it from your original paste. |
| `graded twice with different answers` | A later sheet contradicts an earlier one. Fix the new file; keep the first answer unless it was a typo. |
| `rows still need grades` | Make and fill another sheet. |

## Never

- Grade with the extension on.
- Submit grades to PSC as part of this pilot.
- Copy pages automatically, or fetch anything outside `fetch`.
- Edit files inside `data/exp012/pilot/imports`, `grades` or `sealed`.
- Commit anything from `data/exp012/pilot/`, or share plots, listings or plot IDs.
- Describe the permission as written, unless a written confirmation has been recorded.
