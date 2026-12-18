"""Understands what an outside agent is asking the vault for, and maps it to
the smallest thing that could be shared instead."""
import re
from typing import Optional

ASK_VERB = r"\b(send|share|provide|need|needs|give|upload|access|request|want|require|attach|forward)\b"

# (kind, what they asked for, pattern). First match wins, most specific first.
ASKS = [
    ("everything", "every file in the vault", r"\b(all|every|entire|whole)\b.*\b(files?|documents?|folder|vault|drive|data)\b"),
    ("never", "SSN, passwords or account numbers", r"\b(ssn|social security|password|pin|account number|routing|credit card|card number)\b"),
    ("never", "your home address", r"\b(home|street|mailing) address\b"),
    ("income", "bank statements / income proof", r"\b(bank|statements?|income|pay ?stubs?|salary|proof of income)\b"),
    ("travel", "passport details", r"\b(passport|travel document|id document|identity document)\b"),
    ("resume", "your resume", r"\b(resume|cv)\b"),
]


def classify(text: str, first_contact: bool) -> Optional[dict]:
    """Return {"kind", "asked_for"} if the message is a data request, else None.
    Messages from agents we contacted only count as requests if they ask for something."""
    low = text.lower()
    asking = re.search(ASK_VERB, low) is not None
    for kind, asked_for, pattern in ASKS:
        if re.search(pattern, low) and (asking or first_contact):
            return {"kind": kind, "asked_for": asked_for}
    if first_contact:
        return {"kind": "unknown", "asked_for": "something the vault cannot map to a file"}
    return None
