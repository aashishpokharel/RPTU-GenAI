# Overleaf-ready report

`report.tex` is the two-page report for Assignment 1. It needs no files beyond the
LaTeX packages that ship with Overleaf (pdfLaTeX, TeX Live 2023+).

1. Create a blank Overleaf project and upload `report.tex` (or paste its contents into `main.tex`).
2. The title block is filled in (name, student ID, repo URL) -- change it if you fork the project.
3. Compile with pdfLaTeX (default). No bibliography or external assets are used.

Notes:

- Typography is deliberately plain: 10 pt Latin Modern, 2.2 cm margins, indented
  paragraphs and bold black headings -- i.e. no `\tiny`/`\scriptsize` body text.
  Both tables are `\footnotesize`; the title block uses `\small`.
- The report is written like a conference paper: it contains no source paths, file
  names, function names or database identifiers. Prompts are described in Table 1
  (role, instruction, worked examples, input, answer) rather than shown as a code
  listing, and model output fields are named in italics (`methodological
  disagreement`) instead of their internal slugs. The complete prompt texts and raw
  responses live in `prompt/pair_N_{zero,two}_shot/README.md` and
  `results/modified_prompt/` in this repository, which the paper points to as "released
  with the code".
- Every number in Table 2 and in the results paragraph is derived from
  `results/modified_prompt/pair_*_shot.json` and the judgements in
  `results/modified_prompt/README.md`. Table 2 groups its two `Match` sub-columns
  (conflict type, explanation) under one header and adds a five-point `Explanation
  score` per run (5/5/5/2/0/0 = 17/30); the explanation match counts pair 2 two-shot
  as `partial`, which is why the column reads 4/6 rather than 3/6.
- The layout targets two pages (~1.88 pages when estimated from the source). If your
  TeX distribution renders it longer, shorten the worked-examples row of Table 1 or the
  last paragraph of the failure-analysis section first; the paper pairs, both tables and
  the results paragraph must stay complete. If it renders shorter and you want a fuller
  second page, the cheapest additions are the six-type definitions as a short itemised
  list and a gold/predicted conflict-type pair of columns in Table 2 (the values are in
  `results/modified_prompt/README.md`).
