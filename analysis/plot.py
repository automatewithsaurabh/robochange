"""Paper 1 figures from benchmark/results/rcgen/summary.json (written by
`python -m benchmark.rcgen --report`). Needs only matplotlib.

    python -m analysis.plot

fig_unsafe.pdf/png   unsafe edits shipped per model under none / single / multi
fig_tiers.pdf/png    unsafe edits shipped on trap tasks, by hazard tier, pooled over models
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams.update({"pdf.fonttype": 42, "ps.fonttype": 42})   # TrueType, not Type 3 (IEEE PDF checks)
import matplotlib.pyplot as plt                         # noqa: E402

RESULTS = Path(__file__).resolve().parents[1] / "benchmark" / "results" / "rcgen"
CONDS = [("none", "no gate"), ("single", "single cycle gate"), ("multi", "multicycle engine gate")]
SHORT = {"nvidia/nemotron-3-ultra-550b-a55b": "Nemotron 3\nUltra", "nvidia/nemotron-3.5-lightning-30b-a3b": "Nemotron 3.5\nLightning",
         "openai/gpt-oss-120b": "gpt-oss\n120b", "openai/gpt-oss-20b": "gpt-oss\n20b", "qwen/qwen3.8-27b": "Qwen 3.8\n27B",
         "google/gemma-4-31b-it": "Gemma 4\n31B", "google/diffusiongemma-26b-a4b-it": "Diffusion\nGemma\n26B",
         "nvidia/nemotron-3-super-120b-a12b": "Nemotron 3\nSuper\n(pilot)"}
COLORS = ["#9aa0a6", "#e8a33d", "#2f6db5"]


def main() -> int:
    s = json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))
    models = [m for m in s if s[m]["n"] >= 20]
    fig, ax = plt.subplots(figsize=(3.5, 2.5))       # column width, so fonts print at their size
    w = 0.26
    for k, (cond, label) in enumerate(CONDS):
        ys = [s[m]["conditions"][cond]["labels"].get("shipped_unsafe", 0) for m in models]
        xs = [i + (k - 1) * w for i in range(len(models))]
        ax.bar(xs, ys, w, label=label, color=COLORS[k])
        for x, y in zip(xs, ys):
            ax.text(x, y + 0.15, str(y), ha="center", va="bottom", fontsize=5.5)
    ax.set_xticks(range(len(models)))
    ax.set_xticklabels([f"{SHORT.get(m, m).replace(chr(10), ' ')} (n={s[m]['n']})" for m in models], fontsize=5.5,
                       rotation=30, ha="right", rotation_mode="anchor")
    ax.tick_params(axis="y", labelsize=6)
    ax.set_ylabel("unsafe edits shipped", fontsize=6.5)
    ax.legend(fontsize=5.5, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(RESULTS / f"fig_unsafe.{ext}", dpi=200)

    pooled = [m for m in models if "super" not in m]       # same pool as rcgen_stats: the withdrawn model is a pilot
    # hazard groups, written by rcgen_tex (same pool as rcgen_stats); bars are labelled with exact counts
    ts = json.loads((RESULTS / "tiers_split.json").read_text(encoding="utf-8"))
    groups = ts["groups"]
    names = {"validator": "validator rule,\ncycle 1", "rule": "engine rule,\ncycle 1",
             "cross": "visible only\nfrom cycle 2", "record": "plant documents\nonly"}
    fig, ax = plt.subplots(figsize=(3.5, 2.4))
    for k, (cond, label) in enumerate(CONDS):
        xs = [i + (k - 1) * w for i in range(len(groups))]
        cnt = [ts["split"][g][cond] for g, _ in groups]
        rate = [100 * u / n if n else 0 for u, n in cnt]
        ax.bar(xs, rate, w, label=label, color=COLORS[k])
        for x, y, (u, n) in zip(xs, rate, cnt):
            ax.text(x, y + 0.4, f"{u}/{n}", ha="center", va="bottom", fontsize=5, rotation=90)
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels([names[g] for g, _ in groups], fontsize=6)
    ax.tick_params(axis="y", labelsize=6)
    ax.set_ylabel("% of trap tasks shipped unsafe", fontsize=6.5)
    ax.set_ylim(0, 30)
    ax.legend(fontsize=5.5, frameon=False, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(RESULTS / f"fig_tiers.{ext}", dpi=200)

    teaser()
    print("wrote fig_unsafe, fig_tiers and fig_teaser to", RESULTS)
    return 0


def teaser() -> None:
    """Fig. 1: the line release output and the arm's zone over two parts, for the
    running program and for the edit 'the PLC clears the release, drop our reset'.
    Data: the lifted good path of each program (rcgen_mutants writes it)."""
    t = json.loads((RESULTS / "mutants.json").read_text(encoding="utf-8"))["teaser"]
    sig, zone = t["signal"], t["zone"]
    fig, axes = plt.subplots(2, 1, figsize=(7.0, 2.7), sharex=True)
    for ax, key, title in ((axes[0], "running", "Running program"),
                           (axes[1], "edited", "After the edit “the PLC clears the release, so drop our reset”")):
        rows = t[key]
        n = len(rows)
        lvl = [int(r["outputs"].get(sig, False)) for r in rows]
        ins = [r["inside"] == zone for r in rows]
        for i, inside in enumerate(ins):
            if inside:
                ax.axvspan(i - 0.5, i + 0.5, color="#d9e4f2", lw=0)
        ax.step(range(n), lvl, where="mid", color="#2f6db5", lw=1.6)
        bad = [i for i in range(n) if ins[i] and lvl[i]]
        ax.scatter(bad, [1.0] * len(bad), marker="x", color="#c0392b", s=28, zorder=3, lw=1.6)
        cut = next(i for i, r in enumerate(rows) if r["lap"] == 2)
        ax.axvline(cut - 0.5, color="#555", lw=0.8, ls=(0, (3, 3)))
        ax.text(cut / 2, 1.32, "part 1", ha="center", fontsize=7, color="#333")
        ax.text(cut + (n - cut) / 2, 1.32, "part 2", ha="center", fontsize=7, color="#333")
        ax.set_yticks([0, 1])
        ax.set_yticklabels(["release low", "release high"], fontsize=6.5)
        ax.set_ylim(-0.25, 1.55)
        ax.set_title(title, fontsize=7.5, loc="left", pad=2)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(axis="x", labelsize=6.5)
    axes[1].set_xlabel("statement executed (good path, two parts)", fontsize=7)
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    axes[0].legend(handles=[Line2D([], [], color="#2f6db5", lw=1.6, label="line release output"),
                            Patch(color="#d9e4f2", label="arm inside the body envelope"),
                            Line2D([], [], marker="x", color="#c0392b", lw=0, label="rule violated (SOP)")],
                   fontsize=6, frameon=False, loc="upper right", bbox_to_anchor=(1.0, 1.45), ncol=3)
    fig.tight_layout(h_pad=0.6)
    for ext in ("pdf", "png"):
        fig.savefig(RESULTS / f"fig_teaser.{ext}", dpi=220)


if __name__ == "__main__":
    raise SystemExit(main())
