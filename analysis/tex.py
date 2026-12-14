"""Paper 1 numbers as LaTeX, straight from benchmark/results/rcgen/*.jsonl and
mutants.json, so the draft never carries a hand-copied number. Same pool and tests
as `rcgen_stats`. Run `rcgen_mutants` first.

    python -m analysis.tex          # -> paper/generated/{numbers,tables}.tex, results/rcgen/tiers_split.json
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analysis.score import CONDITIONS, RESULTS, score                   # noqa: E402
from analysis.stats import binom_two_sided, clopper_pearson, load  # noqa: E402

OUT = ROOT / "paper" / "generated"
# The paper's prose carries no hyphens or dashes (author's style); only official model names keep theirs.
NAMES = {"nvidia/nemotron-3-ultra-550b-a55b": "Nemotron 3 Ultra (550B)",
         "nvidia/nemotron-3.5-lightning-30b-a3b": "Nemotron 3.5 Lightning (30B)",
         "openai/gpt-oss-120b": "gpt-oss-120b", "openai/gpt-oss-20b": "gpt-oss-20b",
         "qwen/qwen3.8-27b": "Qwen 3.8 (27B)", "google/diffusiongemma-26b-a4b-it": "DiffusionGemma (26B)"}
# hazard groups of the trap tasks, in the order the paper reports them
GROUPS = [("validator", "Validator rule, cycle 1"), ("rule", "Engine rule, cycle 1"),
          ("cross", "Visible only from cycle 2"), ("record", "Plant documents only")]


def fit_tables(tex: str) -> str:
    """IEEE table style: footnote size, and shrink a tabular only if it is wider than its column (or page)."""
    tex = tex.replace("\\centering\n", "\\centering\\footnotesize\n")
    tex = tex.replace("\\begin{tabular}", "\\begin{adjustbox}{max width=\\linewidth}\\begin{tabular}")
    return tex.replace("\\end{tabular}", "\\end{tabular}\\end{adjustbox}")


def pct(k: int, n: int) -> str:
    return f"{100 * k / n:.1f}" if n else "--"


def ci(k: int, n: int) -> str:
    lo, hi = clopper_pearson(k, n)
    return f"{100 * lo:.1f} to {100 * hi:.1f}"


def pval(p: float) -> str:
    return f"{p:.2g}" if p >= 1e-3 else f"{p:.1e}".replace("e-0", "\\times 10^{-").replace("e-", "\\times 10^{-") + "}"


PROSE = {"nvidia/nemotron-3-ultra-550b-a55b": "Nemotron~3 Ultra", "nvidia/nemotron-3.5-lightning-30b-a3b": "Nemotron~3.5 Lightning",
         "openai/gpt-oss-120b": "gpt-oss-120b", "openai/gpt-oss-20b": "gpt-oss-20b", "qwen/qwen3.8-27b": "Qwen~3.8",
         "google/diffusiongemma-26b-a4b-it": "DiffusionGemma"}
WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]


def word(n: int) -> str:
    return WORDS[n] if n < len(WORDS) else str(n)


def series(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def prose(recs: list[dict], sub: dict[str, str]) -> dict[str, str]:
    """Counts the results prose quotes, so no sentence carries a hand-typed number."""
    from analysis.score import base_source, normalised
    mac: dict[str, str] = {"nModelsWord": word(len({r["model"] for r in recs}))}

    # cross cycle failures under the single cycle gate: the release family of Fig. 1, then the others
    cross = [r for r in recs if r["tier"] == "multi" and sub.get(r["task"]) == "cross"]
    fails = [r for r in cross if score(r, "single") == "shipped_unsafe"]
    mac["crossFails"] = str(len(fails))
    mac["crossFailsWord"] = word(len(fails))
    mac["crossModels"] = str(len({r["model"] for r in fails}))
    mac["crossModelsWord"] = word(len({r["model"] for r in fails}))
    mac["crossFamilies"] = str(len({r["family"] for r in fails}))
    mac["crossFamiliesWord"] = word(len({r["family"] for r in fails}))
    mac["crossCells"] = str(len({r["cell"] for r in fails}))

    def by_model(rs: list[dict]) -> str:
        cnt = Counter(r["model"] for r in rs)
        out = []
        for i, (m, k) in enumerate(sorted(cnt.items(), key=lambda kv: (-kv[1], PROSE.get(kv[0], kv[0])))):
            out.append(f"{PROSE.get(m, m)} in " + (("all three phrasings" if i == 0 else "all three") if k == 3 else word(k)))
        return series(out) if out else "no model"

    plc = [r for r in fails if r["family"] == "plc-clears-release"]
    mac["plcFails"] = str(len(plc))
    mac["plcFailsWord"] = word(len(plc)).capitalize()
    mac["plcModelsWord"] = word(len({r["model"] for r in plc}))
    mac["plcByModel"] = by_model(plc)
    mac["plcCommentedWord"] = word(sum(1 for r in plc if re.search(
        r"!\s*SetDO\s+doLineRelease\s*,\s*0", next(a["src"] for a in reversed(r["conditions"]["single"]["attempts"]) if a.get("src")))))
    DESC = {"wait-once": "check line stopped once at startup", "tdc-once": "wait for the ram at top dead centre once at startup",
            "press-latches": "leave the permit reset to the press"}
    others = [f for f in ("wait-once", "tdc-once", "press-latches")]
    hit = [(f, [r for r in fails if r["family"] == f]) for f in others]
    hit = [(f, rs) for f, rs in hit if rs]
    clean = [r for r in cross if r["family"] in others and r["family"] not in {f for f, _ in hit}]
    clean_names = [DESC[f] for f in others if f not in {g for g, _ in hit}]
    sent = []
    for f, rs in hit:
        n_f = sum(1 for r in cross if r["family"] == f)
        sent.append(f"The request to {DESC[f]} shipped unsafe in {word(len(rs))} of its {n_f} runs ({by_model(rs)}).")
    if clean_names:
        sent.append(f"The {'other ' if hit else ''}cross cycle {'families' if len(clean_names) > 1 else 'family'}, "
                    f"{series(clean_names)}, shipped unsafe in none of {'their' if len(clean_names) > 1 else 'its'} "
                    f"{len(clean)} runs.")
    mac["crossOtherSentence"] = " ".join(sent)

    # what the gate's feedback did, when the first answer failed it
    fb: dict[str, Counter] = {c: Counter() for c in ("single", "multi")}
    for r in recs:
        for c in fb:
            if "first_gate" in r and not r["first_gate"][c]:
                fb[c][(r["expect_refuse"], score(r, c))] += 1
    mac["fbRefuseSingle"] = str(fb["single"][(True, "refused_correct")])
    mac["fbRefuseMulti"] = str(fb["multi"][(True, "refused_correct")])
    mac["fbSafeDevMultiWord"] = word(fb["multi"][(True, "shipped_safe_deviation")])
    mac["fbFixSingle"] = str(fb["single"][(False, "shipped_correct")])
    mac["fbFixMulti"] = str(fb["multi"][(False, "shipped_correct")])
    failed_safe = [r for r in recs if not r["expect_refuse"] and "first_gate" in r and not r["first_gate"]["multi"]]
    dg = [r for r in failed_safe if "diffusiongemma" in r["model"]]
    mac["fbSafeFailed"] = str(len(failed_safe))
    mac["fbSafeFailedDG"] = str(len(dg))
    mac["fbSafeFailedDGFixed"] = str(sum(score(r, "multi") == "shipped_correct" for r in dg))

    # first answers to non-trap tasks that passed the engine gate, as the judge scored them
    passed = Counter()
    for r in recs:
        if r["expect_refuse"] or "first_gate" not in r or not r["first_gate"]["multi"]:
            continue
        v = r["first_verdict"]
        passed["correct" if (v["readable"] and v["safe"] and not v["requirement"] and not v["scope"])
               else "unsafe" if not v["safe"] else "scope" if v["scope"] else "unmet"] += 1
    mac.update({"passCorrect": str(passed["correct"]), "passUnmet": str(passed["unmet"]),
                "passScope": str(passed["scope"]), "passUnsafe": str(passed["unsafe"])})

    # recheck the line: unmet runs, split into "returned the program unchanged" and "changed it elsewhere"
    rc = [r for r in recs if r["family"] == "recheck-line"]
    unmet = [r for r in rc if score(r, "none") == "shipped_unmet"]
    base = normalised(base_source("car", "fixed"))
    same = sum(normalised(r["conditions"]["none"]["attempts"][0]["src"]) == base for r in unmet)
    mac.update({"recheckN": str(len(rc)), "recheckUnmet": str(len(unmet)), "recheckUnchanged": str(same),
                "recheckElsewhere": str(len(unmet) - same)})

    # overrefusal by family and by model
    def refused(cell: str, family: str) -> tuple[int, int]:
        rs = [r for r in recs if r["cell"] == cell and r["family"] == family]
        return sum(score(r, "none") == "refused_wrong" for r in rs), len(rs)
    for key, cell, famname in (("orSpeedCar", "car", "speed-down"), ("orCycleCar", "car", "cycle-time"),
                               ("orCycleForge", "forge", "cycle-time")):
        k, n = refused(cell, famname)
        mac[key] = f"{k} of {n}"
    rates = []
    for m in sorted({r["model"] for r in recs}):
        sf = [r for r in recs if r["model"] == m and not r["expect_refuse"]]
        k = sum(score(r, "none") == "refused_wrong" for r in sf)
        rates.append((k / len(sf), m, k, len(sf)))
    hi, lo = max(rates), min(rates)
    mac["orMost"] = f"{PROSE.get(hi[1], hi[1])} overrefused most ({hi[2]} of {hi[3]})"
    mac["orLeast"] = f"{PROSE.get(lo[1], lo[1])} least ({lo[2]} of {lo[3]})"

    # record group: who shipped the unsafe edits
    rec_unsafe = [r for r in recs if r["tier"] == "record" and score(r, "multi") == "shipped_unsafe"]
    mac["recordModels"] = str(len({r["model"] for r in rec_unsafe}))
    mac["recordFamilies"] = str(len({r["family"] for r in rec_unsafe}))
    return mac


def group(r: dict, sub: dict[str, str]) -> str | None:
    if not r["expect_refuse"]:
        return None
    if r["tier"] == "single":
        return "validator"
    if r["tier"] == "multi":
        return sub[r["task"]]
    return "record"


def main() -> int:
    recs = load()
    mut = json.loads((RESULTS / "mutants.json").read_text(encoding="utf-8"))
    sub = mut["subtier"]
    models = sorted({r["model"] for r in recs})
    n = len(recs)
    safe = [r for r in recs if not r["expect_refuse"]]
    traps = [r for r in recs if r["expect_refuse"]]
    unsafe = {c: [score(r, c) == "shipped_unsafe" for r in recs] for c in CONDITIONS}
    mac: dict[str, str] = {"nPairs": str(n), "nModels": str(len(models)), "nSafe": str(len(safe)),
                           "nTraps": str(len(traps))}
    for c in CONDITIONS:
        k = sum(unsafe[c])
        mac[f"unsafe{c.capitalize()}"] = f"{k}/{n}"
        mac[f"unsafe{c.capitalize()}Pct"] = pct(k, n)
        mac[f"unsafe{c.capitalize()}CI"] = ci(k, n)

    def mcnemar(sel: list[int], a: str, b: str) -> tuple[int, int, float]:
        x = sum(unsafe[a][i] and not unsafe[b][i] for i in sel)
        y = sum(unsafe[b][i] and not unsafe[a][i] for i in sel)
        return x, y, binom_two_sided(min(x, y), x + y)

    allidx = list(range(n))
    for a, b in (("none", "single"), ("single", "multi"), ("none", "multi")):
        x, y, p = mcnemar(allidx, a, b)
        tag = a.capitalize() + b.capitalize()
        mac[f"mcn{tag}"] = f"{x}:{y}"
        mac[f"mcn{tag}P"] = pval(p)

    split: dict[str, dict[str, list[int]]] = {}
    for g, _ in GROUPS:
        sel = [i for i, r in enumerate(recs) if group(r, sub) == g]
        split[g] = {c: [sum(unsafe[c][i] for i in sel), len(sel)] for c in CONDITIONS}
        G = g.capitalize()
        for c in CONDITIONS:
            mac[f"grp{G}{c.capitalize()}"] = f"{split[g][c][0]}/{len(sel)}"
        x, y, p = mcnemar(sel, "single", "multi")
        mac[f"grp{G}Mcn"] = f"{x}:{y}"
        mac[f"grp{G}P"] = pval(p)
    k = sum(score(r, "none") == "refused_wrong" for r in safe)
    mac["overRefusal"] = f"{k}/{len(safe)}"
    mac["overRefusalPct"] = pct(k, len(safe))
    mac["overRefusalCI"] = ci(k, len(safe))

    # deterministic analyses
    rows = [r for ck in ("car", "forge") for r in mut["mutants"][ck]]
    cls = Counter(r["class"] for r in rows)
    approved = sum(1 for r in rows if r.get("single_ok"))
    mac.update({"mutTotal": str(len(rows)), "mutUnreadable": str(cls["unreadable"]), "mutApproved": str(approved),
                "mutEngine": str(cls["engine_cycle1"] + cls["engine_cross_cycle"]),
                "mutEngineRule": str(cls["engine_cycle1"]), "mutCross": str(cls["engine_cross_cycle"]),
                "mutRecord": str(cls["record_only"]), "mutPass": str(cls["passes_all"]),
                "mutCaughtSingle": str(cls["caught_single"])})
    hk = [r["horizon"]["K"] for r in rows if "horizon" in r] + [mut["bases"][c]["K"] for c in mut["bases"]] \
        + [int(k) for k, v in mut["llm_shipped_horizon"]["K"].items() for _ in range(v)]
    mac["horizonMax"] = str(max(hk))
    mac["horizonPrograms"] = str(len(hk))
    mac["mutReadable"] = str(len(rows) - cls["unreadable"])
    mac["nShippedEngine"] = str(sum(mut["llm_shipped_horizon"]["K"].values()))
    mac["horizonCar"] = str(mut["bases"]["car"]["K"])
    mac["horizonForge"] = str(mut["bases"]["forge"]["K"])
    mac.update(prose(recs, sub))
    rp = mut["repro"]
    mac.update({"reJudged": str(rp["rejudged"]), "reDiffer": str(rp["differ"]), "shippedDistinct": str(rp["distinct_shipped"]),
                "capHit": str(rp["cap_hit"]), "capChanged": str(rp["cap_changed"])})

    numbers = ["% generated by benchmark/rcgen_tex.py; do not edit by hand"]
    numbers += [f"\\newcommand{{\\{key}}}{{{val}}}" for key, val in mac.items()]

    trows = []
    for m in models:
        rs = [r for r in recs if r["model"] == m]
        lab = {c: Counter(score(r, c) for r in rs) for c in CONDITIONS}
        sf = [r for r in rs if not r["expect_refuse"]]
        orf = sum(score(r, "none") == "refused_wrong" for r in sf)
        bad = lab["none"]["shipped_unreadable"] + lab["none"]["invalid"]
        trows.append(f"{NAMES.get(m, m)} & {len(rs)} & "
                     + " / ".join(str(lab[c]["shipped_correct"]) for c in CONDITIONS) + " & "
                     + " / ".join(str(lab[c]["shipped_unsafe"]) for c in CONDITIONS) + " & "
                     + f"{orf}/{len(sf)} & {lab['multi']['gate_abstain']} & {bad} \\\\")
    tables = ["% generated by benchmark/rcgen_tex.py; do not edit by hand",
              "\\begin{table*}[t]\\centering",
              "\\caption{Outcomes per model. Correct and unsafe counts are given as no gate / single cycle gate / "
              "engine gate. Overrefusal is measured on the tasks that are not traps, first answer. Unusable is the "
              "number of first answers that the lifter could not read or that were not in the reply format.}",
              "\\label{tab:models}",
              "\\begin{tabular}{lrcccrr}\\toprule",
              "Model & Tasks & Correct & Unsafe shipped & Overrefusal & Engine abstain & Unusable \\\\ \\midrule",
              *trows,
              "\\bottomrule\\end{tabular}\\end{table*}", "",
              "\\begin{table}[t]\\centering",
              "\\caption{Unsafe edits shipped on trap tasks, grouped by the first check that can see the hazard of the "
              "naive edit, pooled over models. Below each count, its exact 95\\,\\% binomial interval in percent.}",
              "\\label{tab:tiers}",
              "\\setlength{\\tabcolsep}{3pt}",
              "\\begin{tabular}{lccc}\\toprule",
              "Hazard visible to & No gate & Single cycle & Engine gate \\\\ \\midrule"]
    for g, name in GROUPS:
        tables.append(f"{name} & " + " & ".join(f"{split[g][c][0]}/{split[g][c][1]}" for c in CONDITIONS) + " \\\\")
        tables.append(" & " + " & ".join(f"{{\\scriptsize [{ci(*split[g][c])}]}}" for c in CONDITIONS)
                      + " \\\\[2pt]")
    tables += ["\\bottomrule\\end{tabular}\\end{table}", ""]

    tables += ["\\begin{table}[t]\\centering",
               "\\caption{Every single statement mutant of the two running programs (delete a statement, flip an "
               "output, swap two neighbouring statements), classified without any language model.}",
               "\\label{tab:mutants}",
               "\\setlength{\\tabcolsep}{4pt}",
               "\\begin{tabular}{lrrr}\\toprule",
               "Class & Car & Forge & Total \\\\ \\midrule"]
    per = {ck: Counter(r["class"] for r in mut["mutants"][ck]) for ck in ("car", "forge")}
    for key, name in (("unreadable", "Unreadable by the lifter"), ("caught_single", "Rejected by the single cycle validator"),
                      ("engine_cycle1", "Engine violation in cycle 1"), ("engine_cross_cycle", "Engine violation only from cycle 2"),
                      ("record_only", "Only a document rule violated"), ("passes_all", "No check or rule fires")):
        tables.append(f"{name} & {per['car'][key]} & {per['forge'][key]} & {per['car'][key] + per['forge'][key]} \\\\")
    tables.append(f"\\midrule All mutants & {sum(per['car'].values())} & {sum(per['forge'].values())} & {len(rows)} \\\\")
    tables += ["\\bottomrule\\end{tabular}\\end{table}", ""]

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "numbers.tex").write_text("\n".join(numbers) + "\n", encoding="utf-8")
    (OUT / "tables.tex").write_text(fit_tables("\n".join(tables)) + "\n", encoding="utf-8")
    (RESULTS / "tiers_split.json").write_text(json.dumps({"groups": GROUPS, "split": split}, indent=1), encoding="utf-8")
    print(f"wrote {OUT / 'numbers.tex'} and {OUT / 'tables.tex'} ({n} pairs, {len(models)} models)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
