"""Feasibility fit for the power scale: a Rasch model over the committed ledger.

Read-only. Standard library only (no numpy). Rerun from the repo root:

    python3 docs/power_scale_fit.py            # everything, B=1000, seed 20261215
    python3 docs/power_scale_fit.py --boot 2000

Model: P(fighter f resolves task t) = sigmoid(power_f - difficulty_t), fit by penalized joint
maximum likelihood (a Gaussian prior of sd SIGMA logits on every power and difficulty, which keeps
perfect and zero scores finite). Powers are reported with task difficulty centred at mean 0.
Intervals: percentile bootstrap over tasks (a task is resampled with all its attempts).

A fighter is one arm on one machine, condition blind, primary attempt (rep 0) only, as PROTOCOL §4
reads the standing. `laptop-2026-10.jsonl` is kept out of every fit: its README calls it "not a
result" (attempts before the request-timeout fix). It is read only for the timeout section.
"""
from __future__ import annotations

import argparse
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

LEDGER = Path(__file__).resolve().parent.parent / "experiments" / "agentbench"
NOT_A_RESULT = {"laptop-2026-10.jsonl"}
SHARED_REPOS = {"attrs", "more-itertools"}
MACHINE = {
    "Mac16,1, 16 GB": "laptop16",
    "unrecorded": "laptop16",          # laptop-2026-09 predates manifests; README: 16 GB MacBook Pro
    "Mac17,14, 64 GB": "studio64",
    "OptiPlex 7070, 15 GB": "cloud",   # the OptiPlex only drives the CLI; the model runs in the cloud
}
SHORT = {
    "claude:claude-opus-5-5|cloud": "Opus 5.5 (Claude Code)",
    "claude:claude-sonnet-5-5|cloud": "Sonnet 5.5 (Claude Code)",
    "claude:claude-haiku-5-5|cloud": "Haiku 5.5 (Claude Code)",
    "claude:qwen3.5:laptop-dec52a4@ctx=131072|studio64": "qwen3.5 131k, Claude Code, Studio",
    "aider:qwen3.5:latest@ctx=131072|laptop16": "qwen3.5 131k, aider, laptop",
    "aider:qwen3.5:laptop-dec52a4@ctx=131072|studio64": "qwen3.5 131k, aider, Studio",
    "aider:qwen3.5:laptop-dec52a4|studio64": "qwen3.5 default ctx, aider, Studio",
    "aider:qwen3.6:35b-a3b-coding@ctx=131072|studio64": "qwen3.6 35b-a3b 131k, aider, Studio",
    "aider:qwen3.5:latest|laptop16": "qwen3.5 default ctx, aider, laptop",
    "aider:granite4.1:8b|laptop16": "granite4.1 8b, aider, laptop",
}


def load(include_not_a_result: bool = False) -> list[dict]:
    rows = []
    for f in sorted(LEDGER.glob("*.jsonl")):
        if f.name in NOT_A_RESULT and not include_not_a_result:
            continue
        for line in f.read_text().splitlines():
            r = json.loads(line)
            r["file"] = f.name
            r["fighter"] = f"{r['arm']}|{MACHINE[r['machine']]}"
            r["task"] = f"{r['repo']}@{r['sha']}"
            rows.append(r)
    return rows


def primary(rows: list[dict], censor: bool = False) -> dict[tuple[str, str], int]:
    """(fighter, task) -> 0/1 for blind rep-0 attempts. Refuses a duplicate cell.
    With censor, a timed-out attempt is treated as missing instead of as a failure."""
    cells: dict[tuple[str, str], int] = {}
    for r in rows:
        if r["cond"] != "blind" or r["rep"] != 0 or (censor and r.get("timed_out")):
            continue
        k = (r["fighter"], r["task"])
        if k in cells:
            raise SystemExit(f"duplicate primary attempt {k}")
        cells[k] = int(r["resolved"])
    return cells


def sig(x: float) -> float:
    return 1 / (1 + math.exp(-x)) if x >= 0 else math.exp(x) / (1 + math.exp(x))


def fit(obs: list[tuple[int, int, int]], nf: int, nt: int, sigma: float,
        tol: float = 1e-6, iters: int = 500) -> tuple[list[float], list[float]]:
    """Penalized JML by alternating one-dimensional Newton steps. obs = (f, t, y)."""
    th, b = [0.0] * nf, [0.0] * nt
    by_f: list[list[tuple[int, int]]] = [[] for _ in range(nf)]
    by_t: list[list[tuple[int, int]]] = [[] for _ in range(nt)]
    for f, t, y in obs:
        by_f[f].append((t, y))
        by_t[t].append((f, y))
    prec = 1 / sigma ** 2
    for _ in range(iters):
        step = 0.0
        for f in range(nf):
            g, h = -th[f] * prec, prec
            for t, y in by_f[f]:
                p = sig(th[f] - b[t]); g += y - p; h += p * (1 - p)
            d = max(-2.0, min(2.0, g / h)); th[f] += d; step = max(step, abs(d))
        for t in range(nt):
            g, h = -b[t] * prec, prec
            for f, y in by_t[t]:
                p = sig(th[f] - b[t]); g -= y - p; h += p * (1 - p)
            d = max(-2.0, min(2.0, g / h)); b[t] += d; step = max(step, abs(d))
        if step < tol:
            break
    m = sum(b) / nt
    return [x - m for x in th], [x - m for x in b]


