"""The two prompting strategies used to detect scientific conflicts.

Both strategies are built from the *same* instruction block; they differ only in
whether two worked examples are put in front of the input:

``zero_shot``
    The instruction block, then ``Paper A`` / ``Paper B``, then the output
    requirements - exactly the prompt as written in the report.

``two_shot``
    The same instruction block and the same output requirements, with two
    worked examples inserted between the instructions and the real input.

The worked examples are **the other two paper pairs of this project**: their
``Abstract`` / ``Conclusion`` excerpts exactly as sent to the model, plus the
reference answer from ``gold_labels/pair_N/labels.json``. The pair that is being
classified never appears in its own examples (leave-one-out), so the example set
changes from pair to pair - which is also why the prompt is built per pair rather
than being a fixed template.

Usage::

    from utils.prompts import build_worked_examples, build_prompt

    prompt = build_prompt("zero_shot", paper_a_text, paper_b_text)
    examples = build_worked_examples([other_pair_1, other_pair_2])
    prompt = build_prompt("two_shot", paper_a_text, paper_b_text, worked_examples=examples)
"""

from __future__ import annotations

import json
import re
from string import Template
from typing import Any, Dict, List, Optional, Sequence, Tuple

# The categories offered to the model, in the order of the assignment table,
# with the one-line meaning the prompt has to show for each of them.
CATEGORY_DEFINITIONS: Dict[str, str] = {
    "Contradictory results": "The studies report opposing findings for the same question.",
    "Methodological disagreement": (
        "Differences in methods, data, or experimental setups lead to different conclusions."
    ),
    "Replication failure": "A later study cannot reproduce a result reported by an earlier study.",
    "Definition / scope mismatch": (
        "The apparent conflict may come from different definitions, populations, or conditions."
    ),
    "Effect-size disagreement": (
        "Both studies find an effect in the same direction but estimate very different magnitudes."
    ),
    "Outdated information": "A claim from an earlier paper is challenged by more recent evidence.",
}

DISPLAY_CATEGORIES: Tuple[str, ...] = tuple(CATEGORY_DEFINITIONS)

#: The six disagreement types as a Markdown table, inserted into the prompt.
CATEGORY_TABLE = "\n".join(
    ["| Disagreement type | What it means |", "| --- | --- |"]
    + [f"| {name} | {meaning} |" for name, meaning in CATEGORY_DEFINITIONS.items()]
)

# Gold labels use snake_case codes (``methodological_disagreements``,
# ``definition_scope_mismatch``, ...), the prompt uses display names. Both - plus
# the usual singular/plural variants - are mapped onto the gold-label code so
# that a model answer can be compared with ``labels.json``.
_CATEGORY_ALIASES: Dict[str, str] = {
    "contradictory_result": "contradictory_results",
    "contradictory_results": "contradictory_results",
    "methodological_disagreement": "methodological_disagreements",
    "methodological_disagreements": "methodological_disagreements",
    "replication_failure": "replication_failure",
    "definition_scope_mismatch": "definition_scope_mismatch",
    "effect_size_disagreement": "effect_size_disagreement",
    "outdated_information": "outdated_information",
}


def normalise_conflict_type(value: str) -> str:
    """Return the snake_case code for a category name, e.g. ``'Contradictory results'`` -> ``'contradictory_results'``.

    Unknown values are kept (normalised to snake_case) instead of being dropped,
    so that a hallucinated category stays visible in the results.
    """
    slug = re.sub(r"[^a-z0-9]+", "_", (value or "").strip().lower()).strip("_")
    return _CATEGORY_ALIASES.get(slug, slug)


