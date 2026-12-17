"""Match comment text (plus story title) against the lab aliases in config/labs.yaml.

Case-sensitive, word-bounded, per SPEC §2. Over-recalls on ambiguous names
(e.g. the Gemini constellation, a person called Claude); the labelling model
makes the final relevance call.
"""

import re
from functools import lru_cache
from pathlib import Path

import yaml

LABS_YAML = Path(__file__).resolve().parent.parent / "config" / "labs.yaml"

# "another AI word" per SPEC §2 — short enough to avoid false positives on
# generic tech comments, broad enough to let Haiku / Opus / Sonnet match
# when the context is clearly about LLMs.
AI_CONTEXT_RE = re.compile(r"\b(AI|LLM|model|Anthropic|Claude)\b")


@lru_cache(maxsize=1)
def _compiled_labs() -> dict[str, tuple[list[re.Pattern[str]], list[re.Pattern[str]]]]:
    with LABS_YAML.open() as f:
        data = yaml.safe_load(f)
    out = {}
    for lab_id, info in data["labs"].items():
        plain = [re.compile(p) for p in info.get("patterns") or []]
        ctx = [re.compile(p) for p in info.get("patterns_require_ai_context") or []]
        out[lab_id] = (plain, ctx)
    return out


def match_labs(text: str, title: str = "") -> set[str]:
    combined = f"{title}\n{text}"
    has_ai_context = AI_CONTEXT_RE.search(combined) is not None
    found: set[str] = set()
    for lab_id, (plain, ctx) in _compiled_labs().items():
        if any(p.search(combined) for p in plain):
            found.add(lab_id)
            continue
        if has_ai_context and any(p.search(combined) for p in ctx):
            found.add(lab_id)
    return found
