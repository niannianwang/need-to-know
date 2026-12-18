"""Least privilege rules the Consent Agent applies before asking the user."""
from typing import List, Optional, Tuple

# Data that should never leave whole. A derived fact is offered instead.
NEVER_WHOLE = {
    "bank_statements": "share a yes/no income check instead of the statements",
    "passport_scan": "share only the name and expiry date instead of the passport",
    "personal_notes": "personal notes are never shared",
}
MAX_FILES_PER_REQUEST = 1


def evaluate(files: List[str], categories: List[str]) -> Tuple[str, str, Optional[str]]:
    """Return (verdict, reason, suggestion). verdict is 'deny' or 'ask_user'."""
    if "*" in files or len(files) > MAX_FILES_PER_REQUEST:
        return (
            "deny",
            f"Request is too broad: it asks for {'every file' if '*' in files else f'{len(files)} files'}.",
            "Ask for one file or one fact for one task.",
        )
    for cat in categories:
        if cat in NEVER_WHOLE:
            return "deny", f"'{cat}' cannot leave the vault whole.", NEVER_WHOLE[cat]
    return "ask_user", "Request is scoped to one item. The user decides.", None
