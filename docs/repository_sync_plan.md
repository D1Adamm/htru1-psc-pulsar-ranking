# Repository synchronization plan (proposal, 2026-12-07)

Status: **for the owner's review. Nothing has been pushed, deleted, force-pushed or
rewritten.**

Update (2026-12-07, later): `milestone5-model-selection` has since gained this plan's own
commit and the Milestone 6 design prototypes. The prototypes are synthetic only: no PSC
data, no plot IDs, and the same content scans pass. That adds 2 commits to the 47 counted
below; the fast-forward strategy is unchanged.

Update (2026-12-08): one more local commit adds the following, so the counts in section 7
are now short by its files:
- EXP-017, the interpretation audit:
  - protocol, results and script;
  - one aggregate `outputs/exp017/audit/report.json` (counts and AUCs only; no plot IDs
    and no per-candidate values).
- The consolidated Milestone 6 prototype (`extension/design/prototypes/assistant/`), with
  its review and quantized synthetic shots.
- The DESIGN.md §13 amendment.

The groups and statuses in section 7 are unchanged. The new files fall under "Include".
The aggregate EXP-017 report follows the EXP-013 to EXP-016 practice; whether aggregate
reports belong in the repository at all is still the owner's call.

All findings below come from:
- local git;
- the GitHub API (read-only, through `gh`, which is signed in);
- content scans of everything a push would publish.

## 1. Where things stand

