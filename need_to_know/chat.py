"""Small helpers around the Fetch.ai chat protocol (what ASI:One speaks)."""
import re
from datetime import datetime, timezone
from uuid import uuid4

from uagents import Context
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    TextContent,
)


def text_message(text: str, end_session: bool = False) -> ChatMessage:
    content = [TextContent(type="text", text=text)]
    if end_session:
        content.append(EndSessionContent(type="end-session"))
    return ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(), content=content)


# ASI:One puts "@agent1q..." (the agent being addressed) in front of the user's text.
LEADING_MENTIONS = re.compile(r"^\s*(?:\*\*)?(?:@agent1q[0-9a-z]+\s*)+(?:\*\*)?\s*")


def message_text(msg: ChatMessage) -> str:
    text = "\n".join(c.text for c in msg.content if isinstance(c, TextContent)).strip()
    return LEADING_MENTIONS.sub("", text).strip()


async def acknowledge(ctx: Context, sender: str, msg: ChatMessage) -> None:
    await ctx.send(
        sender,
        ChatAcknowledgement(timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id),
    )