# --------------------------------------------------------------------------- #
# Instruction block - identical for both strategies (verbatim as in the report)
# --------------------------------------------------------------------------- #
TASK_INSTRUCTIONS = f"""You are a research assistant tasked with identifying substantive disagreements between two scientific papers based exclusively on the text provided to you.

**Strict context restriction:**

You must use ONLY the content explicitly provided in the Paper A and Paper B sections below.

- Do not search for, retrieve, or access the original papers.
- Do not use external sources, prior knowledge, or information from your training data about these publications.
- Do not assume knowledge of the papers beyond the supplied text.
- Do not fill gaps using information that is not explicitly stated in the provided content.

**Your task:**

1. Identify the main claim on which Paper A and Paper B disagree, using only the supplied content.
2. Determine whether the disagreement is substantive rather than merely a difference in terminology or presentation.
3. Classify the disagreement using exactly one of the six disagreement types in this table. `conflict_type` must always be one of these six values:

{CATEGORY_TABLE}

4. Explain the disagreement in 2\u20134 sentences. Every statement in the explanation must be supported by the supplied text.
5. Always commit to one type. If the supplied text points at the disagreement only indirectly, choose the closest type and state in the explanation which part of the text led you to it. Never refuse and never leave a field empty: the answer always consists of a claim, one of the six types, and an explanation.

**Decision rule:** A disagreement exists when both texts make incompatible assertions about the same thing - the same task, dataset, benchmark, population or mechanism. Evaluating the same benchmark with opposite conclusions, criticising an approach the other text endorses, or explaining the same phenomenon in incompatible ways is already a disagreement, and the task is to label it with the type that fits best. The two papers need not discuss each other directly: even when they only address the same problem from different angles, compare the two positions and choose the closest of the six types."""

INPUT_BLOCK = """**Input:**

Paper A:
$paper_a

Paper B:
$paper_b"""

OUTPUT_REQUIREMENTS = """**Output requirements:**

Return one JSON object and nothing else: no Markdown, no code fence, no sentence before or after the object. All three keys must always be present, in this order:

{
  "conflicting_claim": "The main claim on which the papers disagree, based exclusively on the supplied text.",
  "conflict_type": "Exactly one of the six disagreement types from the table.",
  "explanation": "A 2\u20134 sentence explanation supported exclusively by the supplied content."
}

- "conflicting_claim" is the claim itself, not a description of the task and not a statement that the texts are unclear.
- "conflict_type" is mandatory and is copied from the table, spelled exactly as written there. It is never empty, never "Insufficient evidence", "none" or "N/A", and never a category that is not in the table.
- "explanation" says which parts of the supplied text support the chosen type and must stay between 2 and 4 sentences.

No field may be left empty or set to null."""

# --------------------------------------------------------------------------- #
# Worked examples (two-shot strategy only) - the other two pairs + gold answers
# --------------------------------------------------------------------------- #
EXAMPLE_TEMPLATE = Template(
    """**Example $index**

Paper A:
$paper_a

Paper B:
$paper_b

Answer:
$answer"""
)

WORKED_EXAMPLES_INTRO = (
    "**Worked examples:**\n\n"
    "The two examples below show the expected behaviour. Each one is a different "
    "pair of papers on another topic, followed by the reference answer for that "
    "input. Use them only to see the format and the level of evidence expected - "
    "your answer must be derived from the Paper A / Paper B text further below."
)

#: Fields a worked example needs from ``gold_labels/<pair>/labels.json``.
ANSWER_FIELDS = ("conflicting_claim", "conflict_type", "explanation")


def display_category(code: str) -> str:
    """``'methodological_disagreements'`` -> ``'Methodological disagreement'``."""
    slug = normalise_conflict_type(code)
    for name in DISPLAY_CATEGORIES:
        if normalise_conflict_type(name) == slug:
            return name
    return code


def build_example_answer(labels: Dict[str, Any]) -> Dict[str, str]:
    """The JSON answer of a worked example, taken from the gold label."""
    missing = [field for field in ANSWER_FIELDS if not str(labels.get(field, "")).strip()]
    if missing:
        raise ValueError(
            f"Gold label is missing {', '.join(missing)}; cannot build a worked example"
        )
    return {
        "conflicting_claim": str(labels["conflicting_claim"]).strip(),
        "conflict_type": display_category(str(labels["conflict_type"])),
        "explanation": str(labels["explanation"]).strip(),
    }


