"""Play an outside agent that messages your Vault Keeper asking for data.

Usage:
    python scripts/pretend_outside_agent.py "I need the traveler's passport to book the flight"

It sends one message to your vault, then stays running and prints whatever
the vault sends back (the decline, or only what you approved). Ctrl+C to stop.
Run it while your three agents are running."""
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
)
proto = Protocol(spec=chat_protocol_spec)


@agent.on_event("startup")
async def ask(ctx: Context):
    ctx.storage.set("got_reply", False)
    ctx.storage.set("ticks", 0)
    print(f"\n[outside agent {agent.address[:16]}...] -> vault: {REQUEST}\n")
    await ctx.send(VAULT, ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(),
                                      content=[TextContent(type="text", text=REQUEST)]))


@agent.on_interval(period=20.0)
async def still_waiting(ctx: Context):
    if not ctx.storage.get("got_reply") and ctx.storage.get("ticks"):
        print("No reply from the vault yet. Is agents/vault_keeper.py running? "
              "If you just restarted it, Ctrl+C here and run this script again.")
    ctx.storage.set("ticks", 1)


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
