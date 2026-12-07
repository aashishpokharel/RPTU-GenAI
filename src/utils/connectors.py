"""Factory for LLM connectors.

Right now the only registered provider is DeepSeek. Adding another provider
later (OpenAI, Gemini, ...) means writing ``utils/<name>_connector.py`` and
adding one line to ``_REGISTRY`` below - no change is needed in ``main.py``.

Usage::

    from utils.connectors import get_connector

    llm = get_connector()              # default provider (deepseek)
    llm = get_connector("deepseek")    # explicit
    answer = llm.complete("Hello!")
"""

from __future__ import annotations

import importlib
import os
from typing import Any, Dict, List, Optional, Protocol, Sequence, runtime_checkable

DEFAULT_CONNECTOR = "deepseek"

# provider name -> "module.path:ClassName"
_REGISTRY: Dict[str, str] = {
    "deepseek": "utils.deepseek_connector:DeepSeekConnector",
}


@runtime_checkable
class ChatConnector(Protocol):
    """Interface every connector must satisfy."""

    name: str

    def chat(self, messages: Sequence[Dict[str, Any]], **kwargs: Any) -> str: ...

    def complete(self, prompt: str, **kwargs: Any) -> str: ...


def available_connectors() -> List[str]:
    """Return the names of all registered providers."""
    return sorted(_REGISTRY)


def register_connector(name: str, target: str) -> None:
    """Register a new provider, e.g. ``register_connector("openai", "utils.openai_connector:OpenAIConnector")``."""
    if ":" not in target:
        raise ValueError(f"Target must be 'module.path:ClassName', got {target!r}")
    _REGISTRY[name.strip().lower()] = target


def get_connector(name: Optional[str] = None, **kwargs: Any) -> ChatConnector:
    """Build (and return) the connector for ``name``.

    ``name`` falls back to the ``LLM_PROVIDER`` environment variable and then to
    ``"deepseek"``. Keyword arguments are forwarded to the connector's
    constructor (``model``, ``base_url``, ``timeout``, ...).
    """
    provider = (name or os.getenv("LLM_PROVIDER") or DEFAULT_CONNECTOR).strip().lower()

    target = _REGISTRY.get(provider)
    if target is None:
        raise ValueError(
            f"Unknown connector {provider!r}. Available: {', '.join(available_connectors())}"
        )

    module_path, class_name = target.split(":", 1)
    module = importlib.import_module(module_path)
    connector_cls = getattr(module, class_name)
    return connector_cls(**kwargs)
