# Overleaf-ready report

`report.tex` is the two-page report for Assignment 1. It needs no files beyond the
LaTeX packages that ship with Overleaf (pdfLaTeX, TeX Live 2023+).

1. Create a blank Overleaf project and upload `report.tex` (or paste its contents into `main.tex`).
2. Replace the two placeholders in the title block: `[Your Full Name]` and `[Student ID]`. The repo URL is already filled in.
3. Compile with pdfLaTeX (default). No bibliography or external assets are used.

Notes:

- Typography is deliberately plain: 10 pt Latin Modern, 2.2 cm margins, indented
  paragraphs and bold black headings -- i.e. no `\tiny`/`\scriptsize` body text.
  The prompt block is the only `\small` text and Table 1 the only `\footnotesize`.
- The prompting section shows the prompt **structure** (`<role>`, `<system instr.>`,
  `<few-shot>`, `<question>`, `<expected answer>`) instead of the full text; the complete
  prompts are in `prompt/pair_N_{zero,two}_shot/README.md`.
- Every number in Table 1 and in the results paragraph is derived from
  `results/modified_prompt/pair_*_shot.json` and the judgements in
  `results/modified_prompt/README.md`. Table 1 groups its two `Match` sub-columns
  (conflict type, explanation) under one header and adds an `Explanation score`
  of verifiable explanation sentences per run (out of three), which sums to the
  archived 17/18.
- The layout targets two pages (~1.94 pages when estimated from the source). If your
  TeX distribution renders it longer, shorten the `<few-shot>` lines of the prompt
  block or the last paragraph of the failure-analysis section first; the paper pairs,
  the table and the results paragraph must stay complete. If it renders shorter and you
  want a fuller second page, the cheapest additions are the six-type definitions as a
  short itemised list and a gold/predicted `conflict_type` column pair (the values are
  in `results/modified_prompt/README.md`).
