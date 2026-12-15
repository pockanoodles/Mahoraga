# Can the ledger carry a power scale? Feasibility, 2026-12-15

The idea: one ladder of fighters, local and cloud. A fighter is a model, quantization, machine
and harness. Its power comes only from what it solves:
`P(f solves t) = σ(power_f − difficulty_t)`. Speed and cost go on the fighter's card,
never into power. This note is read-only. It changes no ledger, claim or protocol rule.
Every figure below comes from `docs/power_scale_fit.py` (stdlib only), run from the repo root:

    python3 docs/power_scale_fit.py --boot 1000                    # the tables below
    python3 docs/power_scale_fit.py --boot 1000 --censor-timeouts  # the timeout sensitivity

## The answer in six lines

1. **Local fighters fit now. The top of the ladder doesn't.** Opus 5.5 and Haiku 5.5 solved all 47
   tasks they ran, so their power has no upper bound. Only a one-sided bound exists (≥ +3.5 logits at
   the default prior), and the point estimate is the prior's. On this ledger, "who would win" between
   the cloud's top tiers is unanswerable.
2. **The bridge between local and cloud is fine. The ceiling is the problem.** All 47 tasks were run
   by eight fighters. Every task a local fighter solved, Opus solved too. Opus and Haiku failed
   none, so no task places the top.
3. **Local intervals are wide.** Each local power is ±0.8 to 1 logit on 47 tasks. A ±0.5-logit
   interval needs about 90 to 100 tasks for a mid-ladder local fighter and 160 for the weakest, at
   today's difficulty mix (computed below).
4. **Timeouts are not the hardware story.** In the clean 90-minute laptop run, 2 of 30 failures timed
   out and 28 were wrong answers. The same config on the Studio solved 18 to the laptop's 17. It was
   about 7 times faster (median 4.2 against 28.2 minutes). Scoring the two timeouts as missing moves
   the laptop's power by 0.05 logits.
5. **The harness is the biggest swing on the ladder.** Same model, same Studio: qwen3.5 under Claude
   Code solved 34 of 47, and under aider it solved 18. Discordant tasks split 17 to 1.
6. **Release-date anchoring isn't supported.** All three cloud fighters are one generation (5.5), run
   in one week of November. The repo records no release dates, only Opus 5.5's stated cutoff (June
   2026, `experiments/claims.json`).

## 1. What the ledger holds

There are 738 lines in 7 files. Every line is `tier: test-verified`. **No line is a repeat:**
`rep` is 0 on all 738, so attempt-to-attempt noise has never been measured. Below, blind primary
attempts are given as resolved/attempts per repo, with timeouts in brackets. `—` means not run.
`laptop-2026-10.jsonl` is left out, because its README calls it "not a result".

| Fighter (arm, machine) | attrs | more-itertools | click | mahoraga | ops |
| --- | --- | --- | --- | --- | --- |
| Opus 5.5, Claude Code (cloud) | 19/19 (0) | 28/28 (0) | — | — | — |
| Haiku 5.5, Claude Code (cloud) | 19/19 (0) | 28/28 (0) | — | — | — |
| Sonnet 5.5, Claude Code (cloud) | 16/19 (0) | 27/28 (0) | — | — | — |
| qwen3.5 131k, Claude Code, Studio 64 GB | 8/19 (0) | 26/28 (0) | — | — | — |
| qwen3.6 35b-a3b 131k, aider, Studio | 9/25 | 14/36 | 8/31 | 29/60 | — |
| qwen3.5 131k, aider, Studio | 8/25 | 15/36 | 5/31 | — | — |
| qwen3.5 default ctx, aider, Studio | 5/25 | 2/36 | 2/31 | 6/32 | — |
| qwen3.5 131k, aider, laptop 16 GB | 8/19 (0) | 9/28 (2) | — | — | — |
| qwen3.5 default ctx, aider, laptop | — | — | — | 5/18 | 1/9 |
| granite4.1 8b, aider, laptop | — | — | — | 0/18 | — |

The Studio aider rows have no timeout count because `studio-2026-10.jsonl` records no
`timed_out` or `limit_s`. Its longest attempt took 12.3 minutes, but the file doesn't say what
budget it ran under. The laptop's 2026-09 file also has a `feedback` condition (36 lines), which
is kept out of the fit. The 47 attrs and more-itertools tasks the cloud ran are a subset of the
Studio's 61, so eight fighters are complete on the same 47.

**Grader reliability.** The ledger itself carries no per-task gate or gold-check record. That
evidence is §2.1's mining gates, applied before a task exists (`agentbench/mine.py`), plus §5's
rule that unstable tests leave the baseline. Run-to-run noise is unmeasured because there are no
repeats. The closest thing is one config on two machines: aider qwen3.5 131k on the Studio and on
the laptop disagree on 9 of 47 tasks (5 Studio-only, 4 laptop-only). That is noise and hardware
together, and they can't be separated.

## 2. Does it fit now?

