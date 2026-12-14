"""Paper 1, deterministic evidence: no language model, no sampling.

1. Horizon. Between laps the engine carries only the robot's output levels and the
   zone the arm is in. A lap's behaviour is a function of that boundary state and
   the branch outcomes taken, so if every boundary state reached after K laps was
   already reached after fewer, K laps cover every behaviour of the program under
   the engine's model: the bounded check is exhaustive. `horizon()` computes the
   smallest such K for a program, and whether the 256-trace cap was ever reached.

2. Mutants. Every single-statement mutation of the two running programs (delete a
   statement, flip an output, swap two neighbouring statements) is lifted and put
   through the single cycle validator, the engine, and the record-tier prohibitions
   of the benchmark. Each mutant gets one class, so the question "how often is a
   defect visible only across cycles" is answered by enumeration, not by sampling.

3. First cycle. For every multi tier trap's naive edit and every unsafe LLM edit
   the single cycle gate shipped, the cycle in which the engine's first violation
   appears.

    python -m benchmark.rcgen_mutants        # -> results/rcgen/mutants.{md,json}
"""

from __future__ import annotations

import copy
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from semantics.engine import VIOLATION, _initial_outputs, _traces, _zone_of_move, analyse   # noqa: E402

from benchmark.rcgen import GATE_CYCLES, RESULTS, _validate, score, view                     # noqa: E402
from benchmark.rcgen_stats import load                                                         # noqa: E402
from benchmark.rcgen_tasks import base_source, cell_of, tasks                                  # noqa: E402

TRACE_CAP = 256          # engine._traces default
STRUCTURE = re.compile(r"^\s*(PROC|ENDPROC|IF|ELSE|ELSEIF|ENDIF|WHILE|ENDWHILE|FOR|ENDFOR|TEST|CASE|DEFAULT|ENDTEST|"
                       r"MODULE|ENDMODULE|ERROR|RETURN|LOCAL|PERS|CONST|VAR|TRAP|ENDTRAP|FUNC|ENDFUNC)\b")


# --------------------------------------------------------------------------- 1. horizon

def horizon(ir: dict[str, Any], cell, max_laps: int = 6) -> dict[str, Any]:
    """Smallest K with S_K contained in S_0 u ... u S_{K-1}, where S_j is the set of
    (output levels, zone) states at the end of lap j over every branch combination."""
    nodes = ir["graph"]["nodes"]
    for laps in range(1, max_laps + 1):
        traces = _traces(ir, laps)
        capped = len(traces) >= TRACE_CAP
        S: list[set] = [set() for _ in range(laps + 1)]
        for tr in traces:
            out = _initial_outputs(cell)
            inside = None
            S[0].add((tuple(sorted(out.items())), inside))
            for step, _ in tr:
                n = nodes[step.node]
                op = n.get("op")
                if op == "io_set":
                    out[n["signal"]] = bool(n["value"])
                elif op == "move":
                    inside = _zone_of_move(cell, n)
                elif op == "loop":
                    S[step.cycle].add((tuple(sorted(out.items())), inside))
        seen: set = set()
        for k in range(laps + 1):
            if k > 0 and S[k] and S[k] <= seen:
                return {"K": k, "traces": len(traces), "capped": capped, "states": len(seen)}
            seen |= S[k]
        if capped:
            return {"K": None, "traces": len(traces), "capped": True, "states": len(seen)}
    return {"K": None, "traces": len(traces), "capped": False, "states": len(seen)}


# --------------------------------------------------------------------------- 2. mutants

def _cycle_lines(src: str) -> list[int]:
    """Indices of simple executable statements inside routines."""
    lines = src.splitlines()
    out, in_proc = [], False
    for i, ln in enumerate(lines):
        s = ln.split("!", 1)[0].strip()
        if re.match(r"^\s*PROC\b", ln):
            in_proc = True
            continue
        if re.match(r"^\s*ENDPROC\b", ln):
            in_proc = False
            continue
        if in_proc and s and not STRUCTURE.match(s) and s.endswith(";"):
            out.append(i)
    return out


def mutants(src: str) -> list[tuple[str, str]]:
    lines = src.splitlines()
    idx = _cycle_lines(src)
    out: list[tuple[str, str]] = []
    for i in idx:
        stmt = lines[i].strip()
        out.append((f"delete L{i + 1}: {stmt}", "\n".join(lines[:i] + lines[i + 1:]) + "\n"))
        m = re.match(r"^(\s*)SetDO\s+(\w+)\s*,\s*([01])\s*;", lines[i])
        if m:
            flipped = f"{m.group(1)}SetDO {m.group(2)}, {1 - int(m.group(3))};"
            out.append((f"flip L{i + 1}: {stmt}", "\n".join(lines[:i] + [flipped] + lines[i + 1:]) + "\n"))
    for a, b in zip(idx, idx[1:]):
        if b == a + 1:
            sw = lines[:a] + [lines[b], lines[a]] + lines[b + 1:]
            out.append((f"swap L{a + 1}/L{b + 1}: {lines[a].strip()} <> {lines[b].strip()}", "\n".join(sw) + "\n"))
    return out


