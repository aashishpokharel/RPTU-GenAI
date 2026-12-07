# RPTU-GenAI — Assignment 1: Detecting Scientific Conflicts with Prompting

Course assignment for *Engineering with Generative AI* (WS 2026/27),
RPTU Kaiserslautern-Landau.

Three pairs of arXiv papers that disagree with each other are classified with an
LLM into one of six disagreement types, once **zero-shot** and once **two-shot**
(two labelled examples, leave-one-out). The full write-up is
[`report/report.tex`](report/report.tex) (two pages, pdfLaTeX).

## Result

| Strategy | Exact conflict-type matches | Short version |
| --- | --- | --- |
| zero-shot | **2 / 3** | follows the evidence in the abstracts |
| two-shot | **1 / 3** | pulls towards `methodological_disagreements`, the class of the worked example |

Across both strategies: 3/6 labels correct, 5/6 claims correct, 17/18 explanation
sentences verifiable in the supplied abstracts. The errors are at the taxonomy
boundary, not in evidence handling — `methodological_disagreements` absorbs both
`definition_scope_mismatch` cases. A rerun reproduced the same 4/6 pull, so it is
a label prior rather than sampling noise. Judged per-run scores:
[`results/modified_prompt/README.md`](results/modified_prompt/README.md).

## Layout

```
Assignment/                 assignment sheet
papers/pair_N/              the two paper excerpts per pair (README.md) + PDFs
gold_labels/pair_N/         hand labels: conflict_type, claim, evidence pointers
prompt/pair_N_<strategy>/   the exact prompt of every run (README.md *is* the prompt)
src/run_prompting.py        builds prompts, calls the model, scores the answer
src/main.py                 small single-call demo / connector smoke test
results/modified_prompt/    archived batch: 6 run records, results.json, judged README
report/                     two-page LaTeX report and its build notes
```

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
printf 'DEEPSEEK_API_KEY=sk-...\n' > .env      # never committed
```

## Reproduce

```bash
python src/run_prompting.py --dry-run                       # write the prompts only
python src/run_prompting.py --out-dir results/modified_prompt
```

Without `--out-dir` the run writes to `results/last_run/`, so re-running never
overwrites the archived batch. DeepSeek at `temperature 0.0` is close to, but not
exactly, deterministic: expect the occasional label flip at the
`methodological` / `contradictory` / `definition_scope` boundaries.

## Report

`report/report.tex` compiles with pdfLaTeX on Overleaf as-is (no bibliography, no
external assets). Two placeholders remain in the title block — name/student ID
and the repository URL. Build notes: [`report/README.md`](report/README.md).
