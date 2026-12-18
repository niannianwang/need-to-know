"""Figure out what the user wants. Keywords first (fast, predictable),
ASI:One LLM only when no keyword matches."""
import json
import re
from typing import Dict, Optional

from .config import ASIONE_API_KEY, ASIONE_BASE_URL, ASIONE_MODEL

INTENTS = ("resume", "travel", "income", "everything", "log", "files", "help")
AGENT_ADDR = re.compile(r"\bagent1q[0-9a-z]{40,}\b")

KEYWORDS = [
    ("log", r"\b(log|history|who (saw|accessed)|audit)\b"),
    ("everything", r"\b(all|every|entire|whole)\b.*\b(files?|documents?|folder|vault|drive)\b"),
    ("files", r"\b(what|which|list)\b.*\b(files|documents)\b"),
    ("income", r"\b(income|apartment|rent|landlord|lease)\b"),
    ("travel", r"\b(flight|travel|trip|passport|book|booking|hotel)\b"),
    ("resume", r"\b(resume|cv|cover letter)\b"),
]


def _keyword_intent(text: str) -> Optional[str]:
    low = text.lower()
    for intent, pattern in KEYWORDS:
        if re.search(pattern, low):
            return intent
    return None


def _llm_intent(text: str) -> Optional[str]:
    if not ASIONE_API_KEY:
        return None
    try:
        from openai import OpenAI

        client = OpenAI(api_key=ASIONE_API_KEY, base_url=ASIONE_BASE_URL)
        resp = client.chat.completions.create(
            model=ASIONE_MODEL,
            temperature=0,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Classify the user's request for a personal file vault. Reply with JSON only, "
                        'like {"intent": "resume"}. Allowed intents: resume (resume review), '
                        "travel (booking that needs passport details), income (apartment or rent "
                        "income check), everything (asks for all files), log (who accessed what), "
                        "files (what is in the vault), help (anything else)."
                    ),
                },
                {"role": "user", "content": text},
            ],
        )
        raw = resp.choices[0].message.content or ""
        intent = json.loads(raw[raw.find("{") : raw.rfind("}") + 1]).get("intent")
        return intent if intent in INTENTS else None
    except Exception:
        return None


def parse(text: str) -> Dict[str, Optional[str]]:
    addr = AGENT_ADDR.search(text)
    intent = _keyword_intent(text) or _llm_intent(text) or "help"
    return {"intent": intent, "target": addr.group(0) if addr else None}
