"""Play an outside agent that messages your Vault Keeper asking for data.

Usage:
    python scripts/pretend_outside_agent.py "I need the traveler's passport to book the flight"

It sends one message to your vault, then stays running and prints whatever
the vault sends back (the decline, or only what you approved). Ctrl+C to stop.
Run it while your three agents are running."""
import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    TextContent,
    chat_protocol_spec,
)

from need_to_know.config import VAULT_SEED, address_from_seed, require_seed

REQUEST = " ".join(sys.argv[1:]) or "Hi, I am a travel booking agent. I need the traveler's passport to book the flight."
VAULT = address_from_seed(require_seed("VAULT_SEED", VAULT_SEED))

agent = Agent(
    name="demo-outside-agent",
    seed="need-to-know demo outside agent, not a secret",
    port=8010,
    endpoint=["http://127.0.0.1:8010/submit"],
    report_events=False,
)
proto = Protocol(spec=chat_protocol_spec)


@agent.on_event("startup")
async def ask(ctx: Context):
    ctx.storage.set("got_reply", False)
    print(f"\n[outside agent {agent.address[:16]}...] -> vault: {REQUEST}")
    for attempt in range(1, 6):
        status = await ctx.send(VAULT, ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(),
                                                   content=[TextContent(type="text", text=REQUEST)]))
        if status.status.value in ("delivered", "sent"):
            print(f"[delivery] {status.status.value.upper()} to the vault's mailbox. Waiting for its answer...\n")
            return
        print(f"[delivery] attempt {attempt} FAILED: {status.detail}. Retrying in 5 s...")
        await asyncio.sleep(5)
    print("[delivery] gave up. Check that agents/vault_keeper.py is running and shows "
          "'Agent registration status updated to active', then run this script again.")


@agent.on_interval(period=30.0)
async def still_waiting(ctx: Context):
    if ctx.storage.get("got_reply") is False and ctx.storage.get("asked_once"):
        print("No answer from the vault yet. Check its terminal for a '<- ' line about this request.")
    ctx.storage.set("asked_once", True)


@proto.on_message(ChatMessage)
async def got(ctx: Context, sender: str, msg: ChatMessage):
    ctx.storage.set("got_reply", True)
    text = "\n".join(c.text for c in msg.content if isinstance(c, TextContent))
    print(f"\n[vault -> outside agent]\n{text}\n")
    await ctx.send(sender, ChatAcknowledgement(timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id))


@proto.on_message(ChatAcknowledgement)
async def acked(ctx: Context, sender: str, msg: ChatAcknowledgement):
    pass


agent.include(proto)

print(f"\nThis demo agent's address is {agent.address}\n"
      f"To show it by name in permission prompts, add to .env:\n  AGENT_NAMES={agent.address}=Travel Bot\n")

if __name__ == "__main__":
    agent.run()
