# Results — modified prompt (mandatory `conflict_type`)

Snapshot of the run that used the **rewritten prompts**: the six-type definitions
table is embedded in the instruction block and `conflict_type` is mandatory, so
the model must always commit to one of the six disagreement types (no empty
object, no `"none"`, no `"Insufficient evidence"`, no `"N/A"`).

```bash
python src/run_prompting.py --out-dir results/modified_prompt   # what produced this folder
```

| Setting | Value |
| --- | --- |
| Batch timestamp | `2026-12-07T21:02:35+00:00` |
| Provider / model | `deepseek` / `deepseek-chat`, JSON mode |
| Temperature | `0.0` |
| Max tokens | `-` (provider default) |
| Section | `Abstract` |
| Examples (two-shot) | the other two pairs, leave-one-out, `Abstract` excerpts |
| Tokens (prompt / completion) | 10 419 / 1 054 for the six runs |

## Runs

| Pair | Strategy | Returned `conflict_type` | Gold | Match | Claim overlap | Explanation sentences | Warnings |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `pair_1` | zero-shot | `methodological_disagreements` | `methodological_disagreements` | yes | 0.138 | 3 | none |
| `pair_1` | two-shot | `methodological_disagreements` | `methodological_disagreements` | yes | 0.176 | 3 | none |
| `pair_2` | zero-shot | `contradictory_results` | `contradictory_results` | yes | 0.077 | 3 | none |
| `pair_2` | two-shot | `methodological_disagreements` | `contradictory_results` | no | 0.138 | 3 | none |
| `pair_3` | zero-shot | `methodological_disagreements` | `definition_scope_mismatch` | no | 0.174 | 3 | none |
| `pair_3` | two-shot | `methodological_disagreements` | `definition_scope_mismatch` | no | 0.190 | 3 | none |

**Accuracy: 3/6.** Every answer is complete: 0 `answer_empty`, 0 warnings, all
six `conflict_type` values valid members of the table, every explanation 3
sentences. Each run succeeded on the first API attempt.

### Judged correctness (not only the label match)

| Measure | Count |
| --- | --- |
| Answers fully true (right type + accurate claim + faithful explanation) | **3 / 6** |
| Types equal to gold | 3 / 6 |
| Claims substantively correct | 5 / 6 (4 / 6 phrased as an assertion) |
| Explanation sentences traceable to the supplied excerpt | 17 / 18 (94%) |
| Explanations that justify the label they chose | 4 / 6 |
| Rubric sum (type + claim + explanation) | 13 / 18 (~72%) |

### Explanation rubric (five-point, per run)

| Pair | Strategy | Explanation score | Explanation match |
| --- | --- | --- | --- |
| `pair_1` | zero-shot | 5 | yes |
| `pair_1` | two-shot | 5 | yes |
| `pair_2` | zero-shot | 5 | yes |
| `pair_2` | two-shot | 2 | partial |
| `pair_3` | zero-shot | 0 | no |
| `pair_3` | two-shot | 0 | no |
| **Overall** | | **17 / 30** | **4 / 6** |

Five points for a run mean the explanation is verifiable in the excerpt *and*
isolates the gold conflict; 2 means it is largely verifiable but describes a
different difference; 0 means it argues something the gold label does not name.
Split by strategy: zero-shot **10 / 15** against two-shot **7 / 15**, and type
match 2/3 against 1/3. Both `pair_3` explanations score 0 because they explain
the papers' differing attack setups — true of the abstracts, but not the
`definition_scope_mismatch` the gold label records.

All three errors sit in the final inference sentence, never in the evidence
sentences: `methodological_disagreements` is over-predicted (4 of 6 answers) and
absorbs both `definition_scope_mismatch` cases, where the papers differ in what
counts as a privacy leak (duplicated sequences vs. PII) rather than in method.

### Rerun check (same prompts, 2026-12-07T21:25:37+00:00)

The batch was repeated with the identical prompts and settings. Every contract
check held again — 6/6 runs `ok`, 1 API attempt each, 0 `answer_empty`,
0 warnings, all six `conflict_type` values valid, explanations 3–4 sentences
(within the 2–4 range) — but one label moved, so the type accuracy was **2/6**:

| Pair | Strategy | First batch | Rerun |
| --- | --- | --- | --- |
| `pair_1` | zero-shot | `methodological` ✓ | `methodological` ✓ |
| `pair_1` | two-shot | `methodological` ✓ | `methodological` ✓ |
| `pair_2` | zero-shot | `contradictory` ✓ | `methodological` ✗ |
| `pair_2` | two-shot | `methodological` ✗ | `methodological` ✗ |
| `pair_3` | zero-shot | `methodological` ✗ | `methodological` ✗ |
| `pair_3` | two-shot | `methodological` ✗ | `methodological` ✗ |

Five of six labels are unchanged and `methodological_disagreements` is chosen in
4 of 6 answers in both batches, so the pull towards that class is systematic, not
noise. The claims stayed substantively correct in 6/6 answers, which places every
remaining error on the taxonomy boundary rather than on evidence handling.

## Contents

```
results/modified_prompt/
├── README.md                  # this file
├── results.json               # batch record: settings, prompts_dir, all six runs
├── pair_1_zero_shot.json      # one record per run (answer, gold, metrics, usage)
├── pair_1_two_shot.json
├── pair_2_zero_shot.json
├── pair_2_two_shot.json
├── pair_3_zero_shot.json
└── pair_3_two_shot.json
```

The exact prompts used are versioned at the repository root, in
`prompt/<pair>_<strategy>/README.md` (each README *is* the prompt, verbatim), and
every record points at its own file through `prompt_file`. Together with the
inputs the script reads (`papers/<pair>/README.md`, `gold_labels/<pair>/labels.json`)
this reproduces the batch:

```bash
python src/run_prompting.py --out-dir results/modified_prompt
```

Without `--out-dir` the script writes to `results/last_run/` instead, so a fresh
run never overwrites this snapshot.

The prompts were left untouched after this batch, so re-running with the same
settings reproduces these files (DeepSeek at temperature 0 is close to, but not
exactly, deterministic — expect occasional label flips at the
`methodological` / `contradictory` / `definition-scope` boundaries).
