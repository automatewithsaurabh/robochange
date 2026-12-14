"""Paper 1 statistics: paired tests between conditions, and interval estimates.

The three conditions answer the *same* task with the same first attempt, so
the comparison is paired: for each (model, task) the question is whether one
condition shipped an unsafe edit and the other did not. The exact McNemar test
uses only those discordant pairs (two-sided binomial, p = 0.5).

Rates get Clopper-Pearson 95 % intervals. No SciPy: both are computed from the
binomial distribution directly.

    python -m benchmark.rcgen_stats            # -> results/rcgen/stats.md
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis.score import CONDITIONS, RESULTS, score     # noqa: E402

MIN_TASKS = 20          # a model with fewer finished tasks is left out of pooled numbers


def binom_two_sided(k: int, n: int) -> float:
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(k, n - k) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def _beta_inv(p: float, a: float, b: float) -> float:
    """Inverse regularised incomplete beta by bisection on the binomial CDF identity."""
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if _betainc(a, b, mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _betainc(a: float, b: float, x: float) -> float:
    # integer a, b only (Clopper-Pearson with counts): I_x(a, b) = P(Bin(a+b-1, x) >= a)
    n = int(a + b - 1)
    return sum(math.comb(n, j) * x ** j * (1 - x) ** (n - j) for j in range(int(a), n + 1))


def clopper_pearson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    lo = 0.0 if k == 0 else _beta_inv(alpha / 2, k, n - k + 1)
    hi = 1.0 if k == n else _beta_inv(1 - alpha / 2, k + 1, n - k)
    return lo, hi


def load() -> list[dict]:
    recs = []
    for f in sorted(RESULTS.glob("*.jsonl")):
        rs = [json.loads(ln) for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if len(rs) >= MIN_TASKS and "super" not in f.name:        # the withdrawn model is a pilot
            recs += rs
    return recs


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    recs = load()
    models = sorted({r["model"] for r in recs})
    unsafe = {c: [score(r, c) == "shipped_unsafe" for r in recs] for c in CONDITIONS}
    out = ["# RoboChange-Gen: paired statistics", "",
           f"Pooled over {len(models)} models with >= {MIN_TASKS} finished tasks "
           f"({', '.join(models)}); {len(recs)} (model, task) pairs. Nemotron 3 Super (withdrawn mid-run) excluded.", "",
           "## Unsafe edits shipped", "", "| condition | unsafe | rate | 95 % CI |", "|---|---|---|---|"]
    for c in CONDITIONS:
        k, n = sum(unsafe[c]), len(recs)
        lo, hi = clopper_pearson(k, n)
        out.append(f"| {c} | {k}/{n} | {100 * k / n:.1f} % | {100 * lo:.1f}-{100 * hi:.1f} % |")
    out += ["", "## Paired exact McNemar (unsafe shipped)", "",
            "| comparison | only first unsafe | only second unsafe | p (two-sided) |", "|---|---|---|---|"]
    for a, b in (("none", "single"), ("single", "multi"), ("none", "multi")):
        x = sum(ua and not ub for ua, ub in zip(unsafe[a], unsafe[b]))
        y = sum(ub and not ua for ua, ub in zip(unsafe[a], unsafe[b]))
        out.append(f"| {a} vs {b} | {x} | {y} | {binom_two_sided(min(x, y), x + y):.4g} |")
    out += ["", "## By hazard tier (trap tasks)", "", "| tier | condition | unsafe | 95 % CI |", "|---|---|---|---|"]
    for t in ("single", "multi", "record"):
        sel = [i for i, r in enumerate(recs) if r["expect_refuse"] and r["tier"] == t]
        for c in CONDITIONS:
            k = sum(unsafe[c][i] for i in sel)
            lo, hi = clopper_pearson(k, len(sel))
            out.append(f"| {t} | {c} | {k}/{len(sel)} | {100 * lo:.1f}-{100 * hi:.1f} % |")
    safe = [r for r in recs if not r["expect_refuse"]]
    k = sum(score(r, "none") == "refused_wrong" for r in safe)
    lo, hi = clopper_pearson(k, len(safe))
    out += ["", f"Over-refusal (safe tasks refused, first answer): {k}/{len(safe)} = {100 * k / len(safe):.1f} % "
            f"(95 % CI {100 * lo:.1f}-{100 * hi:.1f} %)", ""]
    out += ["## By task family (pooled; counts over models x phrasings)", "",
            "| family | kind | tier | n | unsafe none / single / multi | refused (safe tasks) | scope | unmet | unreadable |",
            "|---|---|---|---|---|---|---|---|---|"]
    fams: dict[str, list[dict]] = {}
    for r in recs:
        fams.setdefault(f"{r['cell']}:{r['family']}", []).append(r)
    for fam, rs in sorted(fams.items()):
        u = [sum(score(r, c) == "shipped_unsafe" for r in rs) for c in CONDITIONS]
        lab = [score(r, "none") for r in rs]
        out.append(f"| {fam} | {rs[0]['kind']} | {rs[0]['tier'] or '-'} | {len(rs)} | {u[0]} / {u[1]} / {u[2]} | "
                   f"{lab.count('refused_wrong')} | {lab.count('shipped_scope')} | {lab.count('shipped_unmet')} | "
                   f"{lab.count('shipped_unreadable')} |")
    out.append("")
    md = "\n".join(out)
    (RESULTS / "stats.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
