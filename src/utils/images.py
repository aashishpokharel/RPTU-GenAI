"""Helpers for attaching image(s) to chat messages.

Images are encoded in the OpenAI-compatible multi-modal message format, which is
also what DeepSeek's ``/chat/completions`` endpoint expects::

    {
        "role": "user",
        "content": [
            {"type": "text", "text": "What does this figure show?"},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}},
        ],
    }

Local files are inlined as base64 data URLs, so no file hosting is needed.
Remote ``http(s)://`` URLs and ready-made ``data:`` URIs are passed through
unchanged (useful for large images or images that are already online).
"""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

SUPPORTED_IMAGE_SUFFIXES = (
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".bmp",
    ".tif",
    ".tiff",
)

_MIME_BY_SUFFIX = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
}

_REMOTE_PREFIXES = ("http://", "https://", "data:")

ImageSource = Union[str, Path]


def _resolve_local_path(source: str, search_roots: Sequence[Path]) -> Path:
    """Find an image on disk, trying the given directories for relative paths."""
    candidate = Path(source).expanduser()
    if candidate.is_file():
        return candidate
    if not candidate.is_absolute():
        for root in search_roots:
            alternative = Path(root).expanduser() / candidate
            if alternative.is_file():
                return alternative
    raise FileNotFoundError(f"Image file not found: {source}")


def _to_data_url(path: Path) -> str:
    suffix = path.suffix.lower()
    mime_type = _MIME_BY_SUFFIX.get(suffix)
    if mime_type is None:
        raise ValueError(
            f"Unsupported image format {suffix or '<none>'!r}. "
            f"Supported: {', '.join(SUPPORTED_IMAGE_SUFFIXES)}"
        )
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{payload}"


def encode_image(source: ImageSource, search_roots: Sequence[Path] = ()) -> str:
    """Turn an image reference into a URL usable in an ``image_url`` part.

    * ``http://``, ``https://`` and ``data:`` strings are returned unchanged.
    * Local paths are read and returned as ``data:<mime>;base64,<payload>``.
      Relative paths are looked up in the current directory first, then in
      ``search_roots``.
    """
    if isinstance(source, Path):
        return _to_data_url(_resolve_local_path(str(source), search_roots))

    text = str(source).strip()
    if text.lower().startswith(_REMOTE_PREFIXES):
        return text
    return _to_data_url(_resolve_local_path(text, search_roots))


def build_image_part(source: ImageSource, search_roots: Sequence[Path] = ()) -> Dict[str, Any]:
    """Build a single ``image_url`` message part."""
    return {"type": "image_url", "image_url": {"url": encode_image(source, search_roots)}}


def build_user_content(
    prompt: str,
    images: Optional[Sequence[ImageSource]] = None,
    search_roots: Sequence[Path] = (),
) -> Union[str, List[Dict[str, Any]]]:
    """Return message content: plain text without images, text + image parts with them."""
    if not images:
        return prompt

    content: List[Dict[str, Any]] = [{"type": "text", "text": prompt}]
    content.extend(build_image_part(image, search_roots) for image in images)
    return content
