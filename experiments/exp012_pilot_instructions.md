# EXP-012P pilot: how to collect, check and grade candidates

These steps follow Amendment 1 (`experiments/exp012_amendment_01_pilot.md`). The tool is
`scripts/exp012_pilot_tracker.py`. Everything it stores goes in `data/exp012/pilot/`. That
folder is git-ignored, so nothing you paste or grade ends up in GitHub.

**The goal:** about 400 candidates, split by survey:

| | AO327 | GBNCC |
|---|---|---|
| New pulsar sources (≤ 2 detections each) | 50 | 50 |
| RFI nights (≤ 2 rows each) | 50 | 50 |
| Noise nights (≤ 4 rows each) | 5 | 5 |

## Before you start (once)

1. Open a terminal in the project folder and activate the environment:

   ```bash
   cd ~/htru1-psc-pulsar-ranking
   ```

   ```bash
   source .venv/bin/activate
   ```

2. See what is already used:

   ```bash
   python scripts/exp012_pilot_tracker.py guide
   ```

   This prints the 88 pulsars and the MJD ranges, per survey, that earlier experiments
   used. Candidates on those nights or from those pulsars are rejected automatically.
   Use the list to skip listing pages made up of them.

3. **Turn the extension off** in the browser you use for PSC, or use a browser profile
   without it, for **all** pilot work. It shows model scores on PSC pages, and your
   grades must not see them.

## Step 1: get PSC's written answer (required before anything is stored)

PSC's public pages do not say whether participants may copy candidate listings or
store plots. The tracker therefore refuses to store any PSC listing until you record
a written answer.

1. Send the short note in section 13 of Amendment 1, through the PSC support ticket
   page or your PSC contact. It also asks what the "Count" column means, and whether
   grade breakdowns are visible.
2. When PSC replies, record exactly what they allowed:

   ```bash
   python scripts/exp012_pilot_tracker.py authorize --listing yes --fetch yes --evidence "PSC support reply from <name>, <how>: <what they allowed>" --date 2026-12-10
   ```

   - Use `no` for anything they did not allow. Recording again later replaces the
     answer and keeps the old one in history.
3. Update `DATA_USE.md`: fill in the recipient and date placeholders, and summarise the
   answer.

**If PSC says no to listings:** stop here. Nothing has been stored.

## Step 2: copy candidate listings from PSC

Do this in your normal PSC session (extension off).

1. Open **PSRsearch** and choose a survey: AO327 or GBNCC.
2. Open one tab: **Known Pulsars**, **New Pulsars**, **RFI** or **Noise**.
3. Select the table rows on the page, including the header row if you like, and copy
   them.
4. Paste into a **plain-text** file. In TextEdit, use Format → Make Plain Text first;
   VS Code also works. Save it anywhere outside the project, for example
   `~/Desktop/psc_pastes/gbncc_rfi_p07.tsv`.
   - **Use one file per page and tab.** Never mix tabs or surveys in one file.

**To save time:**
- **Known Pulsars / New Pulsars:** these tabs repeat bright pulsars many times, and
  many of them are already used. Pages sorted by name or position, away from the used
  names in `guide`, give the most new sources.
- **RFI:** each night counts once, and only 2 rows per night are used. Copying 30 rows
  from one night adds one unit. Pages spread over **many different dates** are the
  most useful.
- **Noise:** only 5 nights per survey are needed, so one or two pages from different
  dates are usually enough.
- **Period bands:** pages with a range of periods help. `status` shows how each class's
  periods are spread.

## Step 3: check a listing, then import it

Preview what a pasted file would add. This stores nothing:

```bash
python scripts/exp012_pilot_tracker.py check ~/Desktop/psc_pastes/gbncc_rfi_p07.tsv --survey gbncc --tab rfi
```

It reports how many rows are new, the reason for every rejection, and how many units
the file would add toward the targets.
- If it would add something, import it.
- If it would add nothing, discard the file and copy a different page.

```bash
python scripts/exp012_pilot_tracker.py import ~/Desktop/psc_pastes/gbncc_rfi_p07.tsv --survey gbncc --tab rfi
```

**What happens on import:**
- An imported file is stored unchanged.
- Re-importing the same file is refused.
- Rows that repeat earlier imports are skipped.
- Candidates chosen earlier never change when you import more.

## Step 4: see where you are

```bash
python scripts/exp012_pilot_tracker.py status
```

| Column | Meaning |
|---|---|
| imported / eligible | rows you pasted / rows that passed every check |
| el.units | distinct pulsars or nights among the eligible rows |
| selected | units chosen so far (up to the target) |
| final | units with a final label |
| to grade | rows waiting for your grade |

**The "Ineligible" line explains rejections:**
- `plot_already_used` / `night_already_used` / `pulsar_already_used`: earlier
  experiments used it.
- `near_unidentified_existing_source`: an unidentified existing source is nearby.
- `known_tab_without_accepted_atnf_match`: the catalogue cross-match didn't confirm it.
- `rfi_or_noise_row_matches_catalogued_pulsar`: an "RFI" row that lines up with a real
  pulsar.
- `grade_does_not_match_tab`: probably pasted under the wrong `--tab`.
- `listed_under_two_tabs_or_surveys`.

Add `--rows` to write `data/exp012/pilot/rows.csv`, with every row's status, if you
want to look at individual rows.

