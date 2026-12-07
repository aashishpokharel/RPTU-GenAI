#!/usr/bin/env python3
"""Assignment 1 - Detecting Scientific Conflicts with Prompting.

Command line entry point for the project. It

1. loads the API key from the ``.env`` file,
2. builds an LLM connector through :mod:`utils.connectors` (DeepSeek for now),
3. sends a prompt to the model and prints the answer.

Examples
--------
    python src/main.py                                   # small demo call
    python src/main.py --prompt "Summarise the claim."   # custom prompt
    python src/main.py --json                            # JSON-mode answer
    python src/main.py --image figure.png                # prompt + one image
    python src/main.py --image a.png --image b.jpg       # prompt + two images
    python src/main.py --dry-run                         # check config only
    python src/main.py --list-connectors
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional, Sequence

SRC_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SRC_DIR.parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from dotenv import load_dotenv  # noqa: E402  (needs sys.path tweak above)

from utils.connectors import available_connectors, get_connector  # noqa: E402
from utils.images import build_user_content  # noqa: E402

# ``src/.env`` is the primary location; the others are accepted so the script
# also works when it is started from a different working directory.
ENV_FILES = (SRC_DIR / ".env", PROJECT_ROOT / ".env", Path.cwd() / ".env")

# Relative ``--image`` paths are resolved against the working directory first,
# then these folders.
IMAGE_SEARCH_ROOTS = (Path.cwd(), PROJECT_ROOT, SRC_DIR)

DEMO_SYSTEM_PROMPT = (
    "You are a scientific literature assistant. "
    "Follow the requested output format exactly and return only valid JSON."
)

DEMO_PROMPT = (
    "Connectivity check for the conflict-detection pipeline. "
    'Return a JSON object with the keys "status" (always "ok") and "message" '
    "(one short sentence confirming you received this prompt)."
)


def env_candidates() -> List[Path]:
    """Candidate ``.env`` locations, de-duplicated and in priority order."""
    candidates: List[Path] = []
    seen = set()
    for path in ENV_FILES:
        resolved = path.resolve()
        if resolved not in seen:
            seen.add(resolved)
            candidates.append(resolved)
    return candidates


def load_environment() -> List[Path]:
    """Load the first ``.env`` file found and return the paths that were read."""
    loaded: List[Path] = []
    for path in env_candidates():
        if path.is_file():
            load_dotenv(path, override=False)
            loaded.append(path)
    return loaded


def mask_secret(value: str) -> str:
    """Show just enough of an API key to confirm which one is used."""
    if not value:
        return "<missing>"
    if len(value) <= 10:
        return value[0] + "*" * (len(value) - 1)
    return f"{value[:6]}...{value[-4:]}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Send a prompt to the configured LLM (DeepSeek by default).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--prompt", default=DEMO_PROMPT, help="user prompt to send")
    parser.add_argument("--system", default=DEMO_SYSTEM_PROMPT, help="system prompt")
    parser.add_argument(
        "--image",
        dest="images",
        action="append",
        metavar="PATH_OR_URL",
        help="image to send with the prompt; repeat the flag for several images "
        "(local file, http(s) URL or data: URI)",
    )
    parser.add_argument(
        "--provider",
        default=None,
        help=f"connector to use, one of {', '.join(available_connectors())} "
        "(default: $LLM_PROVIDER or deepseek)",
    )
    parser.add_argument("--model", default=None, help="override the provider's default model")
    parser.add_argument("--temperature", type=float, default=0.0, help="sampling temperature")
    parser.add_argument("--max-tokens", type=int, default=None, help="cap on generated tokens")
    parser.add_argument(
        "--json",
        dest="json_mode",
        action="store_true",
        help="use the provider's JSON mode and pretty-print the parsed object",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate the configuration and exit without calling the API",
    )
    parser.add_argument(
        "--list-connectors",
        action="store_true",
        help="print the registered connectors and exit",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_connectors:
        for name in available_connectors():
            print(name)
        return 0

    env_files = load_environment()

    connector_kwargs = {}
    if args.model:
        connector_kwargs["model"] = args.model

    try:
        connector = get_connector(args.provider, **connector_kwargs)
    except Exception as exc:  # missing key, unknown provider, missing dependency
        print(f"error: {exc}", file=sys.stderr)
        return 1

    try:
        # Validates and encodes the images (local files -> base64 data URLs,
        # URLs kept as they are) before anything is sent to the API.
        user_content = build_user_content(args.prompt, args.images, IMAGE_SEARCH_ROOTS)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    image_count = len(args.images or ())

    if args.dry_run:
        for path in env_files:
            print(f"env file  : {path}")
        print(f"provider  : {connector.name}")
        print(f"model     : {connector.model}")
        print(f"base_url  : {connector.base_url}")
        print(f"api_key   : {mask_secret(connector.api_key)}")
        print(f"images    : {image_count} attached")
        print("dry run   : configuration OK, no request sent")
        return 0

    if image_count:
        print(f"[images] sending {image_count} image(s)", file=sys.stderr)

    messages = [
        {"role": "system", "content": args.system},
        {"role": "user", "content": user_content},
    ]

    try:
        if args.json_mode:
            answer = connector.chat_json(
                messages,
                temperature=args.temperature,
                max_tokens=args.max_tokens,
            )
        else:
            answer = connector.chat(
                messages,
                temperature=args.temperature,
                max_tokens=args.max_tokens,
            )
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(answer if isinstance(answer, str) else json.dumps(answer, indent=2, ensure_ascii=False))

    usage = getattr(connector, "last_usage", None) or {}
    if usage:
        print(
            "[usage] "
            + ", ".join(f"{key}={value}" for key, value in usage.items())
            + f" | model={connector.model}",
            file=sys.stderr,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