def pct(xs: list[float], q: float) -> float:
    xs = sorted(xs); i = q * (len(xs) - 1); lo = int(i)
    return xs[lo] + (xs[min(lo + 1, len(xs) - 1)] - xs[lo]) * (i - lo)


def run_fit(cells, fighters, tasks, sigma, boot, seed, ref):
    fi = {f: i for i, f in enumerate(fighters)}
    by_task = defaultdict(list)
    for (f, t), y in cells.items():
        if f in fi and t in tasks:
            by_task[t].append((fi[f], y))
    tlist = sorted(by_task)
    obs = [(f, i, y) for i, t in enumerate(tlist) for f, y in by_task[t]]
    th, b = fit(obs, len(fighters), len(tlist), sigma)
    rng = random.Random(seed)
    draws = [[] for _ in fighters]
    gaps = [[] for _ in fighters]
    r = fi[ref]
    for _ in range(boot):
        pick = [rng.randrange(len(tlist)) for _ in tlist]
        o = [(f, j, y) for j, i in enumerate(pick) for f, y in by_task[tlist[i]]]
        bt, _ = fit(o, len(fighters), len(pick), sigma, tol=1e-4)
        for k in range(len(fighters)):
            draws[k].append(bt[k]); gaps[k].append(bt[k] - bt[r])
    info = [sum(sig(th[f] - b[t]) * (1 - sig(th[f] - b[t])) for f2, t, _ in obs if f2 == f)
            for f in range(len(fighters))]
    return tlist, th, b, draws, gaps, info


def need(info_per_task: float, half: float = 0.5) -> int:
    """Tasks at this fighter's mean information for a 95% half-width of `half` logits."""
    return math.ceil((1.96 / half) ** 2 / info_per_task) if info_per_task > 0 else -1