## Step 5: grade (only rows that need it)

You never grade:
- already-used candidates, because they are rejected before any sheet is written;
- known pulsars with a strong catalogue match, which are accepted automatically;
- crowd labels with recorded agreement (step 6), apart from the 20% audit sample.

**One-time convenience.** Open any candidate's page in PSC and copy its address. Replace
the plot number in it with `{plot_id}`, then:

```bash
python scripts/exp012_pilot_tracker.py config --plot-url-template "https://pulsars.nanograv.org/<the page address with {plot_id}>"
```

Sheets will then include a clickable link per row.

**Each grading session:**

1. Make a sheet (40 rows is about 20 minutes):

   ```bash
   python scripts/exp012_pilot_tracker.py sheet --limit 40
   ```

2. Open the new `data/exp012/pilot/sheets/sheet_NNN.csv` in Numbers, Excel or Google
   Sheets (offline copy). For each row, open the candidate (extension off) and fill in
   two columns:
   - **label**, for rows with `kind` = `pool`:
     - `rfi`: terrestrial interference (zero-DM peak, narrowband or broadband bursts,
       mains harmonics, drifting signals);
     - `noise`: nothing coherent, just random fluctuations;
     - `pulsar_like`: looks like a real dispersed periodic signal (it will be referred
       to PSC, not used);
     - `uncertain`: you can't tell.
   - **label**, for rows with `kind` = `confirm`: is this detection the catalogued
     pulsar named in `atnf_name`? Use `confirmed`, `harmonic`, `sidelobe`, `wrong_dm`,
     `not_source` or `uncertain`.
   - **seen_before**:
     - `no`;
     - `graded_in_psc` (you graded this candidate on PSC before);
     - `seen_with_extension` (you looked at it with the extension on).

     Either of the last two removes the row, and the tracker picks a replacement.

   Leave rows **completely blank** if you run out of time. They return on the next
   sheet.

3. Save as CSV and store it:

   ```bash
   python scripts/exp012_pilot_tracker.py grades data/exp012/pilot/sheets/sheet_001.csv
   ```

**Rules while grading:**
- **Do not submit grades in PSC.** Record them only in the sheet.
- **Grade from the plot alone.** If the PSC page shows the crowd grade, try not to let
  it decide.
- **Disagreements are expected.** If your label differs from the crowd's, the row
  becomes `uncertain` and is replaced automatically. Don't try to match the crowd.

## Step 6 (optional): crowd grade breakdowns

Only if PSC shows how many graders gave each grade. A crowd label is accepted without
your grade only when at least 2 graders gave the consensus grade, and they make up at
least 75% of all its grades. The "Count" column alone never qualifies.

Write a CSV with the columns `plot_id,agreeing,total`, then store it:

```bash
python scripts/exp012_pilot_tracker.py agreement ~/Desktop/psc_pastes/breakdowns_01.csv
```

If PSC doesn't show breakdowns, skip this step. You grade those rows instead, about
240 in all, or roughly 2 hours.

## Step 7: when `status` says "Targets met: yes" and "To grade: 0"

These steps need the `--fetch yes` authorization from step 1.

1. Fix the list of plots to fetch:

   ```bash
   python scripts/exp012_pilot_tracker.py fetch-list
   ```

2. Fetch them one at a time: 3 seconds apart, 50 per run. Run it again until it says
   everything is fetched. It stops at the first error; if PSC refuses a request, stop
   and ask.

   ```bash
   python scripts/exp012_pilot_tracker.py fetch
   ```

3. Freeze the pilot set:

   ```bash
   python scripts/exp012_pilot_tracker.py freeze
   ```

   - It checks every file and seals the set.
   - It computes the shape and artifact checks, and decides whether each survey has
     enough units (30 sources and 30 RFI nights) for the formal test.
   - It writes `outputs/exp012/pilot_freeze/summary.json`, which contains counts only
     and no plot IDs.
   - If you could not reach the targets, `freeze --accept-shortfall` freezes what
     exists and records that.

4. Commit the summary:

   ```bash
   git add outputs/exp012/pilot_freeze/summary.json && git commit -m "EXP-012P data freeze"
   ```

5. **Stop.** Nothing is scored yet. The evaluation script is built and committed next,
   before the sealed set is opened.

## If something goes wrong

| Message | What to do |
|---|---|
| `Not authorized for copying PSC tab listings` | Step 1 is not done, or PSC said no. |
| `this exact file was already imported` | Nothing to do; it is already in. |
| `no rows recognised` | The paste lost its tabs or grades. Copy again into a plain-text file. |
| Many `grade_does_not_match_tab` | The file was imported with the wrong `--tab`. Import the correct file instead; the wrong one stays harmlessly ineligible. |
| `import … changed after it was stored` | A stored import was edited. Restore it from your original paste. |
| `graded twice with different answers` | A later sheet contradicts an earlier one. Fix the new file, and keep the first answer unless it was a typo. |
| `rows still need grades` | Make and fill another sheet. |

## Never

- Paste or store anything before step 1.
- Grade with the extension on.
- Submit grades to PSC as part of this pilot.
- Copy pages automatically, or fetch anything outside `fetch`.
- Edit files inside `data/exp012/pilot/imports`, `grades` or `sealed`.
