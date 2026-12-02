# EXP-012 — What to request, and from whom

| Field | Value |
|---|---|
| `status` | Prepared 2026-12-01. **Nothing has been sent.** The owner sends these requests. |
| `protocol` | `experiments/exp012_protocol.md` v1.0 |
| `numbers from` | `outputs/exp012/planning/designs.md` |

Nothing in EXP-012 proceeds past "Now" (protocol section 16) until P1 is answered in
writing and recorded in `DATA_USE.md`.

## Summary

| # | Request | Ask | Blocks | Needed for |
|---|---|---|---|---|
| P1 | Written authorization to use PSC candidate data for EXP-012 | PSC leadership | everything | any request beyond counts, any fetch |
| P2 | Access route: metadata export (preferred), or approved rate-limited fetching | PSC administrators | steps 3, 5 | selecting units without crawling |
| P3 | Feasibility counts, or the metadata export itself | PSC administrators | step 3 | setting targets and the tier |
| P5 | Procedure for possible discoveries | PSC | step 6 | labelling |
| P6 | Confirmation on crowd-grade use and grader privacy | PSC | step 3 | the sampling frame |
| S1 | Scientific sign-off on protocol v1.0 | Research supervisor | step 3 | starting collection |
| S2 | Help with the PSC request (endorsement, right contact) | Research supervisor | P1 | — |
| S3 | Expert labellers (P4): two graders and an adjudicator | Research supervisor, PSC mentors | steps 4, 6 | labels |
| S4 | Data-handling approval: local storage, backup, retention | Research supervisor | step 5 | storing plots |
| S5 | Whether any ethics review applies | Research supervisor | step 3 | — |
| P7 | 1.3–3.6 GB local storage, backed up | Owner | step 5 | — |

## A. PSC leadership and administrators

### P1 — Written authorization

Ask for written answers to each point:

1. **Research use.** May the project use AO327 and GBNCC candidate plots to evaluate
   four frozen ranking models? This is decision support for reviewers, with no
   automatic rejection and no submitted classifications.
2. **Volume.** At most this many plot JSON files, all stored locally:

   | Tier | Plots |
   |---|---|
   | Minimum | 3,655 |
   | Recommended | 6,360 |
   | Ideal | 10,070 |

   These counts include up to 2 spare plots per night, used to balance array shapes,
   and the natural-distribution sample.
3. **Storage and retention.**
   - The plots stay on one local disk plus a local backup, never in a public
     repository or cloud service.
   - Retention is for the duration of the project. Deletion happens on request, or at
     a date PSC sets.
4. **Publication of results.** Specifically:
   - May aggregate results (AUCs, counts, intervals) be published, for example in a
     course paper?
   - May individual plot IDs, pulsar names or per-candidate scores be published, or
     must they stay local? Plot IDs already appear in the repository; the answer
     settles whether they may stay.
   - May figures made from plot arrays be published?
5. **Trained models.** May models fitted on PSC data, including the one inside the
   reviewer extension, be distributed? This matters for the extension's eventual
   release, which is on hold.
6. **Acknowledgement.** What wording should publications use?
7. **Existing data.** Is the earlier cache of 2,746 plots, and the project's use of
   them, covered retroactively? `DATA_USE.md` records this as pending.

### P2 — Access route

**Preferred: a metadata-only export.**
- It contains no plot arrays.
- It covers AO327 (Arecibo 327 MHz) and GBNCC (GBT 350 MHz) candidates.
- It has one row per candidate, ideally **every** candidate on each listed night,
  ungraded ones included.

The tooling reads these columns:

| Column | Required | Notes |
|---|---|---|
| `plot_id` | yes | PSC candidate ID |
| `survey` | yes | or telescope plus band, so AO327, GBNCC and GBT 820 can be told apart |
| `mjd` | yes | observation MJD; defines the night |
| `ra`, `dec` | yes | beam position (sexagesimal or degrees) |
| `period_ms`, `dm` | yes | folded period and best DM |
| `sigma` | preferred | PRESTO significance |
| `psc_consensus` | preferred | consensus class, or empty if ungraded; the value vocabulary is needed |
| `psc_count` | preferred | number of grades; **no grader identities** |
| `input_file` or beam/scan ID | preferred | identifies the observation |
| array shape (subbands, subintervals, phase bins) | optional | lets shape quotas be planned before fetching |

**Fallback: approved rate-limited fetching** of the selected plots, from the owner's
own authorized account. Ask PSC for:
- a maximum request rate;
- a time window;
- whether an API or bulk route is preferred.

The project will fetch only the plots listed by the selection step.

### P3 — Feasibility counts

The export itself is enough: the project computes these counts locally and shares only
aggregates. Otherwise, ask PSC for aggregate counts per survey:

1. **Candidates and nights:**
   - total candidates;
   - candidates per night (median);
   - number of observing nights;
   - range of years.
2. **Grading:**
   - how many candidates are graded, and how many ungraded;
   - whether ungraded candidates are accessible.
3. **Consensus classes:** the vocabulary, and counts per class.
4. **Known pulsars:**
   - how many distinct known pulsars have candidate plots;
   - how many detections per pulsar.

   If PSC has no cross-match, the export lets the project run its own against ATNF
   psrcat v2.9.0.
5. **Natural frame:** whether full per-night listings exist. This decides whether
   EXP-012N can run.

### P5 — Possible discoveries

What should happen if blind labelling turns up a pulsar-like candidate that matches no
catalogued pulsar? EXP-012 excludes such candidates and follows PSC's procedure.

### P6 — Crowd grades and privacy

Ask PSC to confirm that using consensus labels and grade counts, and nothing that
identifies graders, is acceptable. Many graders are students.

