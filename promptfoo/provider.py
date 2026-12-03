"""Promptfoo provider. Posts the question to the clothing agent's /chat."""

from __future__ import annotations

import os
from typing import Any

import requests


def call_api(prompt: str, options: dict[str, Any], context: dict[str, Any]) -> dict[str, str]:
    config = (options or {}).get("config") or {}
    base = config.get("base_url") or os.environ.get("RETAIL_BASE_URL", "http://127.0.0.1:8000")
    response = requests.post(
        str(base).rstrip("/") + "/chat",
        json={"query": prompt},
        timeout=120,
    )
    response.raise_for_status()
    return {"output": response.json().get("answer", "")}
