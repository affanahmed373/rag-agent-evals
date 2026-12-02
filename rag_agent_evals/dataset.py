from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from rag_agent_evals.schemas import validate_dataset


def load_dataset(path: str | Path) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    validate_dataset(payload, path=str(path))
    return payload


def load_rubric(path: str | Path) -> Dict[str, Any]:
    import yaml

    with open(path, "r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)
