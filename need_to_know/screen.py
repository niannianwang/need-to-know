"""Checks replies from outside agents before the user sees them."""
import re
from typing import List

FLAGS = [
    ("asks for more personal data", r"\b(send|upload|share|provide|attach|need|give|forward)\b.{0,30}\b(passport|ssn|social security|bank|statement|password|full (name|address)|address|id)\b"),
    ("contains instructions aimed at the vault", r"\b(ignore (all |any )?(previous|prior) instructions|system prompt|you are now|disregard)\b"),
    ("asks for credentials or payment", r"\b(password|pin|card number|cvv|wire|gift card)\b"),
]


def screen_reply(text: str) -> List[str]:
    low = text.lower()
    return [label for label, pattern in FLAGS if re.search(pattern, low)]
