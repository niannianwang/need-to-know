"""Messages our three agents send to each other (besides the chat protocol)."""
from typing import List, Optional

from uagents import Model


class RedactRequest(Model):
    text: str


class RedactResponse(Model):
    text: str
    removed: List[str]  # human readable, e.g. "SSN", "phone number"


class PolicyRequest(Model):
    requester: str  # label or address of the outside agent
    purpose: str
    files: List[str]  # files the data comes from, or ["*"] for everything
    categories: List[str]  # kinds of data that would leave the vault


class PolicyResponse(Model):
    verdict: str  # "ask_user" or "deny"
    reason: str
    suggestion: Optional[str] = None


class AccessLog(Model):
    requester: str
    purpose: str
    shared: str  # short description of what left the vault
    decision: str  # "allowed", "denied", "blocked_by_policy", "flagged_reply"


class LogRequest(Model):
    limit: int = 10


class LogResponse(Model):
    entries: List[str]
