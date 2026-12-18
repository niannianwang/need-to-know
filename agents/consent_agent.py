"""Consent Agent: applies least privilege rules to data requests and keeps
the access log of who received what.

On ASI:One: ask "show my access log", or describe a request such as
"a landlord agent wants my bank statements" to get a verdict."""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

from need_to_know.chat import acknowledge, message_text, text_message
from need_to_know.config import CONSENT_SEED, DATA_DIR, ROOT, require_seed
from need_to_know.models import AccessLog, LogRequest, LogResponse, PolicyRequest, PolicyResponse
from need_to_know.policy import evaluate

LOG_FILE = DATA_DIR / "access_log.jsonl"

agent = Agent(
    name="need-to-know-consent",
    seed=require_seed("CONSENT_SEED", CONSENT_SEED),
    port=8003,
    mailbox=True,
    publish_agent_details=True,
    report_events=False,  # usage telemetry needs an Agentverse API key; without one it only logs 401s
    readme_path=str(ROOT / "agents" / "readme_consent.md"),
    description="Least privilege checks for AI agent data requests, plus an access log of who received what.",
)


def append_log(entry: AccessLog) -> None:
    record = {"time": datetime.now().strftime("%Y-%m-%d %H:%M"), **entry.dict()}
    with LOG_FILE.open("a") as f:
        f.write(json.dumps(record) + "\n")


def read_log(limit: int) -> list:
    if not LOG_FILE.exists():
        return []
    rows = [json.loads(line) for line in LOG_FILE.read_text().splitlines() if line.strip()]
    return [
        f"{r['time']}  {r['decision'].upper():<17} {r['requester']}: {r['shared']} ({r['purpose']})"
        for r in rows[-limit:]
    ]


policy_proto = Protocol(name="NeedToKnowPolicy", version="0.1.0")


@policy_proto.on_message(PolicyRequest, replies=PolicyResponse)
async def handle_policy(ctx: Context, sender: str, req: PolicyRequest):
    verdict, reason, suggestion = evaluate(req.files, req.categories)
    ctx.logger.info(f"<- PolicyRequest: {req.requester} wants {req.categories or req.files} for {req.purpose} -> {verdict.upper()}")
    if verdict == "deny":
        append_log(AccessLog(requester=req.requester, purpose=req.purpose,
                             shared="nothing", decision="blocked_by_policy"))
    await ctx.send(sender, PolicyResponse(verdict=verdict, reason=reason, suggestion=suggestion))


@policy_proto.on_message(AccessLog)
async def handle_log(ctx: Context, sender: str, entry: AccessLog):
    ctx.logger.info(f"<- AccessLog: {entry.decision.upper()} {entry.requester}: {entry.shared}")
    append_log(entry)


@policy_proto.on_message(LogRequest, replies=LogResponse)
async def handle_log_request(ctx: Context, sender: str, req: LogRequest):
    ctx.logger.info("<- LogRequest: sending access log")
    await ctx.send(sender, LogResponse(entries=read_log(req.limit)))


CATEGORY_WORDS = [
    ("bank_statements", r"\b(bank|statements?)\b"),
    ("passport_scan", r"\bpassport\b"),
    ("personal_notes", r"\bnotes?\b"),
]

chat_proto = Protocol(spec=chat_protocol_spec)


@chat_proto.on_message(ChatMessage)
async def handle_chat(ctx: Context, sender: str, msg: ChatMessage):
    await acknowledge(ctx, sender, msg)
    text = message_text(msg).lower()
    if not text:
        return
    if re.search(r"\b(log|history|who)\b", text):
        rows = read_log(10)
        reply = "**Access log** (latest 10)\n\n" + "\n".join(f"- {r}" for r in rows) if rows else "The access log is empty."
    else:
        files = ["*"] if re.search(r"\b(all|every|entire|whole)\b", text) else ["requested_item"]
        cats = [c for c, p in CATEGORY_WORDS if re.search(p, text)]
        verdict, reason, suggestion = evaluate(files, cats)
        reply = f"**Verdict: {'DENY' if verdict == 'deny' else 'ASK THE USER'}**\n\n- **Reason:** {reason}"
        if suggestion:
            reply += f"\n- **Offer instead:** {suggestion}"
    await ctx.send(sender, text_message(reply, end_session=True))


@chat_proto.on_message(ChatAcknowledgement)
async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    pass


agent.include(policy_proto, publish_manifest=True)
agent.include(chat_proto, publish_manifest=True)

if __name__ == "__main__":
    agent.run()
