"""Save every rendered prompt as ``prompt/<pair>_<strategy>/README.md``.

The prompt text is built in :mod:`utils.prompts`; this module only puts it on
disk. Each (pair, strategy) prompt gets its own folder - the same layout as the
``papers/<pair>/README.md`` files - and the README holds the prompt and nothing
else: exactly the text that is sent to the model as a single ``user`` message, so
it can be opened, quoted or diffed without any surrounding boilerplate.

Usage::

    from utils.prompt_files import save_prompt_readme

    path = save_prompt_readme("prompt", prompt, "pair_1", "zero_shot")
"""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROMPTS_DIR = PROJECT_ROOT / "prompt"


def prompt_dir_name(pair_key: str, strategy: str) -> str:
    """Folder name of one prompt, e.g. ``pair_1_zero_shot``."""
    return f"{pair_key}_{strategy}"


def prompt_readme_path(prompts_dir: Path, pair_key: str, strategy: str) -> Path:
    """``<prompts_dir>/<pair>_<strategy>/README.md``."""
    return Path(prompts_dir) / prompt_dir_name(pair_key, strategy) / "README.md"


def save_prompt_readme(
    prompts_dir: Path,
    prompt: str,
    pair_key: str,
    strategy: str,
) -> Path:
    """Write ``prompt`` verbatim as the README of one (pair, strategy)."""
    path = prompt_readme_path(prompts_dir, pair_key, strategy)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(prompt.rstrip("\n") + "\n", encoding="utf-8")
    return path
