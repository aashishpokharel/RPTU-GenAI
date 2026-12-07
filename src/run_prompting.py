#!/usr/bin/env python3
"""Run the zero-shot and two-shot prompting strategies on the three paper pairs.

For every (pair, strategy) combination the script

1. loads the two paper excerpts from ``papers/<pair>/README.md`` (and checks the
   Paper A / Paper B order against ``gold_labels/<pair>/labels.json``),
2. builds the prompt with :mod:`utils.prompts` and saves it as
   ``prompt/<pair>_<strategy>/README.md`` (written by :mod:`utils.prompt_files`),
   so the exact prompt of every run is versioned next to the code. The two-shot
   prompt embeds the **other two pairs** (same section) together with their gold
   answers, so the pair being classified never appears in its own examples
   (leave-one-out); ``--example-section`` controls which section the examples are
   taken from,
3. sends it to the configured LLM (DeepSeek by default) in JSON mode,
4. post-processes the response with :func:`utils.postprocess.postprocess_answer`
   (JSON recovery, field cleaning, category canonicalisation, gold comparison).
   ``conflict_type`` is mandatory in the prompt, so a missing/refused category is
   flagged as a warning and counts as a wrong answer instead of an empty result,
5. stores the answer in ``results/last_run/<pair>_<strategy>.json`` and collects
   every run in ``results/last_run/results.json``; keep a batch worth reporting by
   copying that folder to ``results/<prompt version>/``.

Examples
--------
    python src/run_prompting.py --dry-run             # build + save prompts only
    python src/run_prompting.py                       # all pairs, both strategies
    python src/run_prompting.py --pair pair_1         # one pair, both strategies
    python src/run_prompting.py --strategy two_shot   # all pairs, one strategy
    python src/run_prompting.py --section Introduction
    python src/run_prompting.py --section Abstract --example-section Conclusion
    python src/run_prompting.py --mock                # plumbing test, no API call
    python src/run_prompting.py --out-dir results/modified_prompt   # refresh a kept batch
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SRC_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SRC_DIR.parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from main import load_environment, mask_secret  # noqa: E402  (owns the .env handling)
from utils.connectors import get_connector  # noqa: E402
from utils.deepseek_connector import parse_json_response  # noqa: E402
from utils.papers import SECTIONS, available_pairs, load_pair  # noqa: E402
from utils.postprocess import postprocess_answer  # noqa: E402
from utils.prompt_files import DEFAULT_PROMPTS_DIR, save_prompt_readme  # noqa: E402
from utils.prompts import (  # noqa: E402
    available_strategies,
    build_prompt,
    build_worked_examples,
)

DEFAULT_OUT_DIR = PROJECT_ROOT / "results" / "last_run"

#: Canned answer used by ``--mock`` so the pipeline can be tested without a key.
MOCK_ANSWER = json.dumps(
    {
        "conflicting_claim": "Mock claim: replace this by a real API call.",
        "conflict_type": "Contradictory results",
        "explanation": "This is the offline mock answer used to test the plumbing. "
        "It is not a model prediction and must not be reported as one.",
    },
    ensure_ascii=False,
)


class MockConnector:
    """Stand-in for the real connector when ``--mock`` is used (no API call)."""

    name = "mock"
    model = "mock"
    base_url = "-"
    api_key = "-"

    def __init__(self) -> None:
        self.last_usage: Dict[str, Any] = {}

    def chat(self, messages: Sequence[Dict[str, Any]], **kwargs: Any) -> str:
        return MOCK_ANSWER

    def complete(self, prompt: str, **kwargs: Any) -> str:
        return MOCK_ANSWER

    def chat_json(self, messages: Sequence[Dict[str, Any]], **kwargs: Any) -> Dict[str, Any]:
        return parse_json_response(MOCK_ANSWER)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run_prompting.py",
        description="Run the zero-shot and two-shot conflict-detection prompts on the paper pairs.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--pair",
        dest="pairs",
        action="append",
        choices=available_pairs(),
        help="pair folder to run (repeatable); default: all pairs",
    )
    parser.add_argument(
        "--strategy",
        dest="strategies",
        action="append",
        choices=available_strategies(),
        help="prompting strategy to run (repeatable); default: all strategies",
    )
    parser.add_argument(
        "--section",
        default="Abstract",
        choices=SECTIONS,
        help="which transcribed section of the papers to send",
    )
    parser.add_argument(
        "--example-section",
        default=None,
        choices=SECTIONS,
        help="section used for the two-shot worked examples (default: --section)",
    )
    parser.add_argument("--provider", default=None, help="connector to use (default: $LLM_PROVIDER)")
    parser.add_argument("--model", default=None, help="override the provider's default model")
    parser.add_argument("--temperature", type=float, default=0.0, help="sampling temperature")
    parser.add_argument("--max-tokens", type=int, default=None, help="cap on generated tokens")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="folder for the per-run JSON and results.json (default: results/last_run/)",
    )
    parser.add_argument(
        "--prompts-dir",
        type=Path,
        default=DEFAULT_PROMPTS_DIR,
        help="folder for the prompt READMEs (default: prompt/)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="build and save the prompts only; no API call",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="use a canned answer instead of the API (pipeline test, not a result)",
    )
    return parser


def _display_path(path: Path) -> str:
    """Path relative to the project root when possible, absolute otherwise."""
    try:
        return str(path.resolve().relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def example_block_for(pair, example_pool: Dict[str, Any]) -> Tuple[str, List[str]]:
    """Two-shot examples for ``pair``: every *other* pair, in folder order.

    Returns the rendered block and the keys of the pairs used as examples, so the
    record shows which gold answers the model was shown.
    """
    others = [example_pool[key] for key in sorted(example_pool) if key != pair.key]
    return build_worked_examples(others), [other.key for other in others]


def run_one(
    pair,
    strategy: str,
    connector,
    prompts_dir: Path,
    temperature: float,
    max_tokens: Optional[int],
    worked_examples: Optional[str] = None,
    example_pairs: Sequence[str] = (),
) -> Dict[str, Any]:
    """Build the prompt, save it as a README, call the model and return one record."""
    prompt = build_prompt(
        strategy,
        pair.paper_a,
        pair.paper_b,
        worked_examples if strategy == "two_shot" else None,
    )

    # The complete prompt is saved as ``prompt/<pair>_<strategy>/README.md``, one
    # file per (pair, strategy), so every reported number has its prompt next to
    # the code.
    prompt_path = save_prompt_readme(prompts_dir, prompt, pair.key, strategy)

    record: Dict[str, Any] = {
        **pair.as_metadata(),
        "strategy": strategy,
        "provider": connector.name,
        "model": connector.model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "example_pairs": list(example_pairs) if strategy == "two_shot" else [],
        "prompt_file": _display_path(prompt_path),
        "prompt_chars": len(prompt),
        "answer": None,
        "answer_raw": "",
        "error": None,
    }

    messages = [{"role": "user", "content": prompt}]
    try:
        raw = connector.chat(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
        )
    except Exception as exc:  # network error, bad key, rate limit, ...
        record["error"] = f"{type(exc).__name__}: {exc}"
        return record

    record["answer_raw"] = raw
    processed = postprocess_answer(raw, gold_label=pair.labels)
    record["answer"] = None if processed["error"] else processed["answer"]
    for key, value in processed.items():
        if key not in ("answer", "error"):
            record[key] = value
    record["error"] = processed["error"]
    record["usage"] = getattr(connector, "last_usage", {}) or {}
    record["api_attempts"] = getattr(connector, "last_attempts", 0)
    return record



def print_summary(runs: List[Dict[str, Any]]) -> None:
    """Print the per-run outcome as a fixed-width table on stdout."""
    header = (
        f"{'pair':<8} {'strategy':<11} {'conflict_type':<29} {'gold':<30} "
        f"{'match':<6} {'overlap':>7} {'warn':>4}"
    )
    print(header)
    print("-" * len(header))
    for run in runs:
        if run.get("error"):
            print(f"{run['pair']:<8} {run['strategy']:<11} ERROR: {run['error'][:70]}")
            continue
        match = run.get("conflict_type_match")
        predicted = run.get("conflict_type_normalised") or "(missing)"
        print(
            f"{run['pair']:<8} {run['strategy']:<11} "
            f"{predicted:<29} "
            f"{run.get('gold_conflict_type', '-'):<30} "
            f"{'yes' if match else 'no':<6} "
            f"{run.get('claim_overlap', 0.0):>7.3f} "
            f"{len(run.get('warnings') or []):>4}"
        )

    empty = [run for run in runs if run.get("answer_empty")]
    if empty:
        print(
            f"\n(missing) = empty fields in the answer ({len(empty)} of {len(runs)} "
            "runs); the prompt makes conflict_type mandatory, so those runs are "
            "contract violations and count as wrong"
        )

    flagged = [run for run in runs if run.get("warnings")]
    if flagged:
        print("\nwarnings from post-processing:")
        for run in flagged:
            for warning in run["warnings"]:
                print(f"  {run['pair']} / {run['strategy']}: {warning}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    pairs = args.pairs or available_pairs()
    strategies = args.strategies or available_strategies()
    out_dir: Path = args.out_dir
    prompts_dir: Path = args.prompts_dir
    prompts_dir.mkdir(parents=True, exist_ok=True)

    example_section = args.example_section or args.section

    # Load the pairs that will be classified first: a title mismatch should fail
    # before anything is sent.
    loaded = []
    for key in pairs:
        try:
            loaded.append(load_pair(key, args.section))
        except Exception as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1

    # The two-shot examples are the other pairs, so every pair has to be loaded
    # even when only one of them is run.
    example_pool: Dict[str, Any] = (
        {pair.key: pair for pair in loaded} if example_section == args.section else {}
    )
    for key in available_pairs():
        if key in example_pool:
            continue
        try:
            example_pool[key] = load_pair(key, example_section)
        except Exception as exc:
            print(f"error: cannot load the {key} examples: {exc}", file=sys.stderr)
            return 1

    if "two_shot" in strategies and len(example_pool) < 3:
        print(
            "error: two_shot needs exactly two *other* pairs as worked examples, "
            f"but only {len(example_pool)} pair(s) are available",
            file=sys.stderr,
        )
        return 1

    if args.dry_run:
        for pair in loaded:
            for strategy in strategies:
                worked = (
                    example_block_for(pair, example_pool)[0]
                    if strategy == "two_shot"
                    else None
                )
                prompt = build_prompt(strategy, pair.paper_a, pair.paper_b, worked)
                path = save_prompt_readme(prompts_dir, prompt, pair.key, strategy)
                print(f"{pair.key:<8} {strategy:<11} {len(prompt):>6} chars -> {path}")
        print("dry run   : prompts written, no request sent")
        return 0

    if args.mock:
        connector = MockConnector()
        print("mock mode : canned answers, no API call - not a result", file=sys.stderr)
    else:
        for path in load_environment():
            print(f"env file  : {path}", file=sys.stderr)
        connector_kwargs = {"model": args.model} if args.model else {}
        try:
            connector = get_connector(args.provider, **connector_kwargs)
        except Exception as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print(
            f"provider  : {connector.name} | model: {connector.model} | "
            f"api_key: {mask_secret(connector.api_key)}",
            file=sys.stderr,
        )

    # The run folder is only created once something is actually written, so a
    # ``--dry-run`` leaves nothing behind but the prompt files.
    out_dir.mkdir(parents=True, exist_ok=True)

    runs: List[Dict[str, Any]] = []
    for pair in loaded:
        for strategy in strategies:
            worked, example_pairs = (
                example_block_for(pair, example_pool) if strategy == "two_shot" else (None, [])
            )
            run = run_one(
                pair,
                strategy,
                connector,
                prompts_dir,
                args.temperature,
                args.max_tokens,
                worked,
                example_pairs,
            )
            runs.append(run)

            run_path = out_dir / f"{pair.key}_{strategy}.json"
            run_path.write_text(
                json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            status = "error" if run["error"] else (
                "incomplete answer" if run.get("answer_empty") else "ok"
            )
            examples = (
                f" (examples: {', '.join(run['example_pairs'])})"
                if run.get("example_pairs")
                else ""
            )
            print(f"{pair.key} / {strategy}: {status}{examples} -> {run_path}", file=sys.stderr)

    results = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "provider": connector.name,
        "model": connector.model,
        "section": args.section,
        "example_section": example_section,
        "temperature": args.temperature,
        "mock": bool(args.mock),
        "pairs": pairs,
        "strategies": strategies,
        "prompts_dir": _display_path(prompts_dir),
        "runs": runs,
    }
    results_path = out_dir / "results.json"
    results_path.write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print()
    print_summary(runs)
    print(f"\nwrote {results_path}")

    failed = [run for run in runs if run["error"]]
    if failed:
        print(f"{len(failed)} of {len(runs)} runs failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

