# Current State — 2026-12-05

## 2026-12-05: the protocol, version 1, and a month's plan

Mahoraga sat untouched from 11-09 to 12-05. Kaito asked how it stands in the field and said
the method of comparison is the product. ADR `2026-12-05-machine-class-protocol.md` and
`PROTOCOL.md` (PR `docs/protocol-v1`) make the rules one versioned file: rows by machine
class (16, 32, 64 GB), a 90-minute budget, one nominated configuration frozen before the
tasks it is judged on, a middle column of open weights at full size (the first positive
control), levels by fix size (20 or fewer, 21 to 80, 81 to 250 lines), the models that
answered, batches cut by rule, and stricter conditions on a crossing.

Codex read the draft (run 20261205-171708-44884, 13 findings, all kept): grading runs
outside the sandbox, task clones are reused across attempts and arms, an arm's identity
misses most of its configuration, rebuilding a task deletes its attempts, and the 11-08
confirmation rule passed on a one-task batch. A scan of the OptiPlex clones found Opus's
dangling `git stash` from 11-05 in the more-itertools `842a2b1` clone Sonnet and Haiku used
on 11-08; no transcript ran a command that reaches it, so the published rows stand. The
harness work in `PROTOCOL.md`'s table comes before batch 2.

Facts from 12-05:
- **All 141 published cloud attempts were answered by their tier's pinned model alone**
  (read from the transcripts on the OptiPlex). PR `feat/served-model` records it from now
  on, refuses a cloud attempt answered by another model, and pins every Claude Code model
  role on the cloud arm.
- **The OptiPlex has mined 537 tasks**, 146 committed after June. Batch 2 is the 127 of
  those not in the 47 (tomlkit 58, click 31, werkzeug 30, attrs and more-itertools 8). The
  11-09 entry's per-repository list (click 59, more-itertools 63, …) sums to 243, so it gave
  each repository's total, not its tasks after June.
- **The site's build doesn't refuse an unconfirmed crossing**, though the 11-08 ADR says it
  does. `PROTOCOL.md` lists it as pending.

The month's plan is local (`docs/plans/2026-12-month.md`). Kaito's decisions: D1, the 16 GB
class runs on the laptop (a probe night, then 6 to 8 nights for batch 2); D2, a vendor
account for the middle column; D3, splitting the study into its own repository in week 4.

# Earlier — 2026-11-09

## 2026-11-09 (morning): the capability test and the same-agent row are live

**#104 (the capability test), #100 (the output cap) and #105 (the same-agent row) are merged**,
in that order, and the site is deployed with them (prod verify passed: four map rows, 36 log
entries). The laptop's checkout is on the merge and both launchd jobs were restarted.
Retargeting #105 from #104's branch to `main` didn't start CI, because CI doesn't run on a PR
edit, so the PR was closed and reopened to run it.

**The laptop's own same-agent run is skipped** (Kaito, 11-09). It would rerun the Studio's 47
on the same model file, and under aider the laptop and the Studio already agreed (17 and 18 of
47, p = 1.00), so it would measure the laptop's timeouts and add no tasks. Its one night stays
in the report as the 16 GB limit: 25, 90 and 26 minutes a cell.

**Next: grow the coding row.** The OptiPlex holds 243 mined tasks, 196 beyond the published 47
and 130 of them committed after June (click 59, more-itertools 63, tomlkit 48, attrs 43,
werkzeug 30, packaging 0). Each batch needs Claude Code + qwen3.5 on the local side and every
tier on the OptiPlex. **On hold (Kaito, 11-09):** where the local side runs is undecided. The
laptop runs it about 10 times slower than the Studio, and the 11-08 ADR keeps the OptiPlex from
driving the Studio. Mining goes on, and the row stays at 47 until he decides.

**Open:** the speech-to-text row, the cloud arm on click's tasks, and build-essential on the
OptiPlex.

## 2026-11-09 (night): the same agent on both sides

The Studio's same-agent run finished on 11-08 at 16:05 (#100's output cap for the last 16
cells). **Claude Code + qwen3.5 (the laptop's model file) resolved 34 of 47**, compared to
18 for aider on the same machine (p = 0.0001), so the agent accounts for much of the 30-0
(findings Era 42). Capability standings: Opus and Haiku lead by 28 points (behind), and
**Sonnet's lead of 19 (5 to 34) is open**, the first standing that isn't behind. PR
`docs/same-agent-studio` (stacked on #104) adds the ledger, 8 claims (41/41), report §4
"The same agent on both sides", a map row and a log entry. #104's site check flaked on
GitHub's latency (a 504 after 11 s), now stubbed in `verify.mjs`.

**Open:** ~~merge #104 and the stacked PR (#105), and #100 (the output cap; its Studio cells
are in this ledger)~~, all merged 11-09 morning, see above. ~~The laptop's own same-agent run
(it needs a plan that fits 16 GB: jetsam at 131k on the first night)~~: skipped, see above.

## 2026-11-08 (late): caught up is the gap on the same tasks

**#103 merged and deployed** (every cloud tier on the map). Kaito then asked for a planning
session on a capability test and accepted all six recommendations ("go on ur recs"). ADR
`2026-11-08-caught-up-by-capability.md` supersedes decision 2 of the map ADR:
- Caught up with a tier means the cloud's lead on the same tasks (its rate minus local's)
  stays under **10 points** across its 95% interval (Tango's paired score interval,
  `agentbench/stats.py:paired_difference`; standing in `audit/capability.py`). The four
  standings are behind, open, caught up and ahead.
- Claude Code on both sides, so a crossing belongs to the model. A crossing also needs the
  after-cutoff tasks not to read behind and a confirmation on freshly mined tasks. The site's
  build stops on a crossing until both exist.
- The break-even verdict moved to its own column ("At today's prices").
- Today every tier reads behind: 64 points against Opus (50 to 76), 55 against Sonnet (38 to
  69), 64 against Haiku (50 to 76). Sonnet against Opus reads open (8.5, 0.3 to 19.9), so 47
  tasks can't show parity. The coding row needs about 150 tasks.

**Next for the map:** merge #100, run Claude Code + qwen3.5 on the laptop on the 47, grow the
row toward 150 from the factory with every tier on each batch, then the speech-to-text row as
the positive control.

## 2026-11-08: the map, and every cloud tier on it

**The reframe shipped** (ADR `2026-11-08-the-map.md`). Mahoraga is a dated map of where local
AI has caught up with cloud AI, by capability. #95 (the general pass) and #102 (README leads
with the map, the app moves to `docs/app.md`, the site's Research page leads with the map) are
merged, and the site was deployed the same evening. #101 (split-host runs) is merged too.

**Every cloud tier is measured** (findings Era 41, report §4 "Every cloud tier"). On the 47
tasks, Haiku 5.5 resolved 47 at $0.01 a task, Sonnet 5.5 43 at $0.07, and Opus 5.5 47 at
$0.21. Local trails every tier, and the break-even line at what each tier spent is 95%, 98%
and 100%. Haiku tried `pip install` inside the sandbox, and the proxy refused all 218
connections.

**The factory** mines six repositories nightly on the OptiPlex. werkzeug's first mine hung on
its dev-server tests, and the re-mine with `-m "not dev_server"` kept 12 of 25 and queued
follow job e4840b. packaging kept 0 of 25 (every candidate failed gate B). tomlkit kept 24.

**Open:**
- ~~The same-agent run's last 11 more-itertools tasks on the Studio, on #100's output cap (#100
  not merged), then its commit-date split and a map row~~: done, and #100 and #105 merged 11-09.
- The cloud arm on click's tasks, for the 92-task row's cloud column.
- A positive control outside coding (speech to text graded by word error rate).
- ~~Whether the map's line should stay price-based~~: decided 11-08 late, see above.
- The repo split, as its own decision later.
- `sudo apt install -y build-essential` on the OptiPlex, so hnswlib builds and the full
  suite runs there.

## 2026-11-07 (night): Claude Code on qwen3.5, so the agent holds still

The 30-0 compares aider + qwen3.5 with Claude Code + Opus 5.5, so agent and model change
together. **#96 (`feat/claude-local-arm`)** adds `claude:<ollama model>[@ctx=N]`: Claude Code on
a local model through Ollama's Anthropic endpoint. It uses the cloud arm's CLI, flags, prompt,
empty home and sandbox, and only Ollama's port is open. It also fixes the macOS sandbox, which
refused the CLI's `/tmp/claude-<uid>`; `CLAUDE_CODE_TMPDIR` now points into the attempt's home.

Running tonight, both on 4ec7beb with Claude Code 2.1.318 (the cloud run's version):
- **Studio:** `claude:qwen3.5:laptop-dec52a4@ctx=131072` on the 47, blind, 90-min limit.
  - Script `~/.mahoraga-v2/night/2026-11-07-studio-claude.sh`, which logs power with macmon
    (`~/.local/bin`, no sudo).
  - Small model only, by Kaito's word (the electricity bill). The queue worker stays off, so
    its four qwen3.6-35B follow jobs stay parked.
  - First cell: attrs 5aa76a4 resolved in 2.6 min; aider had failed it on the laptop.
- **Laptop:** `claude:qwen3.5:latest@ctx=131072` on the same 47 in `agentbench-131k`.
  - Script `~/.mahoraga-v2/night/2026-11-07-claude-local.sh`: machine.json terms, nights until
    47/47, four at most.
- **OptiPlex:** the factory's first window, 01:00–06:00 (attrs, more-itertools and click,
  mine-only, gate runs 5).

## 2026-11-07 (later): the published tasks pass the gold check, and a general pass

**The screen is done.** All 47 published tasks came out the same under the gold check with
five gate runs (attrs 19 of 19, more-itertools 28 of 28, identical fail-to-pass and
pass-to-pass), so no published figure changes (findings Era 40, report §3, log entry
`2026-11-07-gold-check`). click was then mined for the first time (20 kept, 5 dropped) and
queued as a mine-only follow job beside attrs and more-itertools.

**Branch `docs/general-pass`** brings the docs and the site up to main:
- The README's worked example uses the paired 47-task run, and it describes the gold check,
  the cloud arm, bubblewrap and systemd, with the audit's own limitations and related work.