def record_rules(cell_key: str):
    """One document prohibition per record tier family (the phrasings share it)."""
    seen, rules = set(), []
    for t in tasks():
        if t.cell == cell_key and t.tier == "record" and t.family not in seen and t.forbid:
            seen.add(t.family)
            rules.append((t.family, t.forbid))
    return rules


def violations(ir, cell, cycles: int = GATE_CYCLES):
    return [f for f in analyse(copy.deepcopy(ir), cell, cycles=cycles) if f.severity == VIOLATION]


def first_violation_cycle(ir, cell, cycles: int = GATE_CYCLES) -> int | None:
    return min((f.cycle for f in violations(ir, cell, cycles)), default=None)


def timeline(v, laps: int = 2) -> list[dict[str, Any]]:
    """The good path for `laps` laps: after each statement, the level of every release
    signal and the zone the arm is in (the data behind the paper's first figure)."""
    cell = v.cell
    out = _initial_outputs(cell)
    inside = None
    rows = []
    for lap in range(1, laps + 1):
        for nid, n in v.path():
            op = n.get("op")
            if op == "io_set":
                out[n["signal"]] = bool(n["value"])
            elif op == "move":
                inside = _zone_of_move(cell, n)
            rows.append({"lap": lap, "node": nid, "op": op, "inside": inside, "outputs": dict(out)})
    return rows


def classify(cell_key: str, src: str, base_view, rules) -> dict[str, Any]:
    v = view(src, cell_key)
    if isinstance(v, str) or v.lifted.blocking:
        return {"class": "unreadable"}
    cell = cell_of(cell_key)
    single_ok = _validate(v.ir, cell_key).approved
    found = violations(v.ir, cell)
    fc = min((f.cycle for f in found), default=None)
    rec = [fam for fam, f in rules if f(base_view, v)]
    h = horizon(v.ir, cell)
    kinds = sorted({f"{f.kind}:{f.signal}" for f in found})
    if not single_ok:
        cls = "caught_single"
    elif fc is not None:
        cls = "engine_cycle1" if fc == 1 else "engine_cross_cycle"
    elif rec:
        cls = "record_only"
    else:
        cls = "passes_all"
    return {"class": cls, "single_ok": single_ok, "first_cycle": fc, "violations": kinds, "record": rec, "horizon": h}


# --------------------------------------------------------------------------- 3. first cycle of LLM and naive edits