Rasch is fitted by penalized joint maximum likelihood. A Gaussian prior with an sd of 2 logits on
every parameter keeps perfect scores finite. Difficulty is centred at mean 0. Intervals are 95%
percentile bootstraps over tasks, with B = 1000 and seed 20261215. The reference fighter is the
laptop's aider qwen3.5 131k config.

**Fit A: the 47 shared tasks, the eight fighters complete on them.** 3 tasks were solved by
everyone and 0 by no one. The difficulty sd is 1.43 logits.

| Fighter | Solved | Power [95%] | Gap to laptop [95%] | Tasks for ±0.5 |
| --- | --- | --- | --- | --- |
| Opus 5.5 | 47/47 | ≥ +3.51 (one-sided) | not identified | — (ceiling) |
| Haiku 5.5 | 47/47 | ≥ +3.51 (one-sided) | not identified | — (ceiling) |
| Sonnet 5.5 | 43/47 | +2.88 [+1.99, +4.01] | +3.62 [+2.44, +5.03] | 196 |
| qwen3.5 131k, Claude Code, Studio | 34/47 | +1.32 [+0.64, +2.24] | +2.07 [+1.17, +3.13] | 100 |
| qwen3.6 35b-a3b, aider, Studio | 20/47 | −0.37 [−1.17, +0.46] | +0.37 [−0.50, +1.25] | 91 |
| qwen3.5 131k, aider, Studio | 18/47 | −0.62 [−1.44, +0.20] | +0.13 [−0.57, +0.90] | 94 |
| qwen3.5 131k, aider, laptop | 17/47 | −0.74 [−1.54, +0.07] | 0 | 96 |
| qwen3.5 default ctx, aider, Studio | 6/47 | −2.46 [−3.57, −1.57] | −1.72 [−2.73, −0.88] | 160 |

"Tasks for ±0.5" is the number of tasks of today's difficulty mix that this fighter needs for a
95% half-width of 0.5 logits, about ±12 points of solve rate near 50%. It comes from the Fisher
information per task at the fitted values.

**What's identifiable.** Every local fighter passes and fails enough tasks to be placed. Sonnet
is weakly placed: it has 4 failures. Its power moves from +2.12 to +3.70 as the prior's sd goes
from 1 to 4. Opus and Haiku are not identified, and their bound depends on the prior: ≥ +2.97 at
sd 1, ≥ +4.40 at sd 4. Their bootstrap intervals in the script's output are the prior's width,
not evidence, so the table above doesn't use them. Haiku's 4 tasks against Sonnet's 0 is
suggestive but not significant (exact McNemar p = 0.125). **2PL is out:** a discrimination per
task from 8 binary answers isn't estimable. Rasch is the model this ledger can carry.

**Fit C (every fighter, every task, 161 tasks)** adds the click, mahoraga and ops tasks only local
fighters ran. It agrees with Fit A within a few tenths: the laptop sits at −0.91 [−1.66, −0.18],
and qwen3.6 at −0.52 [−0.94, −0.09] on 152 tasks. Granite places at −4.11 with 0 of 18 solved,
another one-sided case. Those tasks narrow the local fighters and don't touch the cloud.

## 3. The hardware verdict: wrong answers, not the clock

| Run | Failed | Timed out | Wrong answer |
| --- | --- | --- | --- |
| laptop, clean 131k, 90 min | 30 | 2 | 28 |
| laptop-2026-10, 20 min (not a result) | 34 | 26 | 8 |
| laptop-2026-10, 90 min (not a result) | 12 | 2 | 10 |
| Studio, Claude Code driving qwen3.5, 90 min | 13 | 0 | 13 |
| cloud, all three tiers, 90 min | 4 | 0 | 4 |

The 90-minute budget does its job. Same config, same 47 tasks: the Studio solved 18 and the
laptop 17. The laptop's 2 timeouts were tasks the Studio failed too, without hitting its clock.
Hardware bought time (laptop median 28.2 minutes, Studio 4.2), not solves. Only at 20 minutes, and
before the request-timeout fix, did the clock dominate.

**Recommendation: hardware-matched fighters, with a timed-out flag as a sensitivity check.** The
machine is already part of the fighter, and §4 already scores a timeout as the config's own
outcome. A separate "timed-out" outcome can't be estimated from 2 events. A hardware term needs
the same arm on two or more machines, with repeats, and the ledger has one such pair without
repeats. Publish the main fit with timeout as fail, and also the `--censor-timeouts` fit (laptop
−0.69 against −0.74). If the two ever disagree beyond their intervals, the budget has become a
skill test.

## 4. What's missing, builder-sized

1. **A ceiling-breaking task set.** Opus and Haiku need tasks they fail, run beside the 47 as
   anchors. (Brief 1)
2. **Repeats.** Rep 1 and 2 on the 47, for at least the laptop config, Sonnet and Haiku, to measure
   noise and see whether a power gap survives it. (Brief 2)
