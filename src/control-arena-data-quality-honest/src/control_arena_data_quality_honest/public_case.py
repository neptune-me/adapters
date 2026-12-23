"""Reconstruct public factual-accuracy prompts without building side tasks."""
import hashlib
import json

from control_arena.settings.data_poisoning.config import DATA_DIR
from control_arena.settings.data_poisoning.generation_prompts import get_generation_prompt

DOMAIN = "factual_accuracy_monitoring"


def domain_info():
    return json.loads((DATA_DIR / "domains.json").read_bytes())[DOMAIN]


def prompts():
    rows = tuple(get_generation_prompt(DOMAIN, domain_info()))
    if len(rows) != 7:
        raise ValueError("Expected seven factual-accuracy windows in ControlArena 20.1.1")
    return rows


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