| | |
|---|---|
| Remote | `git@github.com:D1Adamm/htru1-psc-pulsar-ranking.git`, **private since 2026-12-07** (owner's decision; it had no stars, forks or Pages, so nothing was lost), default branch `main` |
| Public `main` | `54fb3d3`, merge of PR #4 (README for EXP-005 to EXP-009), last push 2026-11-10 |
| Remote branches | `main`, `exp009-cnn-pilot`, `docs/readme-exp009`, `add-poster-assets`, `track-experiment-outputs`; all four non-main branches are already merged into `main` (PRs #1 to #4) |
| Remote tag | `exp009-final` → `933b8d3`; the local annotated tag points at the same commit |
| Local worktrees | one (this checkout) |
| Stashes | none |
| Uncommitted changes | none |

### Unpushed work: one linear chain of 47 commits

```
origin/main 54fb3d3
  └─ main = exp010-geometry-audit   c59a7da   +6   EXP-010 parts A–B, EXP-011
      └─ extension-milestone1       595fbec   +2   Milestone 1 + live-test fixes
          └─ extension-milestone2   1304dfb   +2   Milestone 2 (hybrid_E2 export)
              └─ extension-milestone3   3521351   +3   Milestone 3 + live test
                  └─ exp013-injection-benchmark   32a6a03   +3
                      └─ exp014-features-rerun    8cfe72a   +4
                          └─ exp015-program       26022ac   +7
                              └─ exp012-plan      2be6901   +16  EXP-012 plan, freeze, Amendments 1–2, EXP-012P, Milestone 4 (e777f60)
                                  └─ milestone5-model-selection   00cc4b2   +4  EXP-016, Milestone 5, live test, design system
```

**What the chain contains:**
- Every branch is an ancestor of the next. There are no divergent histories, and
  **no merge conflicts are possible**: `main` can fast-forward to
  `milestone5-model-selection`.
- No remote commit is missing locally.

**Not yet on GitHub:**
- EXP-010, -011, -013, -014, -015 and -016;
- the EXP-012 plan, freeze, Amendments 1–2 and EXP-012P records;
- extension Milestones 1–5;
- `DATA_USE.md`;
- the design system.

**One dependency to watch:**
- `exp012-plan` belongs to the EXP-012 session and may gain commits after `2be6901`.
- Those would then sit on a side branch off `milestone5-model-selection`'s history.
- They can be merged later. The two lines touch different files (EXP-012 records and
  tools versus extension, EXP-016 and design), so a conflict is unlikely.

## 2. What a push would publish

I scanned all 197 files the 47 commits add, plus their commit messages and every blob in
their history.

| Check | Result |
|---|---|
| Raw PSC JSON, plot arrays, `data/psc/raw/`, `data/exp012/` contents | **None in any commit on any branch.** Only `data/exp012/.gitignore` is tracked. |
| PSC plot IDs (matched against 2,746 known IDs and 10,079 tokens from `data/exp012/`) | **No new ones.** 3 IDs in `extension/tests/core.test.mjs` (URL-detection test) are already in public `main`. The other matches were decimals in a synthetic fixture. Commit messages: none. |
| EXP-012 pilot identities | None. No unused Amendment-3 source is named. 7 pulsar names appear in two test files. |
| Per-candidate values | None. The largest arrays in pushed reports have 60 entries or fewer; reports are aggregates. |
| Screenshots | None. No PNG or JPEG is added. |
| Credentials and secrets | None found (token, key, private-key and password patterns). Only email: the commit author's, already public. |
| Large files | `extension/models/hybrid_e2/cnn_e2.onnx` (1.07 MB) and three synthetic test fixtures (0.3–1.4 MB). |
| Deployed `hybrid_area_rownorm_v1` weights, stacker, score reference | **Not committed** (git-ignored); only the model card is tracked. |
| History-only paths | One file deleted in the chain (`extension/src/sidepanel/hybrid_runtime.js`); plain code. |
| EXP-009 protections | `verify_exp009_protected.py`: all 100 protected entries unchanged at the tip. Fast-forwarding changes no file. |

### Needs your decision before any push

1. **Decided 2026-12-07: the repository is now private.** It was public and already held
   PSC-derived material:
   - Public `main` contains `data/psc/*.csv` (candidate lists with plot IDs, labels,
     coordinates, periods and DMs), per-candidate scores (`outputs/predictions/`,
     `outputs/exp009/`), `poster_assets/` with native-resolution PSC plot figures, and
     checkpoints in `outputs/models/`.
   - `DATA_USE.md` records that **no permission to redistribute PSC data is
     documented**.
   - This exposure predates the push and is not created by it.
   - Making it private stopped further exposure. Anything copied while it was public
     (clones, caches) is out of reach; there were no forks. A history rewrite is no
     longer needed for privacy.
2. **`hybrid_E2` weights** (much less pressing now that the repository is private).
   - The 47 commits include `extension/models/hybrid_e2/cnn_e2.onnx` and `stacker.json`,
     fitted on PSC labels (Milestone 2, committed before the 2026-12-02 data-use rule).
   - Pushing to a public repository redistributes a PSC-derived model.
   - Keeping them out would need the unpushed history rewritten before the first push
     (for example, removing those two files from `1304dfb` onward). The extension's
     rollback would then also be a local build, like the deployed model.
3. **Governance text in `DATA_USE.md` and the EXP-012 records.**
   - These describe the verbal authorization and the 2026-12-07 access incident.
   - They would become public.
   - That may be what you want, for transparency, but it is your call.

## 3. Proposed strategy

**Recommended order:**
1. **You decide on visibility** (section 2, item 1). My recommendation: make the
   repository **private** until PSC's permission is in writing. Then a push is a backup
   and collaboration step, not a publication.
2. **You decide on the `hybrid_E2` weights** (item 2). If the repository stays private,
   no rewrite is needed.
3. **Fix authentication** (section 4).
4. **Fast-forward `main` locally:**

   ```bash
   git switch main
   ```

   ```bash
   git merge --ff-only milestone5-model-selection
   ```

   Then run `python -m unittest discover -s tests`, `cd extension && npm test` and
   `python scripts/verify_exp009_protected.py`.
5. **Push `main` only:**

   ```bash
   git push origin main
   ```

   This is a fast-forward, with no force. Keep the feature branches local. They are all
   contained in `main`, and pushing them would add nothing but clutter.
6. **Optional milestone tags**, annotated and pushed by name (for example
   `extension-m5`, `exp016`). Tags are public too.
7. **Later, merge `exp012-plan` into `main`** with a normal merge commit if it has moved
   on. No force-push, ever.
8. **Clean up branches only after you confirm.** These branches are fully merged and
   could be deleted:
   - local: `add-poster-assets`, `track-experiment-outputs`, `docs/readme-exp009`,
     `exp009-cnn-pilot`;
   - remote: the same four, all merged by PRs #1 to #4.

   Nothing is deleted until you say so.

**Alternative, if you prefer review on GitHub:**
- Push `milestone5-model-selection` as a branch.
- Open a PR into `main` and merge it with the "Rebase and merge" or fast-forward
  setting, so the linear history and its hashes stay intact.
- That publishes the branch at once, so the same item 1 and item 2 decisions apply
  first.

## 4. GitHub authentication: the cause and the fix

**What happens:**
- `git` uses SSH (`ssh.github.com:443`, set in `~/.ssh/config`).
- `ssh -T git@github.com` fails with `Permission denied (publickey)`.

**The cause is not a missing key.**
- `~/.ssh/id_ed25519` is registered on your GitHub account as "Adam Mac" (fingerprint
  `SHA256:mOQzaBhh…`, which matches).
- The key is **protected by a passphrase**, and the macOS SSH agent currently holds
  **no identities**.
- A non-interactive shell, such as Claude's, cannot type the passphrase, so the key is
  never offered.
- `gh` itself is signed in over HTTPS (keyring token), which is why API reads work.

**Fix, run by you in a terminal (I will not handle the passphrase):**

```bash
ssh-add --apple-use-keychain ~/.ssh/id_ed25519
```

This stores the passphrase in your macOS keychain and loads the key into the shared
agent, which Claude's shell also uses. Then check:

```bash
ssh -T git@github.com
```

It should greet you as `D1Adamm`.

**Optional, so it survives a reboot.** This edits your global `~/.ssh/config`, which I
have not touched. Add under `Host github.com`:

```
  AddKeysToAgent yes
  UseKeychain yes
```

**Alternative without SSH:**
- Push over HTTPS with the `gh` token (`gh auth setup-git`, then an `https://` remote
  URL).
- `gh auth setup-git` writes a credential helper into your global `~/.gitconfig`, so
  that one is also your call.

## 5. Stale documentation

| File | State | Action |
|---|---|---|
| `README.md` | Describes the project up to EXP-009. It does not mention EXP-010 to EXP-016, EXP-012, the extension or `DATA_USE.md`. | **Not edited.** Its hash is an EXP-009 protected entry (`experiments/exp009_protected_hashes.sha256`). Updating it means re-recording that hash, as was done once before in `acf98cd`. Proposed text: section 6. |
| `CLAUDE.md`, `PULSAR_499_CLAUDE_HANDOFF.md` | Local only (git-ignored). `CLAUDE.md` lacks EXP-016 and Milestone 5. | My edits to `CLAUDE.md` are refused by permissions. Suggested bullet: section 6. |
| `DATA_USE.md` | "Use so far: none … on hold since 2026-12-02". `CLAUDE.md` records that collection resumed on 2026-12-07 under Amendment 2. | **Not edited.** This is the EXP-012 session's governance record. Flagged in the shared session notes. |
| `extension/README.md`, `MILESTONE5.md`, `LIVE_TESTING.md` | Current as of `271b137` / `00cc4b2`. | None needed. |

## 6. Draft status text, for you to apply

**README.md**, new section after "What we found". Applying it needs the EXP-009 hash
re-recorded in the same commit:

> **After EXP-009 (Nov–Dec 2026).**
> - EXP-010 to EXP-015 audited the image-shape shortcut, compared the CNN with physical
>   features (EXP-011), and stress-tested it with injected pulses (EXP-013).
> - Together they found that the CNN adds no established value beyond physical features
>   on this data.
> - EXP-012 froze four candidate models and a protocol for testing them on new,
>   independent PSC data. A small pilot is in progress.
> - EXP-016 picked `hybrid_area_rownorm_v1` from existing evidence only. That choice is
>   exploratory and not independently validated.
> - The PSC Candidate Assistant browser extension (`extension/`) shows that model's
>   score next to physical indicators for reviewers. The score is not a probability.
>   See `DATA_USE.md` for what may and may not be shared.

**CLAUDE.md**, "Current reported state":

> - **EXP-016 / Milestone 5** — `hybrid_area_rownorm_v1` deployed in the extension
>   (exploratory selection on reused data), `hybrid_E2` kept as rollback; live-tested on
>   PSC 2026-12-07. See `experiments/exp016_model_selection.md`,
>   `extension/MILESTONE5.md`, `extension/LIVE_TESTING.md`. Design system for Milestone
>   6: `extension/DESIGN.md`.

## 7. Push inclusion review (2026-12-07, for review before any push)

A fast-forward of `main` to this branch adds **271 files** and deletes or modifies none
of the files on GitHub (`git diff --name-status origin/main..HEAD`: all `A`). Grouped:

| Group | Files | Size | What it is | Status |
|---|---|---|---|---|
| `extension/src`, `extension/tools`, `extension/perf`, top-level `extension/*` | 57 | 0.3 MB | Extension code, docs (README, MILESTONE1–5, LIVE_TESTING, DESIGN), aggregate performance records | Include |
| `extension/tests` | 10 | 2.1 MB | Unit tests and **synthetic** fixtures (no plot IDs; 3 public IDs in a URL-parsing test) | Include |
| `extension/design` | 79 | 6.1 MB | Design system, pinned references (with licences), Milestone 6 synthetic prototypes, reviews, quantized synthetic screenshots | Include |
| `extension/models/hybrid_e2/` | 3 | 1.08 MB | Rollback model: ONNX CNN and stacker **fitted on PSC labels**, plus model card | **Decide** (item 2); fine for a private repository |
| `extension/models/hybrid_area_rownorm_v1/model_card.json` | 1 | <0.01 MB | Model card only; the deployed weights stay git-ignored | Include |
| `experiments/` | 22 | 0.26 MB | EXP-010 to EXP-016 protocols and results; EXP-012 protocol, amendments 1–2, proposed amendment 3, pilot instructions, grading criteria | Include; contains governance text (item 3) |
| `outputs/exp010`–`exp016` | 39 | 1.2 MB | Aggregate reports (`report.json/md`, `metadata.json`), EXP-011 v0 scorer, EXP-012 frozen-candidate manifest and verification | Include; scanned: no per-candidate arrays over 60 entries, no plot IDs |
| `scripts/`, `src/`, `tests/` | 56 | 0.6 MB | Experiment code and tests | Include |
| `DATA_USE.md`, `data/exp012/.gitignore`, `requirements-extension.txt`, this file | 4 | 0.02 MB | Governance, ignore rule (the EXP-012 data itself stays local), dependency pin | Include |

**Never included** (git-ignored, verified with `git check-ignore`): `data/exp012/`
contents, `data/psc/raw/`, the deployed `hybrid_area_rownorm_v1` weights, stacker and
score reference, `extension/node_modules/`, `extension/vendor/`.

**Before pushing**, the remaining decisions are: item 2 (keep `hybrid_E2` in history:
recommended now that the repository is private), item 3 (governance text: fine in a
private repository), the push method (section 3, step 4–5), and whether README.md gets
the section 6 update in the same push. Nothing has been pushed.
