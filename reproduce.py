"""Regenerate every number, table and figure of the paper from the recorded results, and check
that the result matches the committed copies byte for byte. Needs Python 3.10+ and matplotlib.

    python reproduce.py
"""
from __future__ import annotations

import filecmp
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHECK = [ROOT / "paper/generated/numbers.tex", ROOT / "paper/generated/tables.tex",
         ROOT / "benchmark/results/rcgen/stats.md", ROOT / "benchmark/results/rcgen/tiers_split.json"]
FIGS = ["fig_teaser", "fig_tiers", "fig_unsafe"]


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        ref = Path(tmp)
        for f in CHECK:
            shutil.copy(f, ref / f.name)
        for mod in ("analysis.score", "analysis.stats", "analysis.tex", "analysis.plot"):
            print(f"python -m {mod}")
            subprocess.run([sys.executable, "-m", mod], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        bad = [f.name for f in CHECK if not filecmp.cmp(f, ref / f.name, shallow=False)]
    res = ROOT / "benchmark/results/rcgen"
    for fig in FIGS:
        for ext in ("pdf", "png"):
            shutil.copy(res / f"{fig}.{ext}", ROOT / "paper/figs" / f"{fig}.{ext}")
    if bad:
        print("DIFFERS from the committed copy:", ", ".join(bad))
        return 1
    print("OK: numbers.tex, tables.tex, stats.md and tiers_split.json reproduce byte for byte;"
          " figures rewritten to paper/figs/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
