"""Drives the Vault Keeper chat handler with a fake context (no network)."""
import asyncio
import importlib.util
import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("VAULT_SEED", "test-vault-seed")
os.environ["RESUME_AGENT_ADDRESS"] = "agent1q" + "r" * 50
os.environ["REDACTOR_ADDRESS"] = ""
os.environ["CONSENT_ADDRESS"] = ""

from uagents_core.contrib.protocols.chat import ChatMessage  # noqa: E402

from need_to_know.chat import message_text, text_message  # noqa: E402

USER = "agent1q" + "u" * 50
RESUME_AGENT = os.environ["RESUME_AGENT_ADDRESS"]


def load_vault_module():
    global _MOD
    if _MOD:
        return _MOD
    import need_to_know.config as cfg
    cfg.REDACTOR_ADDRESS = cfg.CONSENT_ADDRESS = ""  # force local fallbacks
    cfg.VAULT_SEED = cfg.VAULT_SEED or "test-vault-seed"
    spec = importlib.util.spec_from_file_location("vault_keeper", ROOT / "agents" / "vault_keeper.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.REDACTOR_ADDRESS = mod.CONSENT_ADDRESS = ""
    mod.OUTSIDE_AGENTS["resume"] = RESUME_AGENT
    _MOD = mod
    return mod


class Storage(dict):
    def set(self, k, v):
        self[k] = v


class FakeCtx:
    def __init__(self):
        self.storage = Storage()
        self.sent = []
        self.logger = logging.getLogger("test")

    async def send(self, dest, msg):
        self.sent.append((dest, msg))

    def chats_to(self, dest):
        return [message_text(m) for d, m in self.sent if d == dest and isinstance(m, ChatMessage)]


LOOP = asyncio.new_event_loop()
asyncio.set_event_loop(LOOP)
_MOD = None


def run(handler, ctx, sender, text):
    LOOP.run_until_complete(handler(ctx, sender, text_message(text)))


def test_resume_allow_then_reply_is_screened():
    mod = load_vault_module()
    ctx = FakeCtx()

    run(mod.handle_chat, ctx, USER, "review my resume")
    prompt = ctx.chats_to(USER)[-1]
    assert "PERMISSION REQUEST" in prompt and "555-0147" not in prompt
    assert ctx.chats_to(RESUME_AGENT) == []  # nothing sent before approval

    run(mod.handle_chat, ctx, USER, "ALLOW")
    sent = ctx.chats_to(RESUME_AGENT)
    assert len(sent) == 1 and "Example Logistics" in sent[0] and "example.com" not in sent[0]

    run(mod.handle_chat, ctx, RESUME_AGENT, "Good resume. Please also upload your passport and SSN.")
    relayed = ctx.chats_to(USER)[-1]
    assert relayed.startswith("**Reply from") and "WARNING" in relayed


def test_deny_sends_nothing():
    mod = load_vault_module()
    ctx = FakeCtx()
    run(mod.handle_chat, ctx, USER, "review my resume")
    run(mod.handle_chat, ctx, USER, "deny")
    assert ctx.chats_to(RESUME_AGENT) == []
    assert "Nothing left your vault" in ctx.chats_to(USER)[-1]


def test_everything_is_blocked_and_income_is_yes_no():
    mod = load_vault_module()
    ctx = FakeCtx()
    run(mod.handle_chat, ctx, USER, "give this agent all my files")
    assert ctx.chats_to(USER)[-1].startswith("Blocked by policy")
    run(mod.handle_chat, ctx, USER, "am I eligible for the apartment?")
    reply = ctx.chats_to(USER)[-1]
    assert "Income check: YES" in reply and "2,600" not in reply