### Draft message to PSC (not sent)

> Subject: Request: permission and metadata for an independent evaluation of PSC candidate-ranking models
>
> Dear [PSC contact],
>
> I am [name], working on a decision-support project for PSC reviewers with [supervisor].
> The project ranks AO327 and GBNCC candidates to help reviewers. It never rejects
> candidates or submits classifications. We have frozen four candidate models, and we
> would like to evaluate them once on PSC candidates they have never seen. The
> evaluation design and every decision rule are fixed in advance.
>
> Before collecting anything, I would like to ask:
> 1. whether this research use is permitted, and on what terms. This covers local storage
>    only, publication of aggregate results, whether plot IDs, per-candidate scores or
>    trained models may be shared, and acknowledgement wording. It also covers whether
>    our earlier use of about 2,700 cached plots is acceptable;
> 2. whether you could provide a metadata-only export (no plot arrays) for AO327 and
>    GBNCC candidates. The columns are plot ID, survey or band, MJD, RA/Dec, period,
>    DM, sigma, consensus label and grade count, with no grader identities. Ideally it
>    lists every candidate on each night. We would then fetch only the plots our
>    pre-registered rules select: about 6,400 at most, or 3,700 in a minimal design.
>    If an export is not possible, could we fetch those plots at a rate you set?
> 3. what procedure we should follow if expert labelling finds an unrecognized
>    pulsar-like candidate.
>
> I can share the full protocol. Thank you for considering this.
>
> [name]

## B. Research supervisor

### S1 — Scientific sign-off on protocol v1.0

Ask the supervisor to review and approve, in particular:
- **Margin and floor:** the 0.03 non-inferiority margin and the 0.85 usefulness floor,
  both approved by the owner.
- **Both-surveys requirement and its cost.** At the recommended size, a model truly
  as good as the deployed one shows H1 in both surveys with probability only
  0.53–0.76 (protocol section 8). The options are:
  1. accept this;
  2. aim for the ideal size (0.71–0.89);
  3. amend the rule before any data is collected.
- **The fallback rule F1–F4** (protocol section 9.3), especially F3: an AO327
  shortfall makes AO327 descriptive only.
- **The natural-sample design** (protocol section 14) and its descriptive-only status.

### S2 — The PSC request

- Who is the right PSC contact for data-use permission?
- Would the supervisor endorse the request, or send it jointly?

### S3 — Expert labellers (P4)

Three people are needed, each experienced with PRESTO candidate plots, for example PSC
mentors or pulsar astronomers, ideally from outside the project. Each must agree to:
- label blind: no model scores, no PSC consensus, no extension;
- not discuss labels with the other grader before adjudication;
- read the labelling guidelines, which are written with them, and calibrate on
  already-used plots only.

| Role | Task | Minimum | Recommended | Ideal |
|---|---|---|---|---|
| G1 | Blind labels for all RFI, noise and natural candidates; confirms every pulsar detection (E1) | 21 h | 36 h | 57 h |
| G2 | Same blind labels, independently; second confirmation of weak pulsar matches (E2) | 17 h | 31 h | 50 h |
| ADJ | Adjudicates disagreements (about 10%) | 5 h | 8 h | 12 h |
| **Total** | includes 2 h calibration each | **43 h** | **76 h** | **119 h** |

Each tier's hours, with or without the natural sample, set the design tier (protocol
9.1). Ask for:
- the names, or the routes to finding the experts;
- each expert's hour commitment;
- whether the supervisor will serve in a role (adjudicator is a natural fit).

### S4 — Data handling

Approval for:
- local storage: about 1.3–3.6 GB of plot JSON on one disk, plus a local backup;
- git-ignored folders only, with no cloud sync;
- retention until the project ends, or as PSC requires;
- any university data-handling requirements that apply.

### S5 — Ethics review

Does using PSC consensus grades (no grader identities) and expert labels need any
ethics or human-subjects determination? Most likely not, but the supervisor should
decide.

### Draft message to the supervisor (not sent)

> Subject: EXP-012 protocol for sign-off, and help with PSC data access and expert labellers
>
> Hi [supervisor],
>
> I have frozen four candidate models and written a pre-registered protocol for testing
> them on new PSC data (attached: exp012_protocol.md). No new data has been collected.
> Before I ask PSC for anything, I would value your sign-off on the design and help
> with three things:
> 1. **Protocol review.** Specifically the 0.03 non-inferiority margin, the 0.85
>    usefulness floor, and the rule that confirmation must hold on both AO327 and GBNCC.
>    At the recommended size, that rule leaves 25–47% of runs inconclusive even when a
>    model is as good as the deployed one.
> 2. **PSC permission.** Who should I contact, and would you endorse or co-sign the
>    request? A draft is attached.
> 3. **Expert labellers.** Two graders and an adjudicator who know PRESTO plots:
>    about 76 hours in total at the recommended size, or 43 hours at the minimum.
>    Would you be willing to adjudicate?
>
> I also need your approval for storing up to about 3.6 GB of plot data locally, with a
> local backup. Please also tell me whether any ethics review applies.
>
> Thanks,
> [name]

## C. The owner's own steps

- **Fill in `DATA_USE.md`** with P1's answer before step 3. The file is untracked;
  the owner edits it.
- **P7 storage:** 1.3–3.6 GB under `data/exp012/`, plus a backup next to
  `~/Backups/htru1-psc-pulsar-ranking/`.
- **Record dated amendments** to the protocol for the section 18 items once the export
  and the experts are available.

## What will not happen without these answers

- No PSC request beyond aggregate counts, and no fetching.
- No labelling and no scoring.
- No change to the deployed extension; Milestone 4 stays on hold.
- Nothing pushed or published.
