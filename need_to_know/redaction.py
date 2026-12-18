"""Rule based redaction. Deterministic on purpose: same input, same output,
and every removal can be explained to the user."""
import re
from collections import Counter
from typing import List, Tuple

STREET_SUFFIX = r"(?:St|Street|Rd|Road|Ave|Avenue|Blvd|Boulevard|Dr|Drive|Ln|Lane|Way|Ct|Court|Pl|Place|Ter|Terrace)"

# (label, pattern, replacement). Order matters: more specific patterns first.
RULES: List[Tuple[str, re.Pattern, str]] = [
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN REMOVED]"),
    ("account number", re.compile(r"\b\d{4}[- ]\d{4}[- ]\d{4}[- ]\d{4}\b"), "[ACCOUNT NO. REMOVED]"),
    (
        "routing number",
        re.compile(r"(?i)(routing (?:number|no\.?)\s*:?\s*)\d{9}\b"),
        r"\1[ROUTING NO. REMOVED]",
    ),
    (
        "document number",
        re.compile(r"(?i)((?:document|passport) (?:number|no\.?)\s*:?\s*)[A-Z0-9]{6,12}\b"),
        r"\1[DOCUMENT NO. REMOVED]",
    ),
    (
        "street address",
        re.compile(
            r"\b\d{1,6}\s+(?:[A-Z][a-z]+\s){1,3}" + STREET_SUFFIX + r"\b\.?"
            r"(?:,?\s*(?:Apt|Unit|Suite|#)\.?\s*\w+)?"
            r"(?:,\s*[A-Z][A-Za-z .]+,\s*[A-Z]{2}(?:\s+\d{5}(?:-\d{4})?)?)?"
        ),
        "[ADDRESS REMOVED]",
    ),
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "[EMAIL REMOVED]"),
    ("phone number", re.compile(r"(?<!\d)\(?\d{3}\)?[-.\s]?\d{3}[-.\s]\d{4}(?!\d)"), "[PHONE REMOVED]"),
]


def redact(text: str) -> Tuple[str, List[str]]:
    """Return the redacted text and a list like ["2 phone numbers", "1 SSN"]."""
    counts: Counter = Counter()
    for label, pattern, repl in RULES:
        text, n = pattern.subn(repl, text)
        if n:
            counts[label] += n
    removed = [f"{n} {label}{'s' if n > 1 and not label.isupper() else ''}" for label, n in counts.items()]
    return text, removed