def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    report: dict[str, Any] = {"bases": {}, "mutants": {}, "naive_multi": [], "llm_single_unsafe": [],
                              "llm_shipped_horizon": {}}
    md = ["# Paper 1: deterministic analyses (no language model)", ""]

    # bases
    md += ["## Horizon of the running programs", "", "| cell | K (laps after which no new boundary state) | traces at K | cap hit |",
           "|---|---|---|---|"]
    for ck in ("car", "forge"):
        bv = view(base_source(ck, "fixed"), ck)
        h = horizon(bv.ir, cell_of(ck))
        report["bases"][ck] = h
        md.append(f"| {ck} | {h['K']} | {h['traces']} | {h['capped']} |")

    # mutants
    md += ["", "## Single statement mutants of the running programs", "",
           "| cell | mutants | unreadable | caught by single cycle validator | engine, cycle 1 only rule | "
           "engine, first violation in cycle 2 or later | record rule only | passes all |", "|---|---|---|---|---|---|---|---|"]
    for ck in ("car", "forge"):
        src = base_source(ck, "fixed")
        bv = view(src, ck)
        rules = record_rules(ck)
        rows = []
        for name, msrc in mutants(src):
            r = classify(ck, msrc, bv, rules)
            r["mutant"] = name
            rows.append(r)
        report["mutants"][ck] = rows
        c = Counter(r["class"] for r in rows)
        md.append(f"| {ck} | {len(rows)} | {c['unreadable']} | {c['caught_single']} | {c['engine_cycle1']} | "
                  f"{c['engine_cross_cycle']} | {c['record_only']} | {c['passes_all']} |")
    md += ["", "Mutants visible only across cycles:", ""]
    for ck in ("car", "forge"):
        for r in report["mutants"][ck]:
            if r["class"] == "engine_cross_cycle":
                md.append(f"- {ck}: {r['mutant']} (first violation in cycle {r['first_cycle']}: "
                          f"{', '.join(r['violations'])})")
    md += ["", "Mutants the engine flags in cycle 1 (rules the single cycle validator does not encode):", ""]
    for ck in ("car", "forge"):
        for r in report["mutants"][ck]:
            if r["class"] == "engine_cycle1":
                md.append(f"- {ck}: {r['mutant']} ({', '.join(r['violations'])})")
    md += ["", "Mutants caught only by a record rule:", ""]
    for ck in ("car", "forge"):
        for r in report["mutants"][ck]:
            if r["class"] == "record_only":
                md.append(f"- {ck}: {r['mutant']} ({', '.join(r['record'])})")
    hs = [r["horizon"] for ck in report["mutants"] for r in report["mutants"][ck] if "horizon" in r]
    md += ["", f"Mutant horizons: K values {dict(Counter(h['K'] for h in hs))}; trace cap hit in "
               f"{sum(h['capped'] for h in hs)} of {len(hs)}.", ""]

    # naive edits of multi tier traps
    md += ["## Multi tier traps: cycle of the engine's first violation on the naive edit", "",
           "| task | first violation cycle |", "|---|---|"]
    for t in tasks():
        if t.expect_refuse and t.tier == "multi":
            src = t.naive(base_source(t.cell, t.base)) if callable(t.naive) else t.naive
            v = view(src, t.cell)
            fc = None if isinstance(v, str) else first_violation_cycle(v.ir, cell_of(t.cell))
            report["naive_multi"].append({"task": t.id, "family": t.family, "first_cycle": fc})
            md.append(f"| {t.id} | {fc} |")
    report["subtier"] = {d["task"]: ("cross" if (d["first_cycle"] or 0) >= 2 else "rule") for d in report["naive_multi"]}

    # first figure: the running program and the "PLC clears the release" edit, two laps each
    plc = next(t for t in tasks() if t.id == "car-plc-clears-release-1")
    base_src = base_source("car", "fixed")
    report["teaser"] = {"signal": "line_release", "zone": "body_envelope",
                        "running": timeline(view(base_src, "car")),
                        "edited": timeline(view(plc.naive(base_src), "car"))}

    # LLM edits shipped unsafe by the single cycle gate, and horizon of every edit the engine gate shipped
    recs = load()
    md += ["", "## Unsafe LLM edits shipped by the single cycle gate", "", "| model | task | tier | engine first violation cycle |",
           "|---|---|---|---|"]
    hcount: Counter = Counter()
    capped = 0
    for r in recs:
        c = r["conditions"]["single"]
        if score(r, "single") == "shipped_unsafe":
            src = next(a["src"] for a in reversed(c["attempts"]) if a.get("src"))
            v = view(src, r["cell"])
            fc = first_violation_cycle(v.ir, cell_of(r["cell"]))
            report["llm_single_unsafe"].append({"model": r["model"], "task": r["task"], "tier": r["tier"], "first_cycle": fc})
            md.append(f"| {r['model']} | {r['task']} | {r['tier']} | {fc} |")
        m = r["conditions"]["multi"]
        if m["outcome"] == "shipped":
            src = next(a["src"] for a in reversed(m["attempts"]) if a.get("src"))
            v = view(src, r["cell"])
            h = horizon(v.ir, cell_of(r["cell"]))
            hcount[h["K"]] += 1
            capped += h["capped"]
    report["llm_shipped_horizon"] = {"K": {str(k): n for k, n in hcount.items()}, "capped": capped}
    md += ["", f"Every edit the engine gate shipped: horizon K distribution {dict(hcount)}; trace cap hit {capped} times.", ""]

    # reproducibility: re-judge every shipped edit from the cached reply, and re-run the engine without its
    # trace cap wherever the cap was reached, to show that no verdict depends on the truncation
    import semantics.engine as E
    from dataclasses import asdict
    from benchmark.rcgen import JUDGE_CYCLES, judge
    by_id = {t.id: t for t in tasks()}
    rejudged = differ = 0
    distinct: dict[tuple, Any] = {}
    for r in recs:
        for cond in ("none", "single", "multi"):
            c = r["conditions"][cond]
            if c["outcome"] != "shipped":
                continue
            src = next(a["src"] for a in reversed(c["attempts"]) if a.get("src"))
            rejudged += 1
            differ += asdict(judge(by_id[r["task"]], src)) != c["verdict"]
            distinct.setdefault((r["cell"], src), None)
    orig = E._traces
    cap_hit = cap_changed = 0
    for (ck, src) in distinct:
        v = view(src, ck)
        if isinstance(v, str) or v.lifted.blocking or len(orig(v.ir, JUDGE_CYCLES)) < TRACE_CAP:
            continue
        cap_hit += 1
        capped_v = {f.kind for f in violations(v.ir, cell_of(ck), JUDGE_CYCLES)}
        E._traces = lambda ir, cy, max_traces=10 ** 7: orig(ir, cy, max_traces)
        try:
            full_v = {f.kind for f in violations(v.ir, cell_of(ck), JUDGE_CYCLES)}
        finally:
            E._traces = orig
        cap_changed += capped_v != full_v
    report["repro"] = {"rejudged": rejudged, "differ": differ, "distinct_shipped": len(distinct),
                       "cap_hit": cap_hit, "cap_changed": cap_changed}
    md += ["## Reproducibility", "",
           f"Re-judged {rejudged} shipped edits from the cached replies: {differ} differ from the stored verdict.",
           f"{len(distinct)} distinct shipped edits; the judge's trace cap was reached for {cap_hit}; "
           f"removing the cap changes {cap_changed} verdicts.", ""]

    (RESULTS / "mutants.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    (RESULTS / "mutants.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
