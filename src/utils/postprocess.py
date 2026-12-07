"""Post-processing of the answers returned by the language model.

The prompt asks for a strict JSON object with three fields, but a real response
can still be messy:

* wrapped in a ```` ```json ```` fence or preceded by a sentence of prose,
* returned as a one-element list or nested under ``{"answer": ...}``,
* with the keys renamed (``claim`` / ``type`` / ``reasoning``),
* with a category spelled ``"methodological disagreement"`` instead of
  ``"Methodological disagreement"``, or decorated with a trailing comment,
* with an explanation that runs to six sentences, or with a value missing,
* with a refusal such as ``"Insufficient evidence"`` or ``"none"`` in
  ``conflict_type``; that is not one of the six types, so it is kept as an
  invalid category and shows up as a wrong answer instead of being hidden,
* with all three values empty. The prompt forbids that (``conflict_type`` is
  mandatory), so the record is flagged with ``answer_empty`` and the missing
  field warnings - it is a contract violation, not an answer.

Everything the results table needs is produced here, so
:mod:`run_prompting` only has to call :func:`postprocess_answer`.

The function is deliberately forgiving - it never raises on a bad answer. It
returns the cleaned fields plus a list of ``warnings`` and, when a gold label is
supplied, the comparison values used in the results table.

Usage::

    from utils.postprocess import postprocess_answer

    result = postprocess_answer(raw_text, gold_label=labels)
    result["answer"]["conflict_type"]   # cleaned model answer
    result["conflict_type_normalised"]  # snake_case code, compared to gold
    result["warnings"]                  # e.g. ["explanation has 6 sentences (expected 2-4)"]
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional, Sequence, Tuple

from utils.prompts import normalise_conflict_type

#: Fields the prompt asks for, in report order.
REQUIRED_FIELDS: Tuple[str, ...] = ("conflicting_claim", "conflict_type", "explanation")

#: Accepted spellings for each required field (models drift, the report does not).
FIELD_ALIASES: Dict[str, Tuple[str, ...]] = {
    "conflicting_claim": (
        "conflicting_claim",
        "conflict_claim",
        "conflicting_claims",
        "main_claim",
        "claim",
        "conflict",
        "disagreement",
    ),
    "conflict_type": (
        "conflict_type",
        "conflict_category",
        "category",
        "classification",
        "type",
    ),
    "explanation": (
        "explanation",
        "justification",
        "rationale",
        "reasoning",
        "why",
    ),
}

#: Categories the gold labels use, i.e. the six disagreement types the prompt
#: offers. Anything else (``insufficient_evidence``, ``none``, ...) is kept as an
#: invalid slug so it counts as a wrong answer instead of being hidden.
KNOWN_CODES: Tuple[str, ...] = (
    "contradictory_results",
    "methodological_disagreements",
    "replication_failure",
    "definition_scope_mismatch",
    "effect_size_disagreement",
    "outdated_information",
)

#: Fallback when a category is not an exact alias, e.g.
#: ``"methodological disagreement (different training regimes)"``: any of the
#: keywords appearing in the normalised slug selects the code.
KEYWORD_RULES: Tuple[Tuple[Tuple[str, ...], str], ...] = (
    (("contradict",), "contradictory_results"),
    (("methodolog",), "methodological_disagreements"),
    (("replicat",), "replication_failure"),
    (("definition", "scope"), "definition_scope_mismatch"),
    (("effect", "magnitude"), "effect_size_disagreement"),
    (("outdated", "superseded", "obsolete", "out_of_date"), "outdated_information"),
)


EXPLANATION_SENTENCES = (2, 4)  # inclusive range requested by the prompt

_FENCE = re.compile(r"```(?:json)?\s*(.+?)\s*```", flags=re.DOTALL | re.IGNORECASE)
_TRAILING_COMMA = re.compile(r",\s*([}\]])")
_MARKDOWN = re.compile(r"(\*\*|__|`)")
_LIST_PREFIX = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
_INLINE_BULLET = re.compile(r"\s+[-*•]\s+(?=[A-Z])")
_STOPWORDS = frozenset(
    "a an and are as at be by for from has have in is it its of on or that the "
    "their these this to was were which with".split()
)


class PostprocessError(ValueError):
    """Raised by :func:`extract_answer` when no usable answer can be recovered."""


# --------------------------------------------------------------------------- #
# Cleaning helpers
# --------------------------------------------------------------------------- #
def clean_text(value: Any) -> str:
    """Flatten a model value to plain prose.

    Strips Markdown emphasis/backticks, bullet/number list markers, repeated
    whitespace and the quotes a model sometimes puts around a whole field.
    """
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        value = " ".join(str(item) for item in value if item is not None)
    elif isinstance(value, dict):
        value = " ".join(str(item) for item in value.values() if item is not None)
    else:
        value = str(value)

    text = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    text = "\n".join(_LIST_PREFIX.sub("", line) for line in text.split("\n"))
    text = _INLINE_BULLET.sub(" ", text)
    text = _MARKDOWN.sub("", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{2,}", "\n", text)
    return text.strip().strip("\"'“”").strip()


def _loads(raw: str) -> Any:
    """Best-effort ``json.loads`` over a noisy model response."""
    text = raw.strip().replace("\r\n", "\n")

    fenced = _FENCE.search(text)
    if fenced:
        text = fenced.group(1).strip()

    for candidate in (text, _TRAILING_COMMA.sub(r"\1", text)):
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        candidate = _TRAILING_COMMA.sub(r"\1", text[start : end + 1])
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    raise PostprocessError(f"response is not valid JSON: {raw[:200]!r}")


def _slug_key(key: Any) -> str:
    """``'Conflicting Claim'`` -> ``'conflicting_claim'`` (field-name tolerance)."""
    return re.sub(r"[^a-z0-9]+", "_", str(key).lower()).strip("_")


def _has_field_key(payload: Dict[str, Any]) -> bool:
    """True when the object carries at least one of the accepted field names.

    Needed to tell the two kinds of "empty" apart: an answer that keeps the three
    keys but leaves the values blank is a contract violation, whereas a JSON
    object without any of those keys is not an answer at all.
    """
    keys = {_slug_key(key) for key in payload}
    return any(alias in keys for aliases in FIELD_ALIASES.values() for alias in aliases)


def _unwrap(payload: Any) -> Dict[str, Any]:
    """Drill down to the object that actually holds the three fields."""
    seen = 0
    while seen < 4:
        seen += 1
        if isinstance(payload, list):
            payload = next((item for item in payload if isinstance(item, dict)), None)
            if payload is None:
                raise PostprocessError("JSON answer is a list without an object")
            continue
        if not isinstance(payload, dict):
            raise PostprocessError(f"JSON answer is a {type(payload).__name__}, not an object")
        if _has_field_key(payload):
            return payload
        for wrapper in ("answer", "result", "response", "output", "data"):
            if isinstance(payload.get(wrapper), (dict, list)):
                payload = payload[wrapper]
                break
        else:
            return payload
    return payload  # pragma: no cover - defensive


def _first_present(payload: Dict[str, Any], alias: Sequence[str]) -> Any:
    """Value of the first alias that carries content (case/spacing tolerant)."""
    lookup = {_slug_key(key): value for key, value in payload.items()}
    for name in alias:
        candidate = lookup.get(name)
        if candidate is not None and clean_text(candidate):
            return candidate
    return None


# --------------------------------------------------------------------------- #
# Category / explanation checks
# --------------------------------------------------------------------------- #
def canonical_category(value: Any) -> Tuple[str, Optional[str]]:
    """Map a category to its gold-label code.

    Returns ``(code, warning)``; ``warning`` is ``None`` when the value mapped
    cleanly onto one of the six types. ``conflict_type`` is mandatory in the
    prompt, so an empty value is reported as a contract violation and a refusal
    such as ``"insufficient evidence"`` is kept as an invalid slug - it must count
    as a wrong answer, not disappear into an empty field. Unknown values are kept
    as a slug so a hallucinated category stays visible in the results.
    """
    raw = clean_text(value)
    slug = normalise_conflict_type(raw)
    if not slug:
        return "", "conflict_type is empty; the prompt requires one of the six disagreement types"
    if slug in KNOWN_CODES:
        return slug, None
    for keywords, code in KEYWORD_RULES:
        if any(keyword in slug for keyword in keywords):
            return code, f"conflict_type {raw!r} mapped to {code!r}"
    return slug, f"conflict_type {raw!r} is not one of the {len(KNOWN_CODES)} disagreement types"


def sentence_count(text: str) -> int:
    """Number of sentences, used to check the "2-4 sentences" requirement.

    Splits on ``.``/``!``/``?`` followed by whitespace, so decimals such as
    ``91.2 F1`` stay inside one sentence; abbreviations (``et al.``) are counted
    as breaks, which is acceptable for a soft warning.
    """
    if not text.strip():
        return 0
    return len([part for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()])


def _tokens(text: str) -> set:
    words = re.findall(r"[a-z0-9]+", clean_text(text).lower())
    return {word for word in words if word not in _STOPWORDS}


def claim_overlap(predicted: str, gold: str) -> float:
    """Jaccard overlap of the content words of two claims (0.0 - 1.0).

    A soft diagnostic for the report: the two claims rarely match word for word,
    so this is reported next to the manual 1-5 score rather than as a pass/fail.
    """
    left, right = _tokens(predicted), _tokens(gold)
    if not left or not right:
        return 0.0
    return round(len(left & right) / len(left | right), 3)


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def extract_answer(raw: Any) -> Dict[str, str]:
    """Recover the three requested fields from a model response.

    ``raw`` may be the response text or an already parsed object. All three keys
    are always returned, so a single missing field comes back as an empty string
    (the caller warns about it). An answer whose three values are all empty is
    **valid**: that is how the prompt asks the model to report that no
    disagreement was found. :class:`PostprocessError` is raised only when the
    response is not an answer at all (no JSON, or an object with none of the
    three keys).
    """
    payload = raw if isinstance(raw, (dict, list)) else _loads(raw)
    payload = _unwrap(payload)

    if not _has_field_key(payload):
        raise PostprocessError("answer has none of: " + ", ".join(REQUIRED_FIELDS))

    return {
        field: clean_text(_first_present(payload, FIELD_ALIASES[field]))
        for field in REQUIRED_FIELDS
    }


def postprocess_answer(raw: Any, gold_label: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Turn one raw model response into the record stored in ``results/last_run/``.

    Parameters
    ----------
    raw:
        The response text, or the already parsed JSON object.
    gold_label:
        The contents of ``gold_labels/<pair>/labels.json`` for the same pair, if
        available; used to fill ``gold_conflict_type``, ``conflict_type_match``
        and ``claim_overlap``.

    Returns
    -------
    dict
        ``answer`` (the three cleaned fields - always present, with empty values
        when the model left a field out), ``answer_empty``,
        ``conflict_type_normalised`` (snake_case code), ``conflict_type_valid``,
        ``explanation_sentences``, ``claim_overlap``, ``gold_conflict_type``,
        ``conflict_type_match``, ``warnings`` and ``error`` (``None`` when the
        answer was usable).
    """
    result: Dict[str, Any] = {
        "answer": {field: "" for field in REQUIRED_FIELDS},
        "answer_empty": False,
        "conflict_type_normalised": "",
        "conflict_type_valid": False,
        "explanation_sentences": 0,
        "claim_overlap": 0.0,
        "gold_conflict_type": "",
        "conflict_type_match": False,
        "warnings": [],
        "error": None,
    }
    gold = gold_label or {}
    result["gold_conflict_type"] = normalise_conflict_type(str(gold.get("conflict_type", "")))

    try:
        fields = extract_answer(raw)
    except PostprocessError as exc:
        result["error"] = f"PostprocessError: {exc}"
        result["warnings"].append(str(exc))
        return result

    result["answer"] = fields
    result["answer_empty"] = not any(fields.values())

    if result["answer_empty"]:
        # The prompt requires all three fields, so this is a contract violation.
        result["warnings"].append(
            "empty answer: the prompt requires a conflicting_claim, one of the six "
            "conflict types and a 2-4 sentence explanation"
        )
    else:
        for field in REQUIRED_FIELDS:
            if not fields[field]:
                result["warnings"].append(f"{field} is missing from the answer")

    code, category_warning = canonical_category(fields["conflict_type"])

    result["conflict_type_normalised"] = code
    result["conflict_type_valid"] = code in KNOWN_CODES
    if category_warning:
        result["warnings"].append(category_warning)

    sentences = sentence_count(fields["explanation"])
    result["explanation_sentences"] = sentences
    low, high = EXPLANATION_SENTENCES
    if fields["explanation"] and not low <= sentences <= high:
        result["warnings"].append(
            f"explanation has {sentences} sentence(s) (prompt asks for {low}-{high})"
        )

    result["conflict_type_match"] = bool(code) and code == result["gold_conflict_type"]
    result["claim_overlap"] = claim_overlap(
        fields["conflicting_claim"], str(gold.get("conflicting_claim", ""))
    )
    return result