def format_example(index: int, paper_a: str, paper_b: str, labels: Dict[str, Any]) -> str:
    """Render one worked example: the two excerpts plus their gold JSON answer."""
    return EXAMPLE_TEMPLATE.substitute(
        index=index,
        paper_a=paper_a.strip(),
        paper_b=paper_b.strip(),
        answer=json.dumps(build_example_answer(labels), indent=2, ensure_ascii=False),
    )


def build_worked_examples(
    examples: Sequence[Any],
    intro: str = WORKED_EXAMPLES_INTRO,
) -> str:
    """Assemble the two-shot block from the *other* paper pairs.

    ``examples`` are pair objects exposing ``paper_a``, ``paper_b`` and
    ``labels`` (:class:`utils.papers.PaperPair`); exactly two are required and
    the caller must exclude the pair that is being classified.
    """
    if len(examples) != 2:
        raise ValueError(
            "The two-shot strategy needs exactly two other pairs as worked examples, "
            f"got {len(examples)}"
        )
    blocks = [
        format_example(index, example.paper_a, example.paper_b, example.labels)
        for index, example in enumerate(examples, start=1)
    ]
    return intro + "\n\n" + "\n\n".join(blocks)


# --------------------------------------------------------------------------- #
# Prompt templates
# --------------------------------------------------------------------------- #
ZERO_SHOT_TEMPLATE = Template(f"{TASK_INSTRUCTIONS}\n\n{INPUT_BLOCK}\n\n{OUTPUT_REQUIREMENTS}")

STRATEGIES: Dict[str, Dict[str, Any]] = {
    "zero_shot": {
        "template": ZERO_SHOT_TEMPLATE,
        "description": "Instructions + Paper A / Paper B + output requirements (no examples).",
    },
    "two_shot": {
        # Assembled per pair: the examples are the *other* two pairs, so there is
        # no single template to fill in (see build_worked_examples).
        "template": None,
        "description": "Same prompt as zero_shot with two worked examples before the "
        "input: the other two paper pairs and their gold answers.",
    },
}


def available_strategies() -> List[str]:
    """Names of the supported prompting strategies."""
    return list(STRATEGIES)


def build_prompt(
    strategy: str,
    paper_a: str,
    paper_b: str,
    worked_examples: Optional[str] = None,
) -> str:
    """Build the prompt of ``strategy`` for one pair of excerpts.

    ``worked_examples`` is required by ``two_shot`` and ignored by ``zero_shot``,
    so passing it by accident cannot change the zero-shot prompt.
    """
    key = strategy.strip().lower().replace("-", "_")
    if key not in STRATEGIES:
        raise ValueError(
            f"Unknown strategy {strategy!r}. Available: {', '.join(available_strategies())}"
        )

    if key == "zero_shot":
        return ZERO_SHOT_TEMPLATE.substitute(paper_a=paper_a.strip(), paper_b=paper_b.strip())

    if not (worked_examples or "").strip():
        raise ValueError(
            "The two-shot strategy needs the worked examples of the other pairs; "
            "pass worked_examples=build_worked_examples([...])."
        )
    input_block = Template(INPUT_BLOCK).substitute(
        paper_a=paper_a.strip(), paper_b=paper_b.strip()
    )
    return (
        f"{TASK_INSTRUCTIONS}\n\n{worked_examples.strip()}\n\n"
        f"{input_block}\n\n{OUTPUT_REQUIREMENTS}"
    )


def build_messages(
    strategy: str,
    paper_a: str,
    paper_b: str,
    system: Optional[str] = None,
    worked_examples: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Chat messages for ``strategy``.

    The strategy is one user message (the worked examples live inside it, as in
    the prompt written for the report); a system message is optional.
    """
    messages: List[Dict[str, Any]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append(
        {"role": "user", "content": build_prompt(strategy, paper_a, paper_b, worked_examples)}
    )
    return messages

