"""Redactor: strips personal info (SSNs, account numbers, addresses, phones,
emails, document numbers) from text.

Talk to it on ASI:One by pasting text, or call it from another agent with
RedactRequest -> RedactResponse."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

from need_to_know.chat import acknowledge, message_text, text_message
from need_to_know.config import REDACTOR_SEED, ROOT, require_seed
from need_to_know.models import RedactRequest, RedactResponse
from need_to_know.redaction import redact

agent = Agent(
    name="need-to-know-redactor",
    seed=require_seed("REDACTOR_SEED", REDACTOR_SEED),
    port=8002,
    mailbox=True,
    publish_agent_details=True,
    report_events=False,  # usage telemetry needs an Agentverse API key; without one it only logs 401s
    readme_path=str(ROOT / "agents" / "readme_redactor.md"),
    description="Removes SSNs, account numbers, addresses, phone numbers, emails and document numbers from text.",
)

redact_proto = Protocol(name="NeedToKnowRedact", version="0.1.0")


@redact_proto.on_message(RedactRequest, replies=RedactResponse)
async def handle_redact(ctx: Context, sender: str, req: RedactRequest):
    text, removed = redact(req.text)
    ctx.logger.info(f"<- RedactRequest from {sender[:14]}... ({len(req.text)} chars) | removed: {', '.join(removed) or 'nothing'}")
    await ctx.send(sender, RedactResponse(text=text, removed=removed))


chat_proto = Protocol(spec=chat_protocol_spec)


@chat_proto.on_message(ChatMessage)
async def handle_chat(ctx: Context, sender: str, msg: ChatMessage):
    await acknowledge(ctx, sender, msg)
    incoming = message_text(msg)
    if not incoming:
        return
    text, removed = redact(incoming)
    ctx.logger.info(f"<- chat from {sender[:14]}... | removed: {', '.join(removed) or 'nothing'}")
    summary = "**Removed:** " + ", ".join(removed) if removed else "No personal info found."
    await ctx.send(sender, text_message(f"{summary}\n\n```\n{text}\n```", end_session=True))


@chat_proto.on_message(ChatAcknowledgement)
async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    pass


agent.include(redact_proto, publish_manifest=True)
agent.include(chat_proto, publish_manifest=True)

if __name__ == "__main__":
    agent.run()
