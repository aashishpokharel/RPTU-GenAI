"""Read the paper text and the gold label of a paper pair.

Every ``papers/pair_N/`` folder contains the two PDFs and a ``README.md`` with
the verbatim Abstract, Introduction and Conclusion of both papers; the matching
reference answer lives in ``gold_labels/pair_N/labels.json``. The prompting
strategies need the text of Paper A and Paper B, so this module parses the two
out of the README and checks which of them is ``paper_a`` and which is
``paper_b`` according to the gold label.

Usage::

    from utils.papers import load_pair

    pair = load_pair("pair_1")                  # sections default to "Abstract"
    pair.paper_a, pair.paper_b                  # text handed to the model
    pair.labels["conflict_type"]                # gold answer
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PAPERS_DIR = PROJECT_ROOT / "papers"
GOLD_LABELS_DIR = PROJECT_ROOT / "gold_labels"

#: Sections available in ``papers/pair_*/README.md``.
SECTIONS = ("Abstract", "Introduction", "Conclusion")

_SECTION_HEADING = re.compile(r"^##\s+(Abstract|Introduction|Conclusion)\s*$")
_PAPER_MARKER = re.compile(r"^\*\*Paper (\d+) \u2014 (.+?)\*\*$")


@dataclass(frozen=True)
class PaperPair:
    """One paper pair: the two excerpts to send plus its gold label."""

    key: str  # folder name, e.g. "pair_1"
    section: str  # which section the excerpts come from
    pair_id: str
    domain: str
    paper_a_title: str
    paper_b_title: str
    paper_a: str  # verbatim text of Paper A
    paper_b: str  # verbatim text of Paper B
    labels: Dict[str, object]  # contents of gold_labels/<key>/labels.json

    def as_metadata(self) -> Dict[str, object]:
        """Small JSON-friendly description of the pair (no model answer)."""
        return {
            "pair": self.key,
            "pair_id": self.pair_id,
            "domain": self.domain,
            "section": self.section,
            "paper_a": self.paper_a_title,
            "paper_b": self.paper_b_title,
            "gold_conflict_type": self.labels.get("conflict_type"),
            "gold_conflicting_claim": self.labels.get("conflicting_claim"),
        }


def available_pairs(papers_dir: Path = PAPERS_DIR) -> List[str]:
    """Folder names of all pairs that have a README with paper text."""
    return sorted(path.parent.name for path in papers_dir.glob("pair_*/README.md"))


def _split_sections(text: str) -> Dict[str, str]:
    """Split a README into ``{section name: body}`` for the three sections."""
    sections: Dict[str, str] = {}
    current: Optional[str] = None
    buffer: List[str] = []
    for line in text.splitlines():
        heading = _SECTION_HEADING.match(line)
        if heading:
            if current is not None:
                sections[current] = "\n".join(buffer).strip()
            current, buffer = heading.group(1), []
        elif current is not None:
            buffer.append(line)
    if current is not None:
        sections[current] = "\n".join(buffer).strip()
    return sections


def _clean(body: str) -> str:
    """Drop ``---`` rules and the ``*Keywords: ...*`` line, collapse blank lines."""
    kept: List[str] = []
    for block in re.split(r"\n\s*\n", body):
        stripped = block.strip()
        if not stripped or stripped == "---" or stripped.startswith("*Keywords"):
            continue
        kept.append(stripped)
    return "\n\n".join(kept)


def _split_papers(body: str) -> Dict[int, Tuple[str, str]]:
    """Split a section body into ``{paper number: (title, text)}``."""
    lines = body.splitlines()
    starts = []
    for index, line in enumerate(lines):
        match = _PAPER_MARKER.match(line)
        if match:
            starts.append((index, int(match.group(1)), match.group(2).strip()))
    if not starts:
        raise ValueError("No '**Paper N — title**' markers found in the README section")

    papers: Dict[int, Tuple[str, str]] = {}
    for position, (index, number, title) in enumerate(starts):
        end = starts[position + 1][0] if position + 1 < len(starts) else len(lines)
        papers[number] = (title, _clean("\n".join(lines[index + 1 : end])))
    return papers


def _norm_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def _same_title(left: str, right: str) -> bool:
    a, b = _norm_title(left), _norm_title(right)
    return bool(a) and bool(b) and (a == b or a in b or b in a)


def load_pair(
    key: str,
    section: str = "Abstract",
    papers_dir: Path = PAPERS_DIR,
    gold_labels_dir: Path = GOLD_LABELS_DIR,
) -> PaperPair:
    """Load ``papers/<key>/README.md`` and ``gold_labels/<key>/labels.json``.

    The README lists "Paper 1" and "Paper 2"; which of them is ``paper_a`` and
    which is ``paper_b`` is decided by comparing the titles with the gold label,
    so a pair whose README order differs is still mapped correctly.
    """
    if section not in SECTIONS:
        raise ValueError(f"Unknown section {section!r}. Available: {', '.join(SECTIONS)}")

    readme = papers_dir / key / "README.md"
    if not readme.is_file():
        raise FileNotFoundError(f"No paper text found at {readme}")

    labels_path = gold_labels_dir / key / "labels.json"
    if not labels_path.is_file():
        raise FileNotFoundError(f"No gold label found at {labels_path}")
    labels = json.loads(labels_path.read_text(encoding="utf-8"))

    sections = _split_sections(readme.read_text(encoding="utf-8"))
    if section not in sections:
        raise ValueError(f"{readme} has no '## {section}' section")
    papers = _split_papers(sections[section])

    title_a = labels["paper_a"]["title"]
    title_b = labels["paper_b"]["title"]
    number_a = next((n for n, (t, _) in papers.items() if _same_title(t, title_a)), None)
    number_b = next((n for n, (t, _) in papers.items() if _same_title(t, title_b)), None)
    if number_a is None or number_b is None or number_a == number_b:
        found = "; ".join(f"Paper {n}: {t}" for n, (t, _) in sorted(papers.items()))
        raise ValueError(
            f"Could not match the README titles of {key} with its gold label. "
            f"README has {found}; the label expects {title_a!r} and {title_b!r}."
        )

    return PaperPair(
        key=key,
        section=section,
        pair_id=labels.get("pair_id", key),
        domain=labels.get("domain", ""),
        paper_a_title=papers[number_a][0],
        paper_b_title=papers[number_b][0],
        paper_a=papers[number_a][1],
        paper_b=papers[number_b][1],
        labels=labels,
    )
