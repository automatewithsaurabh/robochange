# RoboChange

Code and data for the paper

> **Correct on the First Part, Unsafe on the Second: Safety Gated Natural Language Reprogramming of Industrial Robot Cells**
> Saurabh Ahire, 2026. Preprint, Zenodo, [doi:10.5281/zenodo.25220806](https://doi.org/10.5281/zenodo.25220806). [PDF](paper/Ahire2026_CorrectOnTheFirstPart.pdf)

A robot cell program runs in a loop, and its outputs keep their level from one part to the next.
An edit can therefore be correct on the first part and unsafe on the second, and a check that
runs the program once from a reset controller cannot see the difference. The paper studies this
gap for language models that reprogram industrial robot cells from natural language requests:

* a completeness criterion that shows when a bounded multicycle check is exhaustive (K ≤ 3 for all 439 programs analysed);
* an exhaustive analysis of all 174 single statement mutants of two cell programs (no language model involved);
* **RoboChange**, 117 natural language change requests on two RAPID cell programs, with a hidden judge;
* a paired evaluation of no gate, a single cycle gate and a multicycle gate over 6 open weight models (673 paired runs).

Headline result: on requests whose hazard appears only from the second cycle, a single cycle gate
shipped 11/66 unsafe edits and the multicycle gate shipped 0/66 (exact McNemar p = 9.8 × 10⁻⁴).

## What is in this repository

| Path | Contents |
| --- | --- |
| `paper/` | LaTeX source (IEEEtran), bibliography, generated numbers and tables, figures, compiled PDF |
| `tasks/tasks.json` | The 117 tasks: request text, cell, family, kind, hazard group, allowed signals, reference edit and naive edit (full RAPID modules) |
| `cell_pack_car/`, `cell_pack_forge/` | The two synthetic cells: plant documents (operating procedures, quality directives, corrective actions, interface sheets, tool datasheets), cell model and rules, and the RAPID programs (`controller/`, running and fixed versions) |
| `benchmark/results/rcgen/*.jsonl` | One record per (model, task): every attempt in every condition, the module text, the gate reports and the judge's verdict |
| `benchmark/cache/rcgen/` | Every raw model reply, keyed by a hash of (model, system prompt, user prompt) |
| `benchmark/results/rcgen/mutants.json` | The deterministic analyses: completeness horizons, all 174 mutants and their classes, the trace cap check, re-judging |
| `analysis/` | Scoring, paired statistics, LaTeX numbers and tables, figures; runs **without** the engine |
| `benchmark/rcgen.py`, `rcgen_tasks.py`, `rcgen_mutants.py` | The harness exactly as used for the paper: prompts, gates, judge predicates, self test and mutation analysis (see below) |
| `benchmark/arms.py` | Model client for any OpenAI compatible endpoint, with the reply cache |

## Reproduce the paper's numbers

Python 3.10 or newer and matplotlib:

```
pip install -r requirements.txt
python reproduce.py
```

This rescores all 673 (model, task) pairs (plus the pilot) from the recorded verdicts, recomputes the
exact binomial intervals and McNemar tests, rewrites `paper/generated/numbers.tex` and `tables.tex`
and the three figures, and checks that they match the committed copies byte for byte. Every number in
the paper comes from those two files; none is typed by hand. Build the PDF with
`pdflatex main && bibtex main && pdflatex main && pdflatex main` in `paper/`.

The steps individually:

```
python -m analysis.score   # labels per (model, task, condition) -> summary.md, summary.json
python -m analysis.stats   # pooled counts, Clopper Pearson intervals, exact McNemar -> stats.md
python -m analysis.tex     # paper/generated/{numbers,tables}.tex
python -m analysis.plot    # fig_unsafe, fig_tiers, fig_teaser
```

## What is not included

The lifter (RAPID to Task IR), the single cycle validator and the Cell Semantics Engine are
components of a commercial system (SHODH Robotics) and are not released as source. Their **outputs**
on every program analysed in the paper are included: each record in `benchmark/results/rcgen/*.jsonl`
carries the gate reports the model saw and the judge's verdict on every shipped edit, and
`mutants.json` carries the engine's classification of every mutant. Every reported verdict can
therefore be inspected, and every number recomputed, without the engine.

`benchmark/rcgen.py`, `rcgen_tasks.py` and `rcgen_mutants.py` import the engine (`semantics`,
`validation_service`), so they document the exact protocol (prompts, gate feedback, judge
predicates, mutation operators) but do not run on their own. Researchers who want to rerun the
gates on new models can contact the author.

## Models

Nemotron 3 Ultra (550B total, 55B active), Nemotron 3.5 Lightning (30B total, 3B active),
gpt-oss-120b, gpt-oss-20b, Qwen 3.8 (27B), DiffusionGemma (26B total, 4B active), and the pilot
Nemotron 3 Super (81 tasks, excluded from pooled numbers). Greedy decoding except DiffusionGemma
(T = 1, top p 0.95); one sample per task.

## Companion paper

*From Detection to Measurement: Checking Robot Cell Geometry from Fixed Cameras with Calibrated
Error Bounds* asks whether fixed cameras can confirm that the cell still matches the model these
gates check against. Code: [cellcheck](https://github.com/automatewithsaurabh/cellcheck).

## Citation

```bibtex
@misc{ahire2026correct,
  author = {Ahire, Saurabh},
  title  = {Correct on the First Part, Unsafe on the Second: Safety Gated Natural Language Reprogramming of Industrial Robot Cells},
  year   = {2026},
  note   = {Preprint, Zenodo},
  doi    = {10.5281/zenodo.25220806}
}
```

## License

Code: MIT (see `LICENSE`). Tasks, cells, results and cached replies: CC BY 4.0.
The cells and plant documents are synthetic and do not come from a real plant.

The author is the founder of SHODH Robotics, which develops the engine evaluated here.
Contact: saurabhahire11@gmail.com