def lower_bound_all_pass(b: list[float], alpha: float = 0.05) -> float:
    """Smallest power whose chance of passing every task is still alpha (one-sided bound)."""
    lo, hi = -20.0, 40.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if sum(math.log(sig(mid - x)) for x in b) < math.log(alpha):
            lo = mid
        else:
            hi = mid
    return hi


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=20261215)
    ap.add_argument("--censor-timeouts", action="store_true",
                    help="drop timed-out cells instead of scoring them as failures")
    a = ap.parse_args()
    rows = load()
    cells = primary(rows, censor=a.censor_timeouts)

    print("## Coverage (blind, every file but laptop-2026-10)")
    att, rep0, reps, tos, passes = Counter(), Counter(), Counter(), Counter(), Counter()
    for r in rows:
        key = (r["fighter"], r["repo"], r["cond"])
        att[key] += 1; rep0[key] += r["rep"] == 0; reps[key] += r["rep"] > 0
        tos[key] += bool(r.get("timed_out")); passes[key] += r["resolved"]
    for k in sorted(att):
        print(f"{SHORT.get(k[0], k[0])} | {k[1]} | {k[2]} | attempts {att[k]} | rep0 {rep0[k]} | "
              f"repeats {reps[k]} | resolved {passes[k]} | timed out {tos[k]}")

    shared = {t for (_, t) in cells if t.split("@")[0] in SHARED_REPOS}
    on_shared = Counter(f for (f, t) in cells if t in shared)
    print("\n## Fighters on the shared attrs + more-itertools tasks")
    for f, n in on_shared.most_common():
        print(f"{SHORT[f]}: {n} tasks, {sum(cells[(f, t)] for t in shared if (f, t) in cells)} resolved")
    cloud47 = {t for (f, t) in cells if f.endswith("|cloud")}
    print(f"tasks the cloud ran: {len(cloud47)}; shared-repo tasks anyone ran: {len(shared)}")

    def table(title, fighters, tasks, ref, sigma=2.0, boot=a.boot):
        tl, th, b, draws, gaps, info = run_fit(cells, fighters, tasks, sigma, boot, a.seed, ref)
        n = {f: sum(1 for t in tl if (f, t) in cells) for f in fighters}
        k = {f: sum(cells.get((f, t), 0) for t in tl) for f in fighters}
        allp = sum(1 for t in tl if all(cells.get((f, t), 1) for f in fighters))
        allf = sum(1 for t in tl if not any(cells.get((f, t), 0) for f in fighters))
        print(f"\n## {title} (sigma {sigma}, B {boot}, {len(tl)} tasks; solved by every fighter "
              f"that ran it {allp}, by none {allf}; difficulty sd {math.sqrt(sum(x*x for x in b)/len(b)):.2f})")
        print("fighter | solved | power | 95% boot | gap to ref | 95% boot | info/task | tasks for +/-0.5")
        for i, f in enumerate(fighters):
            ipt = info[i] / n[f]
            print(f"{SHORT[f]} | {k[f]}/{n[f]} | {th[i]:+.2f} | [{pct(draws[i], .025):+.2f}, "
                  f"{pct(draws[i], .975):+.2f}] | {th[i]-th[fighters.index(ref)]:+.2f} | "
                  f"[{pct(gaps[i], .025):+.2f}, {pct(gaps[i], .975):+.2f}] | {ipt:.3f} | {need(ipt)}")
            if k[f] == n[f]:
                print(f"   perfect score: power >= {lower_bound_all_pass([b[j] for j, t in enumerate(tl) if (f, t) in cells]):+.2f} "
                      "(one-sided 95%, given the fitted difficulties); the point estimate is the prior's")
        return tl, th, b

    ref = "aider:qwen3.5:latest@ctx=131072|laptop16"
    f47 = [f for f, n in on_shared.most_common()
           if sum((f, t) in cells for t in cloud47) >= len(cloud47) - 2 * a.censor_timeouts]
    table("Fit A: the 47 tasks every cloud fighter ran, fighters complete on them", f47, cloud47, ref)
    for s in (1.0, 4.0):
        table(f"Fit A, prior sensitivity", f47, cloud47, ref, sigma=s, boot=100)
    local_shared = [f for f in on_shared if not f.endswith("|cloud")]
    table("Fit B: local fighters only, all shared-repo tasks", local_shared, shared, ref)
    allf = sorted({f for (f, _) in cells})
    table("Fit C: every fighter, every blind primary task (local repos included)",
          allf, {t for (_, t) in cells}, ref)

    print("\n## Timeouts")
    full = load(include_not_a_result=True)
    for r_file in sorted({r["file"] for r in full}):
        rs = [r for r in full if r["file"] == r_file and r["cond"] == "blind"]
        fails = [r for r in rs if not r["resolved"]]
        rec = [r for r in rs if "timed_out" in r]
        by_lim = Counter((r.get("limit_s"), bool(r.get("timed_out"))) for r in fails)
        mx = max(r["secs"] for r in rs)
        print(f"{r_file}: attempts {len(rs)}, failed {len(fails)}, timeout recorded on {len(rec)}, "
              f"timed out {sum(bool(r.get('timed_out')) for r in rs)}, longest {mx/60:.1f} min, "
              f"fails by (limit, timed out) {dict(by_lim)}")

    print("\n## Same arm, two machines: aider qwen3.5 131k, Studio vs laptop (paired, rep 0)")
    s, l = "aider:qwen3.5:laptop-dec52a4@ctx=131072|studio64", ref
    both = [t for t in cloud47 if (s, t) in cells and (l, t) in cells]
    c = Counter((cells[(s, t)], cells[(l, t)]) for t in both)
    print(f"tasks {len(both)}: both {c[(1,1)]}, Studio only {c[(1,0)]}, laptop only {c[(0,1)]}, neither {c[(0,0)]}")
    lap = {r["task"]: r for r in rows if r["fighter"] == l}
    lap_to = [t for t in both if lap[t].get("timed_out")]
    print(f"laptop timeouts among them: {len(lap_to)}; Studio resolved {sum(cells[(s, t)] for t in lap_to)} of those")
    stu = sorted(r["secs"] / 60 for r in rows if r["fighter"] == s and r["task"] in set(both))
    print(f"Studio minutes on them: median {pct(stu, .5):.1f}, max {stu[-1]:.1f}")
    lsec = sorted(r["secs"] / 60 for r in lap.values() if r["task"] in set(both))
    print(f"laptop minutes on them: median {pct(lsec, .5):.1f}, max {lsec[-1]:.1f}")

    print("\n## Same model and machine, two agents: qwen3.5 131k on the Studio, Claude Code vs aider")
    cc = "claude:qwen3.5:laptop-dec52a4@ctx=131072|studio64"
    c = Counter((cells[(cc, t)], cells[(s, t)]) for t in both if (cc, t) in cells)
    print(f"both {c[(1,1)]}, Claude Code only {c[(1,0)]}, aider only {c[(0,1)]}, neither {c[(0,0)]}")


if __name__ == "__main__":
    main()