- The CLI reference's audit section is rewritten from `--help`, getting started opens with
  the audit (including the repository's test interpreter, which the old guide left out), and
  the docs index leads with the study.
- The privacy policy, the Engine page and DATAFLOW.md said the audit sends nothing and that
  macOS agents reach only Ollama, both untrue since the cloud arm. They now say what the
  cloud arm sends and when, that a macOS local agent can reach this machine and nothing past
  it, that a missing sandbox blocks the run, and that a `--fetch` job runs `git fetch`.
- The report gains §7, "What the numbers don't settle", which collects prices, control,
  privacy, hardware cost, what "resolved" means, the gap and prior art, each source checked
  at its primary page. The findings ledger gains Eras 37 to 40.
- `brain/research/2026-11-07-landscape.md` is the landscape behind §7.

Codex is out of quota until 2026-11-11, so a Claude review stood in (15 findings against
the code, all fixed or reworded).

Still open, Kaito's calls:
1. Merge the PR, then deploy the site (`cd site && npm run build && npx wrangler deploy`,
   then `BASE=https://kaitosoeno.com npm run verify`).
2. Whether the Research page gets dated context entries in its log for outside events that
   move a verdict input (a price change, a model retirement, a hardware price). The 10-29
   ADR keeps essays off that page, which is why the context went to report §7.
3. The next laptop night. Holding the agent fixed (Claude Code on qwen3.5 through Ollama)
   needs a local mode in the `claude` arm. MiMo-V2.6-Distill-Qwen-9B on 16 GB and
   Qwen3.8-27B on the Studio are the model candidates.

Found along the way, not fixed here: `--arm` help strings lose `[@ctx=N]` to Rich markup;
`tonight --arm claude:…` crashes with a KeyError instead of refusing, and the worker doesn't
check for cloud arms itself (the queue's refusal is the only guard); a target that is steady
alone but flaky in the full suite stays fail-to-pass in `mine.py`.

## 2026-11-07: the OptiPlex mines every night, and a task is gated on its real fix

Everything from 11-05 is closed: #87 to #92 and #72 to #76 are merged, and prod shows the
95% bar. The laptop's daemon and audit worker had been unloaded since 11-05 01:39 and were
bootstrapped again on 11-07.

**#93 (`feat/task-factory`)**, ADR `2026-11-07-gold-check-and-task-factory.md`, makes two changes:
- **Gold check and `--gate-runs K`.** p2p now has to pass with the real fix too, and a flaky
  test is never f2p or p2p.
- **The factory.** A `queue add --follow` with no `--arm` only mines, and `audit service`
  writes a systemd user unit on Linux.

**On the OptiPlex**, `mahoraga-audit-worker.service` runs from `.worktrees/factory`, pinned to
#93, with PYTHONPATH. It mines attrs and more-itertools at 01:00–06:00 with `--fetch
--gate-runs 5`. `night/2026-11-07-screen.sh` re-mines the published 47 under the new gates in
`~/.mahoraga-v2/screen-2026-11`, never in the real benches (backup in
`backup-2026-11-07`). It writes `night/2026-11-07-screen-report.txt`, then mines click for the
first time and queues it the same way.

**#94** adds `nightly.yml`, which runs the slow tests and the live page each day in GitHub
Actions. **ops#9** has the box's health check page on `mahoraga-*` units.

Merged the same day on Kaito's word: #93, #94 and ops#9. The laptop's main checkout was
pulled and both launchd jobs kickstarted, and the box's worker was reinstalled from main, so
its unit has no PYTHONPATH. The box's `.worktrees/factory` stays until the screen script,
which runs from it, finishes.

Kaito's calls, as of the evening:
- aider on Opus 5.5 with an API key: skipped.
- The cloud arm is not the focus. It runs once a month by hand with
  `~/.mahoraga-v2/night/monthly-cloud.sh SINCE` on the box, on tasks committed since SINCE
  (2026-10-01 for the first pass), and is never queued.
- Claude Code with Bash off: recommended against, since it measures a setup nobody runs. If
  model against harness is wanted, test it from the local side (Claude Code or opencode on
  qwen3.5, a laptop night).
- Sonnet 5.5 and Haiku 5.5: recommended against for now, since a cheaper tier only
  strengthens stay. Kaito: if they're needed, run all three tiers inside a monthly pass.

The box has no C++ compiler, so `hnswlib` can't build there and 35 routing tests fail on it
(CI is green). `sudo apt install build-essential` fixes that if the box should run the whole
suite.

## 2026-11-05 (afternoon): the cloud side is measured, and the verdict is priced by it

The OptiPlex ran the cloud arm (#88: Claude Code 2.1.318 on claude-opus-5-5, blind,
90-minute limit, on Kaito's Northeastern seat) over the laptop's 47 tasks from 12:21 to
13:14. It resolved **47 of 47 (92% to 100%)** with a median attempt of 38.5 s and
**$9.79 at list prices, $0.21 a task**. Paired with the laptop: 30 only cloud, 0 only
local, McNemar p = 2e-9. 19 tasks postdate Opus 5.5's June 2026 knowledge cutoff, and the
cloud solved all 19 (the laptop 3). Egress: 141 tunnels, all to api.anthropic.com, none
refused, no degraded attempts. Confound: Claude Code can run the tests through Bash under
blind and aider can't, so it compares agent+model against agent+model.

The tasks the laptop solves cost the cloud $0.15, against $0.24 for the ones it fails.
`audit verdict --cloud-arm` and the claims spec `"cloud": "versus"` price each task local
resolves at what the cloud spent on it. At that price the laptop's verdict is STAY,
decided, at -$77 a month, and local needs 95% to break even, up from 77%. The report's
short answer and §4 carry it (3 new claims, 26 verify). The local UI's Verdict page takes
a cloud arm ("Price a cloud task by", `cloud_arm` on the API), the site's log has two
entries on it in en and ja, and the hero's break-even line is now 95% at the measured
$0.15 (Kaito's call). The Engine calculator keeps the $0.75 worked example.

**Merged 2026-11-05:** #87, #88, #89 and #90 are on main at e003dc1, merged by the
personal-website session on Kaito's word. GitHub read #89's two merge bases as a conflict,
so main went into `feat/cloud-verdict` as edf741b first. Codex's review of that push found
two holes in the cloud pricing: a cloud arm on only some of local's tasks still priced the
verdict, and an unpriced cloud attempt on a task local never ran blocked it. #91
(`fix/cloud-covers-every-task`) refuses partial coverage in `cloud_from_benches` and
`claims.priced` (the API answers 409). CI is green and Codex found nothing in it.
Still open:
1. Kaito: merge #91, then run the site deploy (`cd site && npm run build && npx wrangler
   deploy`, then `BASE=https://kaitosoeno.com npm run verify`). The build from e003dc1
   passes verify. One deploy covers #86, #87, #89 and #90.
2. The main checkout `~/Projects/mahoraga` is still on `site/flat-ground` at 157fcd5,
   and launchd runs the daemon from it, so moving it to main is Kaito's call.

Next, recommended: the agent confound. Claude Code runs the tests through Bash under
blind and aider can't, so the 30-0 split is agent plus model. Holding the agent fixed
needs either aider on claude-opus-5-5 through the proxy (an API key, since the seat's
OAuth token is for Claude Code; about $10-$20 for 47 tasks on the OptiPlex), or Claude
Code on qwen3.5 through Ollama's Anthropic-compatible endpoint (a laptop night).

## 2026-11-05: the laptop's clean 131k run is in, and the report has no PENDING left

The clean run finished 2026-11-01 03:54 at 47/47 (journal `2026-11-05-clean-run.md`).
aider + qwen3.5 at 131k on the laptop resolved **17 of 47 (36%, 24% to 50%)**, against
the Studio's **18 of the same 47** with the same model file (discordant 4 vs 5, McNemar
p = 1.00), so the 8 vs 14 gap before #68 was the clocks. Verdict at $0.75 a task:
**STAY, decided**, net -$67 a month, local pays once a cloud task costs $4.43.

Branch `docs/report-131k` (worktree `.worktrees/clean-run`) carries the export, the two
claims (23 verify), the report's §3 to §5 and short answer (titled November 2026), the
hero's measured laptop row, two log entries and `HEADLINE` on the laptop's run. Not
deployed. Still open:
1. Kaito: review and merge the PR, then deploy (`cd site && npm run build && npx
   wrangler deploy`, then `BASE=https://kaitosoeno.com npm run verify`). Whether the
   report drops "Draft" is his call.
2. The cloud arm on the OptiPlex (Claude Code, same 47 tasks) is in progress on its own
   branch. It replaces the verdict's assumption that every cloud task succeeds.
3. Open PRs #72 to #76 (since 10-29), #82 and #86 still wait for review.

## 2026-10-29 (evening): the site is live, and the direction is a long-term study

The three-page site (#78) went live at kaitosoeno.com/mahoraga on 10-29, and the polish PR
(`feat/site-polish`) followed the same evening on Kaito's word, with Codex skipped because it
was down. The settings grid opens on its finding instead of switching itself from 9 to 28,
its section names the Studio and the 77% bar, the three pickers are one component with a
sliding thumb, and corners are concentric (`--mh-radius-floor`, BRAND.md). The direction is
ADR `2026-10-29-long-term-study.md`: Research publishes the study one finding at a time,
Engine is the judgment as a replication kit (routing stays last), Install is logistics, and
pooled results wait for five conditions. Kaito updates the personal-website portfolio row
himself.

## 2026-10-29: the landing page is the log, and the October report is on main

#48 (the October report, its PENDING blocks still open) merged as 87a6cb9 on Kaito's word.
The landing page was rebuilt on `feat/site-edition` as the audit's running log, with
exhibits made from its data (ADR `2026-10-29-landing-page-is-the-log.md`). It built and
passed the browser sweep on the morning of 10-29, after the laptop's run had ended for the
night. Kaito then asked for three pages, so the site is now Research, Engine and Install,
with a hero that can no longer overlap itself (ADR `2026-10-29-three-pages.md`).

Still open, in order:
1. The clean run reaches 47 of 47. Night 1 filled 10, so at that pace it needs a fifth night
   (Nov 2) past the script's four-night cap, which is Kaito's call. Then the laptop export, its claims, the
   report's PENDING blocks, a log entry, and `HEADLINE` moving to the laptop's row go in one
   follow-up PR.
2. ~~Deploy the page~~ done 10-29 (#78, then the polish PR). The Mahoraga row in
   personal-website `content/projects.ts` is Kaito's to flip.
3. The pip release plan (local, `docs/plans/2026-10-pip-release.md`) renames `backend` only
   after the edition's claims are written, as its own PR.

## Read this first — 2026-10-13: measurement comes first, publishing waits

Kaito moved publishing down the list on 2026-10-13: there is nothing to publish until the
audit runs unattended and its numbers can be trusted. #54 is merged, the Release dry run
and main CI are green, and the `pypi` environment exists, so the release is a few clicks
whenever it is wanted. The steps below are parked, not dropped.

The day showed why the order is right. Ornith-1.5:9b ran 102 attempts under aider on the
Studio and was recorded as 3 resolved and 99 no-edit, a score a reader would believe. It
was not the model failing. 47 of its replies were native `<tool_call>` markup, which aider
can't apply, and most of the rest spent the whole 8,192-token `num_predict` cap thinking
and never answered. The attempts are quarantined in `attempts-invalid-ornith-aider/` in
each Studio bench, and ornith has no agentbench result yet.

The first opencode attempt then found a worse hole: ornith ran `git show` on the solution
commit. Every task clone had its base committed on top of the answer in a `--shared` clone,
so `git log` showed the fix one commit back and every later commit was reachable. Aider
can't run shell commands, so the aider numbers reported so far stand. No opencode result was
ever reported, and the one attempt that saw the answer is quarantined in
`attempts-invalid-history-leak/`. PR #56 seals every clone and hides the source repo and the
bench root from the agent's sandbox. Both machines' benches were resealed on 2026-10-13 (152
clones on the Studio, 82 on the laptop), with every attempt kept.

### Priorities, in order

1. ~~An attempt that didn't measure the model is never scored.~~ PR #56: unreadable
   replies are degraded, an arm the agent keeps failing is dropped with a reason, and
   the report counts failures that hit the generation cap.
2. ~~A harness that tool-calling models can use.~~ opencode 1.18.33 is on the Studio,
   the laptop's binary byte for byte. Ornith under opencode is running from the queue
   (window 14:00–20:30, then the 131k run takes the machine at 21:00).
3. ~~Runs that schedule themselves.~~ PR #56: `audit queue add/ls/cancel/retry` and
   `audit worker`. Jobs pin model digests, wait for a window and a quiet shared Ollama,
   and always say why they wait or why they ended. The Studio worker runs from the
   `~/Projects/mahoraga-validity` worktree with `PYTHONPATH` pointed at it, so the old
   checkout's 131k night run keeps its code. Not yet a launchd agent on either machine.
4. ~~Don't pool across machines.~~ PR #56: `verdict` refuses evidence whose run
   manifests name two machines. The report's verdicts were each from one machine.

A confound for whoever reads the ornith numbers: under opencode, `blind` still lets the
model run the tests itself through its shell, which aider in `blind` can't. Ornith under
opencode compares to another model under opencode (qwen3.5 next), not to aider rows.
5. ~~New commits mined continuously.~~ PR #56: `queue add --follow --fetch` mines the
   remote's new commits each window, so each new model meets work that postdates it.
6. ~~Agentbench results in `claims.json` / `bench verify`.~~ PR #56 (merged 2026-10-13)
   adds `audit export` and the `agentbench` claim kind (rate, interval, verdict call, net,
   break-evens, with `tasks_of` for same-task comparisons). #48 carries
   `experiments/agentbench/{studio-2026-10,laptop-2026-09}.jsonl` and 11 claims, all
   passing. Recomputing caught one prose slip: the 17/56 vs 2/56 post-release split is
   the outside repos only (with Mahoraga's tasks it is 30/88 vs 8/88, still apart).
   The CI crash on `bench verify` ("Illegal instruction") was a cached `-march=native`
   hnswlib wheel, fixed in #55 (merged). #48 is green and waits on its PENDING sections.
   The Studio worker still runs from `~/Projects/mahoraga-validity` with PYTHONPATH; with
   #56 on main it can move to the main checkout between windows (`audit service install`).

The launch steps follow, parked.

## 2026-10-12: the launch is in review, nothing is published

Branch `feat/app-ui` holds the launch on top of main, and its PR is open against main. It
adds the audit HTTP API, `mahoraga` CLI names, the rebuilt app, `brand/`, the demo bench,
`docs/site/site.json`, packaging for PyPI (`mahoraga-audit`), Homebrew, Docker and GHCR,
`DATAFLOW.md`, a README that starts with the audit, and the landing page in `site/` for
kaitosoeno.com/mahoraga. The suite passes at 2,024 tests (`.venv/bin/python -m pytest -m
"not slow"`), and the site's Playwright sweep passes in both languages. Why it is shaped
this way: `brain/decisions/2026-10-12-launch-shape.md`. What happened:
`brain/journal/2026-10-12-launch-build.md`.

### Kaito's steps, in order

`packaging/README.md` has the exact clicks and commands for steps 2 to 6.

1. Review and merge the `feat/app-ui` PR and pockanoodles/personal-website#1. The
   personal-website PR turns the portfolio into an index, points Mahoraga's row at the
   landing page and retires the old case study page.
2. Confirm the PyPI name `mahoraga-audit`, since `mahoraga` belongs to an unrelated project
   (mahoraga-ai, mahoraga-cli and mahoraga-bench were the other candidates). A rename has
   to touch every file that `git grep mahoraga-audit` lists.
3. Run the Release workflow on main from the Actions tab (Run workflow). It builds the
   wheel, the sdist and the two-platform Docker image and publishes nothing, which matters
   because the image has never been built.
4. Add the PyPI trusted publisher and the `pypi` environment on GitHub.
5. Tag `v2.1.0` and watch the run, which publishes to PyPI, GitHub Releases and GHCR.
6. Make the GHCR package public, create `pockanoodles/homebrew-tap` with the formula, set
   `live: true` in `site/content/channels.ts` for each channel that works, and try each one
   from a clean shell.
7. Deploy kaitosoeno.com, then run `npx wrangler deploy` in `site/` (`site/README.md`),
   because the route needs the `kaitosoeno.com` zone on the same Cloudflare account as the
   personal site.
8. Pick a sponsor platform (GitHub Sponsors, Ko-fi or Liberapay) and set `SPONSOR_URL` in
   `site/content/channels.ts`, which adds the sponsor link to the page.

The personal site's menu has a small bug, left for later. Its button row is `h-11`, which
is 2.75rem on that site's fluid root, so it renders 33 to 35px tall instead of 44px.
Changing `h-11` and `bottom-11` to `h-[44px]` and `bottom-[44px]` in `components/menu.tsx`
fixes it, and Mahoraga's copy in `site/components/SiteMenu.tsx` already uses a true 44px.

### Known debt, not started

- The top-level package is named `backend` in site-packages, and renaming it to `mahoraga`
  is a large refactor.
- About 30 modules hard-code `~/.mahoraga-v2`, so a `MAHORAGA_HOME` override would replace
  the demo's scratch-HOME trick.
- A few legacy paths ignore `OLLAMA_BASE_URL`.
- The web-search and URL tools are unwired dead code, so they should be deleted.
- `evidence` and `summarise` compute the median attempt time differently (8.3 vs 8.4
  minutes on the probe).

## 2026-10-02: Mahoraga is a local-vs-cloud audit of your own code

**Direction:** `brain/decisions/2026-10-02-local-audit-product.md`. The product
question is *"is local coding AI worth it for my code, on my hardware, and what
would change that?"* It has two layers: a dated public report (*"Is local
coding AI worth it on a 16 GB Mac? — October 2026"*) and a tool that runs the
same measurement on the reader's own repo overnight. The architecture is one
pipeline, `TaskSource → Runner → Grader → Ledger → Verdict`.
- **v1 (wall Oct 15):** commit source, test-graded, 2–3 outside repos,
  verdict engine (stay / split / switch with sensitivity, API and subscription
  pricing).
- **v2 (→ mid-Nov):** Claude Code and Codex transcript replay, the grading
  ladder, and an opt-in same-vendor judge that counts only if κ ≥ 0.6 against
  hand labels.
- **Routing:** the cascade, bandit and MCP layer become the last stage,
  acting on the verdict. The bandit research line stays parked.

**Where things actually are (verified 2026-10-02):**
- **The three-week landing backlog is cleared (Phase 0, 10-02).** PRs #40,
  #41, #42 and #43 are merged. #44 was retargeted to main and synced with it.
  The agent-edit probe and agentbench are pushed as #45. #38 is closed.
- **The 09-11 consolidated HumanEval+ run (granite 4.1 / 4.2 / ornith) was
  never executed.** It is scheduled first in the new plan.
- **Agent-edit results** (PR #45):
  - qwen3.5: 5/18 blind and 5/18 with feedback on Mahoraga, 1/9 and 1/9 on
    ops
  - granite4.1-8b: 0/18 and 1/18; it can't produce search/replace edits
  - all 17 opencode attempts are void (wrong cwd), fixed by sandboxing in
    `fea67a4` and still to be rerun
  - real qwen3.5 speed is ~14.5 tok/s idle and 10–11 while the machine is in
    use
- **Claude Code transcript retention** was raised to 3650 days in
  `~/.claude/settings.json`. Before that, history was deleted on a rolling
  30-day basis (the oldest Mahoraga transcript is from 09-10).

**Built the same day (PR #47, merged):**
- grading tiers (`agentbench/grade.py`)
- per-run manifests (`agentbench/manifest.py`)
- task-weighted Wilson intervals with a nights-to-precision planner
  (`agentbench/stats.py`)
- the verdict engine (`audit/verdict.py`, `orch agentbench verdict`, with dated
  sourced prices in `audit/pricing.json`)
- `orch agentbench doctor`
- `MAHORAGA_AGENTS_YAML`
- the src-layout mining fix

Findings are in Eras 34–35. The first verdict is that triage time, not
electricity, sets the API break-even: ≥ 77% resolve is needed at $0.75 a cloud
task, against a measured 11% [2%–43%] on ops.

**Outside repos are mined** under `~/.mahoraga-v2/agentbench-repos/`:
more-itertools 28 tasks, click 26, attrs 19. That's about 100 tasks with
Mahoraga and ops.

**The report draft is PR #48** (draft). Its PENDING sections wait on runs.

**Tonight's run:** `~/.mahoraga-v2/night/2026-10-02.sh`. It parks the dogfood
daemon, runs the HumanEval+ 3-arm run on a clean env, then agentbench on
more-itertools until 08:00, then restores the daemon.

The execution plan is local-only: `docs/plans/2026-10-local-audit.md`.

## 2026-09-10: the meter read 0%, the tool was unplugged, and the thesis went longitudinal

**Four weeks dormant** (last commit and last organic decision both 2026-08-12).
`main` is now at `7583594` — **PR #39 merged after sitting green and mergeable
for 29 days**. Suite **1719 green** (`.venv/bin/python -m pytest -m "not slow"`,
62s).

**The funnel's first reading is 0.0%** — 170 delegable actions, 0 delegated, 44
sessions. **It is not what it looks like.** The MCP integration last worked
2026-08-11 21:33; the hook started recording 2026-08-12 05:52. *The meter has
never once observed a working tool.* Root cause: `~/.claude.json` registered
`command: "python"` and no bare `python` exists on this machine. Fixed — both
entries (`Projects/Mahoraga` and `Projects/ops` scopes) now pin
`/Users/kaitosoeno/Projects/Mahoraga/.venv/bin/python`. **The Aug 12 → Sep 10
delegation window is void as evidence; the clock restarts 2026-09-10.**

**Two corrections to what the ledger says.** (1) **A1 semantic routing is
already built** — `MEMORY_MODE_SEMANTIC` is the shipped default
(`bandit_router.py:62-66`), embeddings/dual-HNSW/`orch memory` CLI/per-bucket
bandits all landed — and already evaluated at **+0.35 reward, ~0.25σ**. It was
named "the next lever, never started" four times; that is wrong. (2) **The
README opens with the bandit claim `docs/RESULTS.md:113` explicitly refutes.**

**Direction changed — read `brain/decisions/2026-09-10-longitudinal-thesis.md`.**
The headline question is now *"does local-first routing still pay as the
frontier moves?"* — re-measure August's cascade result against current local
models and current frontier pricing, same bank, same method, and publish the
**trend**. The bandit research line is **parked** (architecture, honestly
labelled — not deleted). Deliverable is a break-even decision framework, not
another benchmark. Publish the answer even if unfavourable.

**Delegable work is narrower and more spread out than assumed.** `edit-in-place`
is literally `tool == "Edit"` (80.5% of actions); candidates are 100% `Write`,
median 86 lines. Work spans **nine repos across 44 sessions with Mahoraga at 2%
of rows** — cross-repo is required, not optional.

**Uncommitted in the tree:** the resource meter (`orch metrics resource` —
CPU/thermal, log-only; `routing/resource_sampler.py`, `routing/resource_report.py`,
`tests/orchestrator_v2/test_resource_report.py` + modified `metrics.py`/`app.py`).
Feature-complete, 13 tests green, in no journal entry. Gaps: `sampler_loop`
untested, `_thermal_level` parsing untested, `resource_report.py:108` uses a
brittle `"￿"` sentinel.

Execution plan for the next five weeks is local-only at `docs/plans/` (build
plans are not committed — see `~/CLAUDE.md` Code Standards).

## 2026-08-12: the funnel has a meter, and the repro has no subscription footnote

**`orch metrics funnel` measures the denominator.** A PostToolUse hook
(`scripts/claude_code_funnel_hook.py`) records one line per code-producing
action — delegations AND inline writes — to `~/.mahoraga-v2/funnel.jsonl`.
Before this, every measurement started at `run_task`, so 15 delegated tasks
could be 15-of-15 or 15-of-200 and nothing distinguished them; "improve
delegation" was unfalsifiable (the Era-20 bandit trap one level up).

**The rate is a LOWER bound and says so in its own output.** A hook cannot see
whether a file needed conversation context, so the denominator counts everything
*shaped* like delegable work. That direction is deliberate: the number's job is
to argue the tool is underused, so an over-stated rate would retire a live
problem. Exclusions carry reasons (`edit-in-place`, `non-code-file`,
`below-round-trip-threshold`, `oversized-for-local-arm`) so the definition is
arguable, not asserted.

**Two plan corrections found while building** (both would have been fidelity
bugs): (1) the router's `_classify_bucket` does NOT fit — it takes a *prompt*,
the hook has the *output*, and keyword-classifying generated code matches "code"
trivially; replaced with action shape. (2) the numerator must NOT come from the
decisions DB — the DB has all organic traffic, the hook only Claude Code
sessions, so the ratio's halves would describe different populations. Both
halves come from the one log.

Recorder is stdlib-only (~20ms vs ~500ms to load the Typer CLI; pinned by a
test), logs no file contents, exits 0 on any input. PostToolUse not Pre, so a
rejected edit can't inflate the denominator.

**`~/.claude/scripts/mahoraga-routing.sh` rewritten** — it advertised OpenCode,
Goose, Gemini CLI, all `enabled: false`. Now disqualifier-based, not
category-based: delegation is the default for code-shaped work and the burden is
on NOT delegating (a judgment-call framing loses to "I'll just do it").

**API-key escalation arm SHIPPED — the subscription footnote is gone.**
`orch bench repro --cloud-arm claude` (or `MAHORAGA_ESCALATE_TO=claude`) runs
the same model over ANTHROPIC_API_KEY. The arm choice is an AUTH decision only:
both workers name the same model and share `workers.base._build_prompt`, pinned
by a test, so routed pass@1 stays comparable — the always-cloud *dollar* column
does not. `CloudArmUnavailable` carries the fix in its message (the serving
cascade degrades silently, so that message is the only trace).

Suite 1706 green.

## Read this first — 2026-08-12: published numbers are bound to their artifacts

**`orch bench verify` recomputes every headline figure from the committed
per-case JSONL and requires it to round to exactly the printed value.** No
models, network, API key, or GPU — milliseconds on a fresh clone, and it runs in
CI, so a README number cannot drift from its data. Claims are declared in
`experiments/claims.json` (artifact + value + decimal place + where quoted), so
publishing a number is a reviewable manifest edit. Missing artifact or
uncomputable metric FAILS, never skips. Full method + limits: `docs/RESULTS.md`.

**The split worth remembering:** `bench repro` = "is the data real on my
hardware" (~3.5 h). `bench verify` = "does the README match the data" (~10 ms).
Only the second is something a skeptical reader actually runs.

**The headline is a replication, not a single measurement.**
`experiments/repro_2026-08-04.jsonl` — an independent full-bank run that had
never been committed — gives **routed pass@1 0.921, identical to the 08-03 run**,
despite a different judge config and the local arm's own pass@1 moving
0.805 → 0.774 (decoding is not seed-pinned). The cascade absorbed the variance.

**Unflattering result now published:** the code judge bought **+9.6pts
fail-recall for +$6.27/1k and ZERO pass@1** on this bank — extra recall spent
escalating answers that would have passed. Settles `thorough` as opt-in-only.

**Trap fixed:** `experiments/` was ignored as a *directory* while its contents
were tracked via an old `git add -f`. Git does not descend into an excluded
directory, so negations were inert and new evidence silently failed to commit
(as `repro_2026-08-04.jsonl` had). Now `experiments/*` + explicit negations.

Suite 1670 green.

## Read this first — 2026-08-11: the cascade is LIVE on /api/task

**The Era-19 cascade stopped being a bench command.** `routing/cascade.py` +
a ~30-line wire in `/api/task`: the judge verdict the reward path has computed
since Era 23 now also *routes* — a reject re-runs the prompt on an escalation
arm and serves that answer instead of the known-bad local one. Reaches the MCP
bridge for free (`run_task` passes the body through). 23 tests; suite 1605 green.

**The finding that made it small:** `route_one` was never portable (it needs the
bank's hidden tests). The gate was already running in production and its verdict
was being thrown away after the reward used it.

**Two invariants, both test-pinned:** (1) the escalation arm lives OUTSIDE the
bandit's action space — enabling it in agents.yaml would let an unexplored arm
inflate its own UCB and spend money exploring; (2) escalation never
re-attributes — the bandit still observes the local arm's output, and escalation
spend hits the cost ledger but not `TaskOutcome.cost_usd` (else a rejected arm
is penalized twice for one rejection).

**Live confirmation (real `orch serve`, both branches):** `median_of_two_sorted`
→ judge reject → escalated to claude-cli ($0.041), caller got the correct
answer; decision log recorded granite `correctness=0.0`, `reward=0.462` vs
0.71–0.81 on the two accepted rows. Bandit learned the failure, user got the fix.

**TWO escalation triggers** (the second added after live traffic exposed the
hole): the **exec gate** failing to run the output — the harder, deterministic
signal, and the one the judge never sees because the gate flips the task to
failed before the `if success` judge guard — and the **judge** rejecting on a
read. Before the exec trigger, granite's non-compiling code (2 of 6 live tasks)
was the one class that never escalated.

**Config:** `MAHORAGA_CASCADE=off` disables · `MAHORAGA_ESCALATE_TO` (default
`claude-cli`) · `MAHORAGA_ESCALATE_MAX_PER_DAY` (default 25, refund-on-failure).
Code-like buckets only.

**The code-judge is NOT the serving default — it is a per-task opt-in.** Two
findings killed it as a global: (1) `extract_entrypoint` required a literal
`def` in the *prompt*, which HumanEval prompts have and real requests never do,
so the 0.784 recall **did not transfer to organic traffic at all** (fixed with a
prose `name(...)` fallback, strictly conditional so bank behaviour is
unchanged); (2) once engaged it costs **~265s/task** on 16 GB — K sequential
reference generations plus granite↔qwen3.5 swap thrash. Reading judge is +4–9s.
Request the tool per task with `thorough: true` on `/api/task` or MCP
`run_task`. Live latency now 9–18s per code task including escalation.

**The daemon finally has a config surface.** The plist had NO
`EnvironmentVariables` block, so under launchd every MAHORAGA_* knob was pinned
to its code default and `claude` was unresolvable (escalation degraded
silently). `orch service install` now bakes in PATH + `~/.mahoraga-v2/service.env`.
Two traps found there: `launchctl load` prints failure and **exits 0** (install
reported success while nothing ran), and the label was stuck in launchd's
persistent *disabled* database — `_load_job` clears it and verifies via `list`.

**Ops lesson:** every new path to a paid arm needs its own test-suite guard. The
exec-gate trigger made the suite spawn real `claude` calls (60s → 438s, two cost
tests failing) because `_no_live_reward_judge` guarded the judge, not the
cascade. `conftest.py` now has `_no_live_escalation`.

**Dogfooding is now instrumented — `orch metrics usage`.** Kaito's call: he is
the user, N=1, tracked honestly. Escalations are recorded on the decision row
(`escalated_to`/`escalation_cost`/`escalation_reason`, threaded via
`TaskOutcome`) — before this they were uncomputable, since the cost ledger had
no join back to the task. `routing/usage_report.py` reports local share,
escalation rate by trigger, judge verdicts, and spend over a date window, bench
rows excluded.

**The counterfactual is MEASURED, not tabled** — the escalation arm's own
per-task cost on this machine in this window, not a rate table (which
`bench report cost` uses and calls a floor). No priced escalation in the window
→ reports "unknown" rather than guessing. It is a *substitution* baseline (what
these tasks would have cost on the escalation arm), NOT interactive-session
spend. First reading 2026-08-11: 15 tasks, 93.3% local, 1 escalation @ $0.0403.

**Resume framing (settled):** two independent claims — the HumanEval+ benchmark
(reproducible by a stranger) and the dogfooding record (lived). Never a
production/users claim; there is one user by design.

**Next:** accumulate real usage (the funnel — getting work to actually reach
`run_task` — is now the binding constraint, not the cascade). Then A1 semantic
routing. Detail: `brain/journal/2026-08-11-cascade-serving-path.md`.

## Read this first — 2026-08-05 (earlier): the code-judge live confirmation RAN — guard resolved

**The Era-22 do-not-cite guard is resolved: the 0.939 replay package is dead;
the tool's claims are confirmed.** Fresh `bench repro --code-judge` (attempt
#2, after PR #33): judge fail-recall **29/37 = 0.784 vs 0.781 projected** —
reproduces off calibration data. Recall-only economics held perfectly live:
0/11 over-escalations lost quality, 8/8 catches genuine. Same-run paired
decomposition: base judge alone recall 0.568 / routed 0.884 @ $10.43/1k →
with tool **0.784 / 0.921 @ $14.74/1k (+3.7 pts for +$4.31/1k)**. The package
numbers (0.939/96.2%/72.1%) did NOT reproduce because run variance elsewhere
dominates: granite 0.805→0.774, base-judge recall 0.688→0.568. This run:
cloud 0.970 @ $37.69/1k, routed 0.921 @ $14.74 = 94.9% retention, 60.9% cut.

**Citable now:** Era-19 P0 headline UNCHANGED (0.921 @ $8.47/1k, 76.5% cut,
94.4% of cloud). Addable, confirmed fresh: recall 0.69→0.78 via generated
executed tests; +3.7 pts same-run; retention 94–95% across both fresh runs;
verification never costs quality. NEVER cite replay projections as headlines
— cite runs or cross-run ranges (local arm alone wobbles ±3 pts).

Key structural findings (Era 24 + `brain/journal/2026-08-05-code-judge-live-confirmation.md`):
the reading judge is the high-variance component (0.688→0.568 across runs),
the execution layer is the stable one (0.781→0.784); min_disagree is
exhausted as a precision lever. Running overnight: K=5 case-coverage sweep
(own cache file `judge_gate_cache_k5.json`). Next after that: A1 semantic
routing — the top open lever (Era 23 exonerated the reward, Era 24 caps
judge-recall gains at 16 GB).

## Read this first — 2026-08-05 (earlier): reward fidelity SHIPPED — the reward is fixed, and that exonerates it

**Era 20's prescription, built and validated (PRs #34 + #35, both merged).**
The judge verdict is now the correctness coefficient on the reward's success
term (`TaskOutcome.correctness`, `w_s * c`); exec gate stays the hard floor;
`None` ≡ legacy bit-for-bit; flags `MAHORAGA_REWARD_JUDGE=off|on|code` (default
on) + `MAHORAGA_REWARD_JUDGE_MODEL`. Decision log gains
correctness/judge_cost/judge_detail; the OLS w_s regressor is finally
identifiable. Offline validation: `orch bench report reward-judge` (zero
inference — recorded P1 cross + real RewardCalculator + fresh LinUCB × 20
orderings).

**Result:** the reward now measures correctness (reward↔pass r 0.119 → 0.98+;
the 50-bank arm reward leader flips from the faster arm to the *better* arm)
— but it does NOT convert into a pass@1 win: oracle-reward LinUCB 0.767 vs
round-robin 0.771. Arm-level gaps (0.004–0.024 reward) are below cold-start
LinUCB's resolution at 50–164 pulls; judge noise transmits only ~0.57–0.64 of
them. **The Era-20 null now has a clean interpretation: not a broken ruler —
the arms aren't separable as arms. The +11.6-pt win is per-prompt → semantic
routing (A1) is the remaining lever, reward ruled out as confounder.** Still
no honest "bandit beats X" resume number; the honest sentence is "reward
measures execution-verified correctness." Detail: findings Era 23 +
`brain/journal/2026-08-05-reward-fidelity.md`.

Also fixed: latent NameError in `code_judge_cmd` fresh checks (masked by warm
cache in Era 22 — would have crashed any new-cache sweep); OverflowError on
factorial-class ints in `code_judge.values_equal` + crash-net + per-case
flush in live-route (PR #33; killed live confirmation attempt #1 at 83/164).
Ops lesson: `nohup` does not survive lid-close sleep — long benches need
`caffeinate -i -w <PID>` + AC power + lid open.

**Next:** (1) live confirmation run attempt #2 (running overnight 2026-08-05)
→ headline decision; (2) K=5 case-coverage sweep (`--gen-samples 5`, needs its
own `--cache` file — the cache key ignores K); (3) A1 semantic routing.

## Read this first — 2026-08-04 (earlier): the code-mode tool-judge — recall 0.688 → 0.781

**Era 19's queued lever is built and measured.** `routing/code_judge.py`: the
judge writes K=3 reference implementations + test inputs from the prompt alone
(never sees candidate or hidden tests), everything executes in the sandbox,
expected output = executed reference consensus, deterministic compare,
recall-only (structurally can only reject/abstain). Replayed offline over the
recorded P0 run — exact counterfactual, free, because the P0 run recorded every
cloud baseline.

**Result (164 HumanEval+, k=3, min_disagree=2):** fail-recall **22/32 → 25/32**,
wrong answers served **10 → 7**, over-escalations 15 → 19 (all added ones on
cloud-pass rows: money, not quality), **routed 0.921 → 0.939 @ $10.04/1k** vs
cloud 0.976 @ $35.97 — **96.2% of cloud quality at a 72.1% cost cut** (was
94.4% / 76.5%). Detail: findings Era 22 + `brain/journal/2026-08-04-code-judge.md`.

**Two structural findings:** (1) tool-judge recall is bounded by the judge
model's own solve rate (qwen3.5 solves 5/10 of the misses; catches only came
from the solvable side) — stronger reference-writer = the ≥32 GB lever;
(2) one disagreeing generated input is noise, two are signal
(`MIN_DISAGREEMENTS=2` dropped 6/9 false alarms incl. the only quality-losing
one, kept all 3 catches) — threshold chosen post-hoc, needs live confirmation.

**DO NOT cite 0.939 as the headline yet** — it's a counterfactual replay on the
run the threshold was calibrated on. The honest sequence: run
`orch bench repro --code-judge` (fresh ~5 h live run) and cite THAT number.
Until then the citable headline stays Era 19's (0.921 / 76.5% / recall 0.688).

**Shipped (branch `feat/code-judge`, PR pending):** `routing/code_judge.py`,
`orch bench report code-judge` (offline replay, `::code` cache slot, free
`--min-disagree` sweeps), `--code-judge` on `bench live-route` + `bench repro`,
`RoutedCase.judge_detail`. 33 tests.

**Next:** (1) live confirmation run → new README/resume headline; (2) reward-
fidelity fix (judge verdict as bandit success term, Era 20) — now fed by a
better judge; (3) case-generation coverage (K=5, boundary sweeps) as the cheap
recall lever at 16 GB.

## Read this first — 2026-08-03 (earlier): P1 — the routing A/B (bandit vs baselines)

**The "learns" claim got its experiment and the answer is a diagnosed null.**
Per bank: force-explore cross (round-robin/statics/per-prompt oracle derived
exactly) + cold-start LinUCB through the real `/api/task` path, isolated scratch
`HOME` per policy, execution-verified pass@1 only. **Bandit never beat
round-robin** (HumanEval+: 0.744 vs 0.771, statics 0.768/0.774, oracle 0.890;
50-bank: 0.920 vs 0.940, statics 0.960/0.920, oracle 0.980). Coin-flip (42%) on
arm-discriminating prompts; no learning curve.

**Why (from the decisions DB, the actual finding):** the reward's success term
= execution-gate "ran without crashing" → saturated at 1.000/0.987 while true
pass@1 was 0.774/0.768 → only latency had gradient → the bandit correctly
chased the faster arm (granite) on both banks, even where it was the worse arm.
**Reward saturation, not learner failure — Era 10 one level up.** Also: Phase-4
arm ranking flipped in 8 days (granite 0.900>qwen 0.818 → qwen 0.960>granite
0.920, same bank) — static assignment rots; online routing needs a
correctness-faithful reward (the judge is exactly that signal). And the oracle
gap (+11.6 pts over best static, arms complementary 19/20) is the quantified
motivation for semantic routing. Detail: findings Era 20 +
`brain/journal/2026-08-03-p1-bandit-ab.md`.

**Resume consequence:** learning line stays architectural (no honest
bandit-beats-X number); the cascade (Era 19) + eval harness carry the numbers.
**Next:** P3 one-command repro + CI badge; then reward-fidelity fix (judge
verdict as success term) and re-run this A/B with the now-standing protocol.

## Read this first — 2026-08-03 (earlier): P0 — the cascade on HumanEval+ (164 external tasks)

**The resume-push bench: the identical live cascade re-run on an external
benchmark, killing the "self-authored 50 tasks" vulnerability.** HumanEval+
(EvalPlus v0.1.10, all 164 problems) converted offline into the verifiable-bank
schema (`experiments/build_humaneval_bank.py` — contract-filtered inputs, oracle
outputs from the canonical solution, atol-aware compare, references verified
through the real `run_case` path; bank + refs + tests in 93d05f7 on
`feat/humaneval-bench`). Full detail:
`brain/journal/2026-08-03-humaneval-plus-cascade.md` + findings Era 19.

**Result (LIVE, n=164, ~3.4 h wall):** always-cloud (claude-cli/sonnet) **0.976**
@ $35.97/1k · always-local (granite) **0.805** @ $0 · **routed cascade 0.921 @
$8.47/1k — 76.5% cost cut, 94.4% of cloud quality, +11.6 pts over local-only.**
Judge (qwen3.5, prompt+output only): accuracy 0.848, **fail-recall 0.688**
(22/32; 5c's 6/6 did NOT generalize), 10 wrong answers served, 15
over-escalations, 37 escalations (22.6%). Tier-monotone; cloud itself lost 4
baseline tasks + 3 of 37 escalations — not a 1.000 oracle here.

**The Era-18 lesson reappeared in code form:** judgment-by-reading saturates
exactly where failures get subtle (plausible, compiling, subtly-wrong granite
code). Next lever on recall: a **code-mode tool-judge** — the judge generates
its *own* tests (never sees the bank's hidden ones) and executes the candidate
in the `execution_gate` sandbox; each converted miss is fp→escalation, money not
quality. Queued behind P1.

**Headline (resume/README, cite this not 5c):** cut LLM inference cost 76%
retaining 94% of cloud pass@1 on HumanEval+ (164), execution-verified, $8.47 vs
$35.97 per 1k tasks.

**Now running / next:** P1 bandit-vs-baselines A/B on the 164 bank (isolated
`HOME` per policy, pass@1 the only cross-policy metric, winnability precheck
from the Phase-4 cross first), then P3 one-command repro + CI badge.

## Read this first — 2026-07-27 (later): Phase 5d — the TOOL-augmented judge

**Era 17 said the quantity/omission blind spot is structural (no ensemble closes
it) → build a tool. Done.** `routing/tool_judge.py` — a compute-check: the judge
model emits a self-contained Python solver, it runs in the `execution_gate`
sandbox, and the executed number is checked against the candidate. Override is
**recall-only** (accept→reject only; never softens a reject; abstains otherwise)
to protect ref-accept. Full detail: `brain/journal/2026-07-27-phase5d-tool-judge.md`
+ findings Era 18.

**Result (v3, full 30-row bank, `orch bench report judge-bank --tool`, local/free):**
accuracy 0.867 → **0.900**, mutant-catch 0.733 → **0.800**, wrong-quantity 1/5 →
**2/5**, **ref-accept 1.000** this run. Caught the *computable* errors the plain
judge AND the granite ensemble missed (two-red-marbles: 4/8 not 4/7; pipes-tank:
dropped the drain); the 3 *factual-lookup* quantities correctly still escalate.

**The build took 3 live iterations — the lesson:** the bottleneck walked down the
chain. v1 (LLM "do they agree?" call) broke ref-accept (pedantic: rejected exact
0.357 for "lacks precision"); v2 (LLM "extract the number") broke on the same row
(misread 0.357→0.3); **v3 removed the LLM from BOTH sides** — solver
**self-consistency** (≥2 of 5 runs agree, else abstain) + deterministic **last-K**
number compare (an intermediate "3/12" spuriously contains a final "3", so
all-number membership under-catches). Every LLM in the compare gap reintroduced
the judgment noise the tool exists to remove.

**Caveat + reframe:** the focused run showed the solver can be *consistently
wrong* (pipes-tank → −12 passed consensus, false-rejecting a correct ref) —
self-consistency stops *random* flakiness, not a *systematically* buggy 8B solver.
**Reframe (5c economics):** in the live gate a false-reject is an **over-escalation
(money, zero quality loss)**, not a wrong answer served — so the tool nets +2 real
catches for a rare needless escalation, a win. **Solver correctness is the limiter,
not the compare design.**

**Shipped:** `routing/tool_judge.py`, `judge_gate.run_text()` (factored,
behavior-preserving), `orch bench report judge-bank --tool` (opt-in,
local-egress-only, own cache slot). 16 tests; suite **1481 green**. (Since merged
to `main` via PR #27, 2026-08-01.)

**Next:** (1) corroborate the solver before overriding (2nd framing / stronger
model) OR make disagreement an escalate-signal not a hard reject; (2) a live
non-verifiable cascade (5c-style) with the tool-judge as gate; (3) the omission
blind spot (subtle-omission still 0.5) → a coverage/checklist tool; (4) productize
`route_one` into `executor.py`.

## Read this first — 2026-07-27 (earlier): Phase 5d deconfound — a SECOND local judge

**Broke the single-judge confound in Era 15.** That profile ("catches stated
falsehoods, blind to quantity/omission, never false-rejects") came from one judge
(qwen3.5) — couldn't tell if it described the *task* or the *model*. Re-judged the
identical 30-row bank with `granite4.1:8b` (IBM lineage, distinct from Qwen, on
disk, free) — pure `--judge-model` swap, no code change, ~5 min, $0. Full detail:
`brain/journal/2026-07-27-phase5d-second-judge.md` + findings Era 16.

granite: **accuracy 0.750, ref-accept 1.000, mutant-catch 0.500** vs qwen3.5's
0.867 / 1.000 / 0.733. **The deconfound split Era 15 in two:**
- **Structural (reproduced across families):** `ref-accept = 1.000` on both →
  both **under-escalate** on prose; **quantity blindness = 1/5 on both, exact.**
  → the **tool-augmented judge** (calc/coverage) for quantity/completeness is now
  *confirmed necessary*, not optional.
- **Model-specific (diverged):** Era-15's "stated falsehoods 17/17" is a
  **qwen3.5 property** — granite catches only ~9/16 there and is the weaker judge
  overall (0.50 vs 0.73). → "trust the local judge for falsehoods" must name its
  judge; **qwen3.5 stays the best single local judge, granite is not a swap-in.**
- **Open — ensemble:** granite is weaker overall, but if its catches cover any of
  qwen3.5's *misses*, a "both-accept-else-escalate" gate could raise recall. Needs
  a case-level overlap join (not done). Caveat: n=30, per-defect cells 1–5, so
  divergence is directional; the two exact matches are the strong evidence.

**Ensemble join DONE (Era 17, 2026-07-27):** ran the overlap. **Answer: no
ensemble.** Union "both-accept-else-escalate" = 0.767 catch vs qwen3.5 alone 0.733
(ref-accept stays 1.0 → free but pointless). granite covers exactly **1** qwen3.5
miss; qwen3.5 covers **8** granite misses — granite is ≈ a strict subset (14/15).
**qwen3.5 is *the* sole local judge.** The 7 mutants neither family catches = 4
quantity + 2 omission + 1 reasoning → the quantity/omission blind spot is
**structural across families**, so the **tool-augmented judge is the only remaining
lever** (calc for quantity, coverage-check for omission), now proven not asserted.
Detail: findings Era 17 + `brain/journal/2026-07-27-phase5d-ensemble-overlap.md`.

**Next:** (1) **tool-augmented judge** — the confirmed next build (calculator +
coverage/checklist check; re-measure the 4 quantity + 2 omission residuals);
(2) bigger non-verifiable bank to firm exact rates (n=30); (3) live non-verifiable
cascade (5c-style); (4) productize `route_one` into `executor.py`.

## Read this first — 2026-07-26 (latest): Phase 5d — the judge with NO oracle

**The judge's real proving ground: non-verifiable tasks.** 5a–5c all lived on code, where hidden tests are the oracle. 5d asks whether a free local judge holds where there's none (explain/factual/reason/summarize/instruct). Built a 30-row bank (6/bucket, tier-skew 5/10/15) with ground truth **by construction** — each row a hand-authored correct `reference` + a subtly-flawed `mutant` (one labeled defect, 14 types), mutant length-matched to the reference so the judge can't win on length. Labels hardened by subagent-draft → my curation → an independent **adversarial blind audit** (agreed 29/30; the 1 borderline rewritten). Full detail: `brain/journal/2026-07-26-phase5d-nonverifiable-judge.md` + findings Era 15.

- Free local qwen3.5 judge: **accuracy 0.867, ref-accept 1.000, mutant-catch 0.733.**
- **The finding — catch rate splits by error kind:** errors of **commission** (states a falsehood / contradicts source) = **17/17 caught (1.00)**; **quantity** (wrong number) = 1/5; **omission/partial** (drops a required part) = 0/3; flawed-reasoning 3/4.
- **Never falsely rejects a correct answer** (ref-accept 1.0) → as a gate it **under**-escalates (opposite of 5c's over-escalating code judge; qwen3.5 is permissive on prose).
- **Routing implication:** trust a local judge to gate stated-falsehood failures; for quantity- or completeness-critical tasks, escalate by default or add a tool (calculator / retrieval / coverage check).

**Shipped (branch `feat/nonverifiable-bank`, PR pending):** `experiments/prompts_nonverifiable.jsonl` (+`_refs`, force-added past the `experiments/` gitignore), `routing/nonverifiable_bank.py` (loader + pure `score()`), `judge_gate.GENERAL_RUBRIC` + `rubric=` param (code rubric stays default), `orch bench report judge-bank` (`--judge-egress local`, free). 10 tests (CI guard + scorer); suite 1465 green.

**Next:** bigger bank + a 2nd local model to tighten the exact rates; a live non-verifiable cascade (5c-style) on the accepted discrimination profile; a tool-augmented judge to attack the quantity blind spot.

## Read this first — 2026-07-26 (earlier): Phase 5c — the cascade run LIVE

**Thesis A proven end-to-end on fresh inference.** 5a/5b were replays of the
run-19 matrix; 5c runs the whole cascade live via `orch bench live-route`: each
gold prompt goes granite → free local qwen3.5 judge → `claude-cli` on a fail
verdict, every served answer graded against hidden tests, nothing read from disk.
Full detail: `brain/journal/2026-07-26-phase5c-live-route.md` + findings Era 14.

- **routed granite→judge→cloud = 1.000 pass@1 (50/50) at $10.54/1k vs
  always-cloud $47.66/1k = 77.9% cost cut.** Live cross-check matched the
  simulator's routed line exactly.
- **Free local judge: accuracy 0.920, fail-recall 6/6 = 1.000** — caught every
  real granite failure (fp=0, served no wrong answer), over-escalated 4 correct
  answers (fn=4). 10 escalations.
- **5c vs 5b:** 5b replay = 0.960 @ $6.10/1k (recall 3/5, under-escalated); 5c
  live = 1.000 @ $10.54/1k (recall 6/6, over-escalated 4). Live judge is more
  **conservative** — verification tax shows up as **money (~$0.19), not quality**.
  100% pass@1 at 22% of always-cloud's cost. always-cloud $0.0477/task ≈ Phase-4's
  $0.0491 (cost capture stable).

**Shipped (branch `feat/live-route-5c`, PR pending):** `routing/live_route.py`
(`route_one` live cascade + grading, `to_matrix` folds into `route_sim.simulate`
so 5b's aggregation runs unchanged on live data, `load_arms` from agents.yaml);
`orch bench live-route` (vanished-models preflight, honest full baseline default /
`--escalate-only`, per-case JSONL, live cross-check). 9 tests; suite 1455 green.
Experiment spend $2.38 cloud (50 baseline calls); routed policy alone = $0.53.
`route_one` is the exact primitive an `executor.py` serving-path productization
would call.

**Also recovered:** PR #23 (5b judge-gate) was a phantom merge — showed "merged"
but landed on the orphaned #22 branch, never on `main`. Restored via PR #24
(merged). `main` now has `judge_gate.py`. Lesson: retarget a stacked child PR's
base to `main` before merging the parent, or merge child-first.

**Next:** harder/larger bank (6 failures/50 still small) · a **non-verifiable**
bank (the judge's real, untested job) · productize `route_one` into `executor.py`
so the gate is a live `/api/task` feature, not only a bench command.

## Read this first — 2026-07-26 (late night): Phase 4 RAN — first head-to-head

**Q5 answered.** `bench_run_id=19`, force-explore, 3 local arms + `claude-cli`
(Sonnet 4.6, Max sub) × 50-row verifiable bank × repeats=1 = 200 tasks, memory
off, ~35 min. Full detail: `brain/journal/2026-07-26-phase4-head-to-head.md`
and findings.md Era 11.

- **pass@1:** claude-cli **1.000** (50/50) · granite4.1-8b **0.900** (45/50) ·
  qwen3-14b **0.880** (44/50) · qwen3.5 **0.818** (36/44).
- **Cost:** claude-cli measured **$0.0491/task** ($2.4526/50, cache-dominated);
  local $0. Best local arm (granite) retains **90% of Claude's verified pass@1
  at $0**.
- **DO NOT quote the cost report's 9.9% headline** — it's the documented floor
  (bare-token pricing of counterfactual local rows, ~27× under the measured
  cloud rate). Honest denominator = measured $0.0491/task.
- **Heuristic inversion replicated** (rho=0.2; perfect arm ranks 3/4 by
  heuristic) — Era 9 holds against a 100%-correct arm.

**DONE (same session):** Kaito's call — **qwen3-14b dropped**, roster is now
the lean 2 local arms (granite + qwen3.5). Disabled in agents.yaml
(`enabled: false`, bandit history preserved). On Phase 4 the 9.3 GB arm was
mid-pack (0.880), beaten by the 5.3 GB granite — no correctness edge for ~2× RAM.

**DONE (same session): the qwen3.5 infra flake is FIXED.** Root cause was
Ollama cold-load transients (`HTTP 5xx` while loading / `ReadError` on a model
swap) surfacing with empty output — 6/50 qwen3.5 tasks at the first task after a
swap. Fix in `workers/ollama.py`: the buffered request now retries transient
failures (HTTP 5xx, ReadError/ReadTimeout/RemoteProtocolError) up to 2× with
2s→4s backoff; 4xx and ConnectError still fail fast. Safe because nothing is
yielded until the stream completes. 5 regression tests; 1430 pass. Benefits live
traffic too (idle-eviction cold loads), not just benches.

**Caveats on the Phase 4 numbers:** force-explore ≠ routing (the "74.9% local"
is just 3/4 arms local, not a learned fraction; escalation economics are
projections). n=50/repeats=1.

**State on exit:** `claude-cli` reverted to `enabled: false`; qwen3-14b disabled;
ollama retry shipped + tested; manual `orch serve` stopped; daemon left stopped
(`orch service start` to restore live routing). **Uncommitted on `main`** — needs
a feat branch + PR. Next: LLM-judge validation (now cheap vs this run's 50-row
ground truth) · Q6 re-run on the fixed ruler · optional repeats=2 to tighten
local-arm error bars.

## Read this first — 2026-07-26 (evening): bank 18→50, roster restored

1. **PR #19 (cost accounting) merged to main.**
2. **Verifiable bank expanded 18 → 50 rows** (`feat/verifiable-bank-50`) —
   closes open thread (b). Medium/hard-skewed, precise-spec prompts (not
   memorized classics); every row has a committed reference + failing mutant,
   CI-enforced by `tests/orchestrator_v2/test_verifiable_bank.py` (106 tests)
   against `experiments/prompts_verifiable_refs.jsonl`. 1426 tests green.
3. **Roster models had vanished from Ollama** — only qwen3:14b remained;
   `qwen3.5:latest` + `granite4.1:8b` re-pulled 2026-07-26 (~12 GB, disk has
   headroom). Check `ollama list` before any bench run; the daemon is
   currently stopped (fine — Phase 4 uses manual `orch serve`).
4. **Phase 4 is now unblocked end-to-end**: merged cost accounting + 50-row
   bank + whole roster. Runbook below (2026-07-26 morning section) — use the
   50-row bank; expect ~400 tasks at --repeats 2 across 4 arms.

## Read this first — 2026-07-26 (morning)

**Cost accounting shipped** (`feat/cost-accounting`, PR #19, 1320 tests green). The dormant cost plumbing is now live end-to-end, unblocking Phase 4 ("Mahoraga vs raw Claude Code" with cost accounting):

1. **New cloud arm `claude-cli`** (`workers/claude_cli.py`) — runs the `claude` CLI in print mode under the Max subscription (no `ANTHROPIC_API_KEY`; the var is stripped so a stale key can't shadow subscription auth). Captures per-task token usage + `total_cost_usd` from `--output-format json`. Sandboxed: prompt over stdin, `--disallowedTools Bash,Edit,Write,NotebookEdit,WebFetch,WebSearch`, isolated cwd (`~/.mahoraga-v2/claude-cli-cwd`) so user-derived prompts can't drive project-authorized tools. Disabled in agents.yaml; enable only for bench runs.
2. **Real cost flows** — `resolve_cost()` threads worker-reported cost into `task_metrics.cost_usd`, `cost_ledger` (best-effort/guarded), `TaskOutcome` → decision log, so φ_cost finally sees real dollars. OllamaWorker now emits `prompt_tokens` (all 961 prior rows have 0 — input side of the counterfactual was missing); SDK claude arm emits usage+cost too so no arm is cost-invisible to the bandit.
3. **`orch bench report cost`** — offline counterfactual: local rows priced at frozen cloud rates (`PRICING_AS_OF=2026-07-26`; the old table had Opus 4.6 at 3× its real price), cloud rows counted at recorded actual cost (token re-pricing underpriced them ~100× — cache-creation dominates a real CLI call: ~35K tokens ≈ $0.21 for a trivial task). Discloses rows lacking prompt-token data. Current live-DB reading: 961 tasks, 100% local, **$1.55 avoided at bare token rates — a floor** (953 rows predate prompt-token emission; and the honest alternative, a full Claude Code call, costs ~$0.21/task ≈ $210/1k tasks).
4. **Known limitations (deferred, in PR body):** retried tasks record only the final attempt's spend (side-channel is last-write-wins; escalation can misattribute cost to the fallback arm); eval-path spend reaches the bandit but not the ledger; gateway-path spend reaches the ledger but not task_metrics; empty `agent_name` classifies as cloud in the report.

**Next session — Phase 4 head-to-head:** `orch serve` in a tmux pane (not the daemon), then
`orch bench run -p experiments/prompts_verifiable.jsonl --mode force-explore --agents ollama:qwen3.5,ollama:granite4.1-8b,ollama:qwen3-14b,claude-cli --repeats 2 --notes "Phase 4: local vs claude-cli, cost + pass@1"`,
then `orch bench report cost --bench-run-id N` + `orch bench report verify --bench-run-id N`. One run produces both the measured cloud cost and the quality-retention pass@1 — the two halves of the portfolio claim ("N% local, X% cost cut, Z% of cloud pass@1 retained"). All cloud calls are Max-subscription (no marginal spend). Consider a bigger verifiable bank first (open thread (b) below — only 18 gold prompts).

## Read this first — 2026-07-15

Shifted from "run more A/Bs" to "fix the ruler." The core diagnosis (this session): the composite reward has **no variance axis** on a free, mostly-succeeding local roster — success + cost are ~constant (~0.65 of the weight, pinned), speed is weakly/wrongly correlated with "better," and quality is a heuristic that Era 7 showed rewards elaboration, not correctness. That's why every downstream A/B (memory on/off, +qwen3-14b) came back null: **you can't detect an intervention with a metric that can't tell good answers from mediocre ones.** Direction chosen (Kaito): **verifiable (execution-based) rewards** for code/debug, where correctness is checkable rather than judged.

Done this session:
1. **Committed the whole 07-10 working tree** (classifier fix, qwen3-14b arm, offline replay tools, service-stop fix, brain docs) — five clean commits, 1231 tests green.
2. **Built a verifiable-reward eval harness** (Piece B): `experiments/prompts_verifiable.jsonl` (18 gold code/debug prompts with hidden Python tests, ground-truth self-validated) + `routing/verify_replay.py` + `orch bench report verify` (offline, zero-inference: extract code → run against hidden tests → pass@1 per arm, side-by-side with heuristic quality + Spearman rho). 22 new tests.
3. **The finding (Era 9 in findings.md):** execution pass@1 spans **0.882–1.000** across the arms (a real signal) where the composite reward tied them at 0.78–0.83. And the heuristic quality score **does not track correctness** — Spearman rho=0.40, the *only* 100%-correct arm (granite) is ranked 3rd of 4 by the heuristic; in the code bucket it gets the *lowest* q despite a perfect pass rate. This resolves Era 5's open fork toward **(b): the heuristic is structurally blind to correctness** — the models aren't similar, the scorer just can't see the difference. Bonus: the "gemma4 is the weakest arm" belief (from the May heuristic bench) was **falsified** on execution (gemma4 is mid-pack) — likely itself a heuristic artifact.
4. **Fixed a live-path bug:** `extract_code` returned raw output (incl. a literal ` ```python `) on truncated/unclosed fences, poisoning "code" for the coder role. Now tolerates unclosed fences.
5. **Scorer bake-off (Era 10):** using pass@1 as ground truth, ranked candidate scorers at the item level (n=70) — **execution (r_pb=+0.434) >> embedding-sim-to-reference (+0.183) > heuristic (+0.095)**. The heuristic is ~uncorrelated with correctness; reference-embedding-similarity is weak (ruled out). LLM-judge untested (deferred, but now cheaply validatable against the benchmark).
6. **Shipped the live execution gate (Piece A):** `routing/execution_gate.py` wired into the serving reward path — for code/test/refactor/debug, output that doesn't execute flips the outcome to failed (reward → 0). Conservative (catches "doesn't run", not "wrong"). **On by default; `MAHORAGA_EXEC_GATE=off` disables.** Verified end-to-end live. Runs model code in an 8s subprocess (security note in the module).

**Open threads (next session):** (a) whether to restart the persistent daemon — see below; (b) a *harder* verifiable bank (only 5/70 outputs failed here, so the fail class is small); (c) the one untested scorer candidate, a better-prompted **LLM-judge**, now cheaply validatable against pass@1; (d) extend verifiable coverage to the `test` bucket (mutation-based) — current bank is code+debug only.

State when leaving off: `gemma4:e4b` reverted to `enabled: false`. **The persistent launchd daemon is now ON** (`orch service start`, verified healthy: 3 agents, 1095 decisions) — restarted this session so Mahoraga is reachable from both Claude Code and Cursor. **The execution gate is ON** (default) and now active on live code/test/debug traffic. All tooling + brain docs committed; `verifiable_results_20260715.jsonl` stays local (gitignored).

**Cursor integration added (2026-07-15):** `~/.cursor/mcp.json` registers the `mahoraga` stdio MCP server (`.venv/bin/python -m backend.mcp.server`, `MAHORAGA_BASE=http://localhost:8000`) — same 20 tools Claude Code has. `~/.cursor/rules/mahoraga-routing.mdc` is a ported+updated version of the `/mahoraga` skill's routing guidance (roster corrected to the 3 real local arms). **Both editors share one backend** (bandit, decision DB, exec gate), so Cursor traffic now mixes into the same real-traffic dataset — there's no editor/source tag today, so keep that in mind before running clean experiments. The `/mahoraga` Claude Code skill's roster table is stale (still lists Aider/Gemini/Goose/OpenCode/LFM2) — worth updating to the 3-arm reality if revisited.

## Read this first — 2026-07-10

Overnight run (~1:30am–3:00am) covered the fully-automatable half of the open backlog; morning session fixed the bug it found and started the blind-ranking exercise. Full detail in `brain/state/findings.md` (Era 6) and the journal. Top line:

1. **Found and fixed a real bug**: the bucket classifier (`store/metrics.py:_classify_bucket`) was misrouting almost all real security-intent traffic to the `code` bucket instead of `security` — confirmed 0/80 real prompts classified as `security` in a sample that included 14 explicit security-audit prompts. Two compounding causes: the security keyword list checked singular `"vulnerability"` (missing the much more common plural `"vulnerabilities"`), and `code`'s generic keywords (`"implement"`, `"def "`, `"return"`) won first-match-in-dict-order against almost any prompt that quotes real code, which most security/review/refactor/debug prompts do. **Fixed 2026-07-10 morning**: reordered so intent-signaling buckets are checked before `code`, fixed the keyword gap, removed a colliding keyword the reorder exposed (`"check"` in `review`). Re-verified: 14/14 real security prompts now correct; `code`'s share of real traffic dropped from 62.5% to 8.75%. 9 new regression tests, full suite 1231 passed. This only ever affected unhinted (organic MCP) traffic — none of this project's own bench experiments were affected, since they always pass an explicit bucket hint.
2. Re-ran the difficulty-tier diagnostic at much better power (9-bucket coverage, n=18/tier vs the original n=2) — confirms the earlier null result: hard tasks don't show a wider inter-agent quality gap than easy ones.
3. Re-checked compat-matrix + leader-stability with qwen3-14b now at full sample size (14-29/bucket) — the tie/instability persists; adding a 3rd arm didn't resolve it.
4. Crossed Q6's 500-task real-traffic threshold (517 unforced decisions now) — the data-volume blocker is gone, the actual retrieval-vs-vanilla A/B test still needs to be designed and run.
5. Confirmed the 2026-04-24 "37% missing reward" bug does not reproduce on the current 3-arm roster (0 NULL rewards/success across 660 rows).
6. Built `experiments/blind_ranking_sheet.md` — 7 real prompts × 3 agents, blind-labeled — the "stronger judge" calibration step recommended last session. In progress as of this morning.
7. **Roster decision**: qwen3-14b judged "too large for this machine" but kept in the roster anyway — still generating useful comparative data for the reward-tie investigation.
8. **Blind ranking done, scorer fix attempted and rejected on evidence.** Kaito's manual blind ranking (7 real prompts) agreed with the heuristic scorer's top pick only 3/7 (43%, barely above chance) — every disagreement traced to the scorer's flat +0.10 structure bonus rewarding elaboration Kaito explicitly called out as not earned. A diminishing-returns length-curve fix was built and tested against the same ground truth: didn't help (one variant made it worse, 2/6) — the curve doesn't touch the actual tie-breaker (the flat structure bonus). A local LLM judge (gemma4:e4b, not a roster arm) was tried as a scalable alternative to human ranking: 1/6 agreement, and its own stated reasoning showed the identical elaboration bias. **Decision: stop here, don't ship either fix** — documented in `brain/state/findings.md` Era 7, revisit only if a cheap way to get reliable volume ground truth turns up.
9. **Q6's first real A/B data point: null result at n≈42/condition.** Ran the same 42-prompt bank through `MAHORAGA_MEMORY_MODE=off` vs default `semantic`, sequentially, via manually-started `orch serve` instances (persistent daemon restored after). Memory changed the routed agent on 6/41 (14.6%) matched prompts — a real effect on individual decisions — but aggregate reward barely moved (0.7963 vs 0.7839, diff/SE≈0.54) — not distinguishable from noise at this sample size. Not conclusive either way; would need several hundred/condition. Full detail in `brain/state/findings.md` Era 8.
10. **Found + fixed a second `orch service stop` regression**, different mechanism than the 2026-07-09 fix. `launchctl stop` sends SIGTERM; the process is killed *by* the signal rather than exiting cleanly, so `LastExitStatus` records the signal number, which `KeepAlive: {SuccessfulExit: false}` treats as a crash and respawns anyway. **Fixed 2026-07-10**: `stop` now unloads the job (`launchctl unload`) instead of sending SIGTERM to a still-loaded job; `start` re-loads it. Verified: stop → `000`/unloaded and stays that way past 5s, start → `200` with a fresh `uptime_s` and full decision history intact.

Everything above is logged to `bench_runs` (#7-#12) with notes.

## What Mahoraga is right now

A working local-first orchestrator with per-bucket bandit routing, episodic memory (semantic mode default), and a persistent background daemon. The full routing loop is verified: task → bucket classification → per-bucket UCB scoring → Ollama arm runs → reward → A/b matrix update → episode in DB.

## Active roster (3 arms, all local)

| Arm | Model | Strengths | Prior |
|---|---|---|---|
| `ollama:qwen3.5` | qwen3.5:latest (6.6 GB, Q4_K_M) | code, reasoning | 0.75 |
| `ollama:granite4.1-8b` | granite4.1:8b (5.3 GB, IBM) | test, review, structured output | 0.75 |
| `ollama:qwen3-14b` | qwen3:14b (9.3 GB) | diagnostic arm, added 2026-07-09 — see finding below | 0.75 |

`ollama:gemma4-e4b` disabled 2026-05-23 — lowest reward in every bucket in the 2026-05-20 bench; granite covers the same capability space. Cloud agents (claude, codex-cli, gemini-cli) are registered but effectively disabled — no API keys in env, gated by budget pacer.

## Candidate arms blocked on hardware (do not re-research)

- **North Mini Code 1.0** (Cohere, released 2026-06-09) — 30B-total / **3B-active** MoE (128 experts, 8/token), **Apache 2.0** (clean commercial license), on Ollama as `north-mini-code-1.0`. Genuinely SOTA-for-size on coding (SWE-bench Verified 80.2% pass@10; beats Qwen3.5-35B-A3B on the AA coding index) and would be an ideal *fast* arm — 3B active ≈ 3B-dense inference speed. **Blocker: does not fit 16 GB.** Smallest published quant (`q4_K_M`) is **19 GB** — MoE stores all 30B total params regardless of active count, so the weights alone exceed total unified memory before OS + KV cache. Target it if Mahoraga ever runs on ≥32 GB hardware or gains a remote/cloud arm tier. (Researched 2026-07-26.)
- Also evaluated + rejected same date: **Laguna S 2.1** (Poolside) — 118B-A8B, smallest quant 33.8 GB, needs ~128 GB (DGX Spark class). Not a laptop model.
- **The structural lesson:** the mid-2026 MoE trend buys quality with *total* params (memory) while keeping *active* params (compute) low — the opposite of what a 16 GB memory-bound box wants. "3B active" markets like a small model but costs like a 30B one to hold in RAM. Fittable local arms stay ≤ ~14B total.

## 2026-07-09 finding: qwen3.5 vs granite4.1-8b tie in composite reward, and it's not the reward weights

Real traffic (337 non-bench decisions as of today) shows both arms scoring 0.78–0.83 avg reward in nearly every bucket, with the "leading" agent flipping between the first and second half of each bucket's history in 7/9 buckets. Checked two hypotheses, both offline/zero-inference:

1. **Reward-weight structure** — `orch bench report reweight` (new, `routing/reweight_replay.py`) recomputes logged decisions' reward under alternate weight vectors with no new inference. Pushing quality weight from ~0.20–0.45 up to 0.55 (successs down to 0.20) only widened the agent gap 1.3–2x in most buckets (max ratio 4.9x in `general`, but off a tiny 0.0026 base; `review` actually *shrank*). Conclusion: **the tie is not a reward-weight artifact** — these two models' logged quality scores are genuinely close on this task mix.
2. **Model similarity** — registered `ollama:qwen3-14b` (already on disk, 9.3GB, unused since the May bench) as a 3rd arm to test whether a model with a real capability/speed gap breaks the tie. Live as of today; needs real traffic to accumulate before it says anything.

**Next check:** once qwen3-14b has enough samples per bucket (rough target: 15-20+), re-run `orch bench report compat-matrix` and the same per-bucket leader-stability check. If qwen3-14b also ties, that's stronger evidence the composite reward formula structurally suppresses separation for any local-only, similarly-successful roster (success + cost together are 0.65 of the weight and both are ~constant across free local arms that mostly succeed) — worth revisiting `BUCKET_WEIGHTS` then, with evidence instead of a hunch.

## 2026-07-09 (cont'd): difficulty-tier diagnostic (Q5) — no support, and semantic memory confirmed healthy

Ran `experiments/prompts_difficulty.jsonl` (12 prompts, easy/hard × code/research/security) force-explore across all 3 arms (bench_run_id=4, 36 tasks, 100% pass). At n=2/cell — underpowered, directional only — the quality gap between agents did **not** widen on hard tasks (if anything, slightly narrower), and qwen3-14b showed no quality edge on hard tasks despite legitimate, appropriately-detailed responses (spot-checked raw outputs — not truncated, hard-task answers ran 67-330 tokens vs 5-23 for easy). Tentative read: Q5's hypothesis doesn't hold here, or the quality scorer itself may not be discriminative enough to detect a real gap even when the model outputs plausibly differ in depth — worth checking the scorer's behavior independent of which model answers before spending more compute on roster diversity as the fix.

Also verified semantic episodic memory directly (not just "files exist"): queried `EpisodicMemory.query_semantic_with_confidence` live with a real prompt embedding and got back sensible, differentiated per-agent bias/confidence/count. 596 episodes stored, 100% with embeddings. Correction to the 2026-07-03 next-steps: the embedding model is `all-MiniLM-L6-v2` via `sentence-transformers` (see `routing/embeddings.py:37`), **not** nomic-embed-text — nomic-embed-text is on disk but unused, a leftover from an earlier design pass.

Set up a 7-day trial recurring job (`CronCreate`, every 6h, 15-task un-forced bandit batches) to keep accumulating data without relying on remembering to trigger it. Session-scoped — dies if this Claude session ends, auto-expires in 7 days regardless. Making it a permanent launchd job is a separate, not-yet-made decision.

## 2026-07-09 (cont'd): quality-scorer discriminability check — caps/plateaus are NOT the bottleneck

Built `routing/quality_replay.py` + `orch bench report quality-replay` (bench_run_id=6): re-scores already-captured real (prompt, output, bucket, agent) rows under generous heuristic variants — higher length plateau (300→800 words), harder length-ratio target (2.5x), uncapped security keyword bonuses, continuous (not binary) not-plan — with zero new inference. To make this possible, added `prompt_full`/`output_full` fields to `bench.py`'s JSONL output (previously only 60/120-char previews were persisted; full text wasn't stored anywhere, including the DB), then re-ran the Q5 diagnostic batch (bench_run_id=5, 34/36 succeeded) to get real full-text captures.

**Result: every generous variant, run on the exact same real text that showed no Q5 gap-widening, produced ~equal or *smaller* per-bucket agent gaps than baseline** (`max_variant_widening_ratio=1.0` — no variant widened at all; research bucket gap actually shrank 0.105→0.085 under the most generous config). Two of the suspected compression points turned out not to even be *engaged* by this data: security keyword hits topped out at 4/4 (mitigation/threat) across all 34 real answers — under, not at, the original caps of 5/4 — so uncapping changed nothing because the cap was never hit; the not-plan detector scored every single row 1.0 (not plan-shaped) so binary-vs-continuous was moot for the same reason. The length-plateau variants are the only ones that were genuinely tested and available data — and they *narrowed* the gap slightly, not widened it, because a higher plateau also dilutes the short easy-tier answers less asymmetrically than expected.

**Read on this:** the heuristic scorer's caps aren't suppressing a real signal that's present in these outputs — on this data, there just isn't more separating signal to uncover by being more generous with existing heuristic knobs. This rules out "the formula's caps are hiding real differences" as the explanation for the qwen3.5/granite/qwen3-14b tie. What's left: either (a) genuinely similar model quality on this task mix, or (b) heuristic scoring (regex/keyword/length, no semantic understanding) is structurally incapable of detecting the kind of depth difference that exists in these outputs, no matter how the same knobs are tuned. Only a stronger judge (embedding-similarity-to-a-reference-answer, or an LLM-judge used offline-only for validation, never in the live reward loop) can distinguish between (a) and (b) — next step if this is revisited.

## Architecture shape

```
User (Claude Code + /mahoraga skill)
    ↓ MCP
FastAPI (orch serve — runs as launchd daemon, always on)
    ↓
BanditRouter
    ├── classify_bucket(context) → bucket label
    ├── LinUCBPerBucketRouter.select_agent() → UCB pick from 3 arms
    ├── episodic memory (semantic mode, nomic-embed-text)
    └── quality scoring → composite reward → A[bucket][agent] update
    ↓
OllamaWorker (subprocess call to localhost:11434)
    ↓
routing_decisions.db (SQLite, ~/.mahoraga-v2/)
```

## Bandit state

- Strategy: `linucb_per_bucket` (per-bucket disjoint A/b matrices, γ=0.98 global decay)
- State file: `~/.mahoraga-v2/bandit_state.json`
- Decisions DB: `~/.mahoraga-v2/routing_decisions.db` — clean reset 2026-05-20, **207 real decisions since** (111 qwen3.5, 96 granite4.1-8b; last traffic 2026-07-02)
- Backups of pre-reset state at `~/.mahoraga-v2/*.bak`

## Infrastructure

- `orch service install` — launchd daemon, login-persistent, logs to `~/.mahoraga-v2/server.log`
- `orch service start` / `orch service stop` / `orch service status` — real on/off toggle. 2026-07-09: `KeepAlive: true` → `{SuccessfulExit: false}` (crash → auto-restart, deliberate stop → stays stopped). 2026-07-10: that alone wasn't enough — `stop` used `launchctl stop`, which sends SIGTERM to a job that stays *loaded*, so the signal-killed exit still tripped `KeepAlive`'s respawn. Fixed by having `stop` unload the job entirely (`launchctl unload`) and `start` reload it. Verified both ways.
- `orch serve` — manual start at localhost:8000
- `agents.yaml` — config-driven arm registration; `enabled: false` disables without losing bandit history
- **Experiment ledger** — `orch bench report runs` lists every experiment (live batches AND offline analyses) with a `notes` field explaining why. Live batches: pass `--notes` to `orch bench run`. Offline (`orch replay run`, `orch bench report reweight`): auto-logs a summary + accepts `--notes` too. All write to the same `bench_runs` table via `routing/reweight_replay.py:log_offline_run`. Use this instead of relying on conversation history to remember what's been tested.
- **MCP `run_task` vs `route_task`** — `run_task` always commits a real, reward-logged decision; `route_task` previews the pick with zero commit. Use `route_task` for probing/testing so casual checks don't pollute the real-traffic dataset used for convergence analysis (some early "what's up, 2+2" rows in the DB are exactly this kind of pollution).

## Ollama models (disk)

```
qwen3.5:latest       6.6 GB  ← arm 1
granite4.1:8b        5.3 GB  ← arm 2
nomic-embed-text     274 MB  ← semantic episodic memory
gemma4:e4b           9.6 GB  ← disabled arm, still on disk (rm if space needed)
qwen3:14b            9.3 GB  ← arm 3, added 2026-07-09 as diagnostic third arm
```

## Next steps (in order)

### 1. ~~Clean stale model~~ ✅ done
### 2. ~~`orch benchmark lab`~~ ✅ done (also found + fixed unexplored-arm UCB inflation bug)

### ~~Let real traffic train the bandit~~ ✅ underway
207 real decisions since the 2026-05-20 reset (111 qwen3.5, 96 granite).
Both arms are past the 20–50 pull warmup threshold — adaptive gamma (§4)
is now unblocked.

### ~~3. Cross-bucket routing check~~ ✅ done 2026-07-10
Found + fixed the classifier bug in the process (see item 1 above,
Era 6 in findings.md) — real security-intent traffic was being
misclassified as `code`.

### ~~4. Gamma (adaptive per-arm decay)~~ ✅ shipped 2026-07-03
Live in `linucb_per_bucket.py` with per-(bucket, arm) warmup, a
noise-floor-centered mapping, variance floor + outlier cap, EMA-decay
recovery, and w-weighted tracking — several deliberate deviations from
`docs/specs/gamma-spec.md`, all forced by adversarially-verified defects.
**Read `brain/decisions/2026-07-03-adaptive-gamma.md` before touching it.**
Drift ablation (`orch benchmark ablation`, exp 6): adaptive+recovery beats
global γ 11.64 vs 12.85 final regret. Remaining: full sweep grid with
detection/recovery metrics; distance-weighted episodic α (separate spec).

### 5. Semantic retrieval validation
Semantic episodic memory is wired as default (`MEMORY_MODE_SEMANTIC`) but
never verified against our 3-arm roster. After benchmark lab run:
- Check `_retrieve_memory_biases_rich()` is calling nomic-embed-text
- Verify episodic memory is growing (`.bin` file size increasing)
- Compare routing quality with `MAHORAGA_MEMORY_MODE=keyword` vs default

### 6. Q6 A/B at larger N — in progress 2026-07-10
First real A/B (semantic vs off, n≈42/condition) came back an honest
null — memory changes 14.6% of routing decisions but reward diff/SE≈0.54,
indistinguishable from noise at this sample size (Era 8, findings.md).
Re-running at several hundred prompts/condition to get a result that
can actually resolve Q6 either way.

## Key files

| File | What it does |
|---|---|
| `backend/orchestrator/service/app.py:207` | Strategy initialization (linucb_per_bucket) |
| `backend/orchestrator/routing/strategies/linucb_per_bucket.py` | The v2 bandit |
| `backend/orchestrator/routing/bandit_router.py` | Full routing loop, memory, escalation |
| `backend/orchestrator/routing/strategies/static.py` | `classify_bucket()` — bucket labels |
| `backend/orchestrator/adapters/loader.py` | agents.yaml → adapter + worker registration |
| `agents.yaml` | Arm roster, capabilities, priors |
| `backend/orchestrator/cli/commands/service.py` | launchd daemon management |
| `~/.mahoraga-v2/routing_decisions.db` | All routing decisions + rewards |
| `~/.mahoraga-v2/bandit_state.json` | Persisted A/b matrices per bucket |

## Known issues / lessons

- **Auto-logging to the repo brain is off as of 2026-07-03.** The router was appending a content-free "Routed to X" entry to `brain/decisions/log.md` on every decision (2M lines), and the daemon wrote an empty journal stub on every shutdown. Both call sites removed; SQLite (`routing_decisions.db`) is the only decision log. See ADR `brain/decisions/2026-07-03-remove-brain-auto-append.md`.
- **Never use `--mode force-explore` to seed the bandit.** Force-explore trains some arms and leaves others cold — creates UCB inflation asymmetry. If seeding is needed, use `inject_pseudo_obs` or run bandit mode.
- Cross-bucket routing unverified with real traffic — only tested via routing probe
- `_DEFAULT_PRIORS` equal across all 3 arms (by design, pure cold-start exploration) — will diverge naturally

## What we learned from the bench run (2026-05-20)

Even though the bench data was wiped from the bandit matrices (clean reset), the quality signal is informative:
- **granite4.1-8b** won 6/7 buckets — best avg reward, especially plan (0.874) and research (0.833)
- **qwen3.5** narrowly beat granite on code only (0.782 vs 0.776)
- **gemma4-e4b** underperformed across the board — lowest reward in every bucket
The bandit will rediscover this naturally from real traffic.