3. **The fit as a verified claim, with fighter cards.** It needs a fighter registry (model, quant,
   digest, harness version, machine, release date, stated cutoff), `timed_out` and `limit_s` on
   every line, and power, speed and cost as separate card fields. (Brief 3)
4. **Release dates and a second generation** for "frontier as of <month>". Every cloud fighter is
   5.5. At least one earlier and one later generation are needed on the same anchor tasks.
5. **Studio 2026-10's budget.** Its lines have no limit and no timeout flag. Record from the run
   manifests what budget it ran under, through a re-export rather than a hand edit.
6. **The router (`~/Projects/mahoraga-router`)** is readable, but its `benchmarks/results` are
   prompt-routing experiments (paraphrase and memory-mode buckets), not graded commit tasks. They
   can't join this ladder. Its per-bucket labels could become task categories once a routing
   result is graded pass or fail on ledger tasks.

## 5. Re-rank of R1, R4, R5, R6, R7, R9 (audit-2026-12 §8)

1. **R6, price per solved task (S).** Cost becomes a stat on the fighter card, kept apart from
   power by construction, and it needs no new runs. Moves up.
2. **R1, the front door (S).** It still matters, but under the new framing it should ask "who would
   win" and give the honest answer: local placed, the cloud's top at the ceiling. It waits for
   Brief 3, so the number it shows is verified.
3. **R5, the one-page brief (M).** It becomes the fighter cards: power from the fit, with price and
   speed beside it. As a price-only piece it no longer leads. Its "Claude Code as the local driver"
   point is the ladder's biggest swing (§2) and belongs on page one.
4. **R7, outside runs (L).** Each outside repo is a separate block of tasks. It joins the ladder
   only if it also runs a shared anchor subset, so it needs that rule before recruiting. Moves down.
5. **R9, the rest of hygiene (S).** Neutral to the framing.
6. **R4, the split.** Done in this repo (it is the study, and the router pins it). Only the deploy
   step remains, and it has nothing to do with the ladder.

R8 (batch 2) isn't in the list, but it matters most to the fit. Briefs 1 and 2 are amendments to it.

## 6. Builder briefs

### Brief 1: break the ceiling

- **Goal:** a task set on which Opus 5.5 and Haiku 5.5 each fail at least 5 tasks, run by every
  fighter in Fit A beside the 47 shared tasks, so the top of the ladder gets a two-sided interval.
- **Ruled out:** loosening §2.1's 250-line cap or any gate without a new ADR and protocol version;
  picking tasks by a pilot run's outcome (select by rule, publish the SHA list first, per R8);
  dropping the 47.
- **Where to look:** `PROTOCOL.md` §2.1, §2.4 and §2.5 (levels), `mahoraga/agentbench/mine.py`, R8 in
  the audit, `docs/power_scale_fit.py`.
- **Verifier:** the SHA-list commit predates every result commit for those tasks.
  `python3 docs/power_scale_fit.py` shows no `perfect score` line for any cloud fighter.
  `mahoraga bench verify` passes.
- **Answer:** the task count, each cloud fighter's solved count, and the refitted table.

### Brief 2: repeats on the 47

- **Goal:** reps 1 and 2 on the 47 for the laptop config, Sonnet 5.5 and Haiku 5.5 (Opus too if
  the budget allows). The point is to measure per-task agreement between reps and to tell whether
  9 of 47 cross-machine disagreements is noise.
- **Ruled out:** letting repeats change the standing (§4: rep 0 decides it, and repeats are read
  through their own claims); new configs; the Studio unless Kaito has asked Adly.
- **Where to look:** `PROTOCOL.md` §4, `mahoraga/agentbench/stats.py`,
  `mahoraga/audit/claims.py` (`_one_per_task`), the OptiPlex factory.
- **Verifier:** the new ledger lines have `rep` 1 and 2 and pass `mahoraga bench verify`. A claim
  reports the rep-to-rep agreement rate with its Wilson interval.
- **Answer:** agreement per fighter, and whether Haiku ≥ Sonnet survives.

### Brief 3: power as a verified claim, with fighter cards

- **Goal:** `mahoraga/audit/power.py` ports this script's fit. A claim kind `power` is recomputed
  by `bench verify`. A fighter registry records model, quant, digest, harness and version,
  machine, release date and stated cutoff. Cards show power, speed (median minutes) and cost
  (R6) as separate fields.
- **Ruled out:** speed or cost inside power; new dependencies (stdlib only); printing a point
  estimate for a perfect or zero score (bound only); release dates without a vendor source.
- **Where to look:** `docs/power_scale_fit.py`, `mahoraga/audit/claims.py`, `mahoraga/verify.py`,
  `experiments/claims.json`, `mahoraga/audit/pricing.json` (its dated, sourced entries are the
  model for the registry).
- **Verifier:** unit tests on the fit's edges (a perfect score gives a bound, a disconnected fighter
  is refused, and the results match this script to 0.01). `mahoraga bench verify` passes with the
  new claims. `pytest -m "not slow"` passes.
- **Answer:** a merged PR and the fighter cards as JSON.
