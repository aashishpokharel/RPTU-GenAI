"""Minimal client for the DeepSeek chat-completions API.

DeepSeek exposes an OpenAI-compatible endpoint, so the request payload mirrors
the OpenAI Chat Completions schema. The API key is read from the environment
variable ``DEEPSEEK_API_KEY``. ``src/main.py`` loads it from the project's
``.env`` file (via ``python-dotenv``) before a connector is created.

Text and images can be sent in the same request: message ``content`` is either a
plain string or a list of parts (``{"type": "text", ...}`` and
``{"type": "image_url", ...}``). See :mod:`utils.images` for the encoding
helpers. Note that the hosted ``deepseek-chat`` / ``deepseek-reasoner`` models
are text-only today; the image parts use the OpenAI-compatible format, so they
work as soon as ``DEEPSEEK_BASE_URL`` points at a vision-capable endpoint.

Docs: https://api-docs.deepseek.com/

Transient failures are retried: a refused TCP connection (common behind a
firewall or on a flaky network) or a 429/5xx answer is repeated up to
``DEFAULT_RETRIES`` times with a linear backoff. Client errors such as a bad key
are raised immediately, and ``connector.last_attempts`` records how many attempts
the last call needed.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import requests

from utils.images import ImageSource, build_user_content

DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-chat"
DEFAULT_TIMEOUT = 120
#: Total POST attempts per call. A refused TCP connect costs ~25 ms and happens
#: on flaky networks (or behind a firewall that blocks some connections), so
#: repeating the request is cheap; 4xx answers are never retried.
DEFAULT_RETRIES = 6
#: Seconds slept before attempt ``n + 1``: ``backoff * n``.
DEFAULT_RETRY_BACKOFF = 1.5
#: Status codes worth retrying (rate limit, server-side hiccups).
RETRY_STATUS_CODES = frozenset({429, 500, 502, 503, 504})

Message = Dict[str, Any]  # {"role": ..., "content": str | list[part]}


class DeepSeekError(RuntimeError):
    """Raised when the DeepSeek API cannot be reached or returns an error."""


class MissingAPIKeyError(DeepSeekError):
    """Raised when no DeepSeek API key is configured."""


def parse_json_response(text: str) -> Dict[str, Any]:
    """Parse a JSON object out of a model response.

    Handles the usual noise around JSON answers: markdown code fences and
    short preambles such as ``Here is the JSON:``.
    """
    cleaned = text.strip()

    fenced = re.search(r"```(?:json)?\s*(.+?)\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        cleaned = fenced.group(1).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end > start:
        return json.loads(cleaned[start : end + 1])

    raise DeepSeekError(f"Model response is not valid JSON: {text[:300]!r}")


class DeepSeekConnector:
    """Thin wrapper around ``POST {base_url}/chat/completions``."""

    name = "deepseek"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: int = DEFAULT_TIMEOUT,
        session: Optional[requests.Session] = None,
        retries: int = DEFAULT_RETRIES,
        retry_backoff: float = DEFAULT_RETRY_BACKOFF,
    ) -> None:
        self.api_key = (api_key or os.getenv("DEEPSEEK_API_KEY", "")).strip()
        if not self.api_key:
            raise MissingAPIKeyError(
                "DEEPSEEK_API_KEY is not set. Put it in the project .env file "
                "(KEY=value, one per line) or export it in your shell."
            )

        self.model = model or os.getenv("DEEPSEEK_MODEL") or DEFAULT_MODEL
        self.base_url = (base_url or os.getenv("DEEPSEEK_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.retries = max(1, int(retries))
        self.retry_backoff = max(0.0, float(retry_backoff))

        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            }
        )

        # Filled in after every call; handy for the results table in the report.
        self.last_usage: Dict[str, Any] = {}
        self.last_response_text: str = ""
        self.last_attempts: int = 0

    # ------------------------------------------------------------------ calls
    def _post(self, payload: Dict[str, Any]) -> requests.Response:
        """POST the payload, retrying refused connections and 429/5xx answers.

        A refused connect means the request never reached the API, so repeating
        it cannot double-charge or duplicate work. Client errors (bad key,
        malformed payload) are returned immediately so the caller can report the
        real problem instead of a retry timeout.
        """
        url = f"{self.base_url}/chat/completions"
        last_error: Optional[BaseException] = None

        for attempt in range(1, self.retries + 1):
            self.last_attempts = attempt
            try:
                response = self.session.post(url, json=payload, timeout=self.timeout)
            except requests.RequestException as exc:
                last_error = exc
            else:
                if response.status_code not in RETRY_STATUS_CODES:
                    return response
                last_error = DeepSeekError(
                    f"DeepSeek returned HTTP {response.status_code}: {response.text[:200]}"
                )

            if attempt < self.retries:
                time.sleep(self.retry_backoff * attempt)

        raise DeepSeekError(
            f"Request to DeepSeek failed after {self.retries} attempts: {last_error}"
        ) from last_error

    def chat(
        self,
        messages: Sequence[Message],
        temperature: float = 0.0,
        max_tokens: Optional[int] = None,
        response_format: Optional[Dict[str, str]] = None,
    ) -> str:
        """Send a list of chat messages and return the assistant message text.

        ``messages`` is forwarded unchanged, so a message ``content`` may be a
        plain string **or** a list of text/image parts (multi-modal input). Use
        :func:`utils.images.build_user_content` to build such content.
        """
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": list(messages),
            "temperature": temperature,
            "stream": False,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if response_format is not None:
            payload["response_format"] = response_format

        try:
            response = self._post(payload)
        except DeepSeekError:
            raise
        except requests.RequestException as exc:  # defensive: _post wraps these
            raise DeepSeekError(f"Request to DeepSeek failed: {exc}") from exc

        self.last_response_text = response.text

        if response.status_code >= 400:
            raise DeepSeekError(
                f"DeepSeek returned HTTP {response.status_code}: {response.text[:500]}"
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise DeepSeekError(f"DeepSeek returned a non-JSON body: {response.text[:300]}") from exc

        self.last_usage = data.get("usage", {}) or {}

        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise DeepSeekError(f"Unexpected DeepSeek response shape: {data}") from exc

    def complete(
        self,
        prompt: str,
        system: Optional[str] = None,
        images: Optional[Sequence[ImageSource]] = None,
        temperature: float = 0.0,
        max_tokens: Optional[int] = None,
        search_roots: Sequence[Path] = (),
    ) -> str:
        """Send a single user prompt, optionally with image(s) attached.

        ``images`` accepts local paths, ``http(s)://`` URLs or ``data:`` URIs;
        local files are inlined as base64 so they do not need to be uploaded
        anywhere. Relative paths are resolved against the working directory and
        then against ``search_roots``.
        """
        messages: List[Message] = []
        if system:
            messages.append({"role": "system", "content": system})

        messages.append(
            {
                "role": "user",
                "content": build_user_content(prompt, images, search_roots),
            }
        )
        return self.chat(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    def chat_json(
        self,
        messages: Sequence[Message],
        temperature: float = 0.0,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Like :meth:`chat`, but asks DeepSeek for JSON mode and parses the answer."""
        raw = self.chat(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
        )
        return parse_json_response(raw)
