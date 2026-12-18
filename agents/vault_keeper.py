"""Vault Keeper: the agent the user talks to on ASI:One.

Files stay on this laptop. For each task it picks the smallest useful piece,
has the Redactor clean it, has the Consent Agent check it, asks the user,
and only then sends it to an outside agent bought from another builder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

from need_to_know import intent, policy, redaction, vault
from need_to_know.chat import acknowledge, message_text, text_message
from need_to_know.config import (
    CONSENT_ADDRESS,
    OUTSIDE_AGENT_LABELS,
    OUTSIDE_AGENTS,
    REDACTOR_ADDRESS,
    ROOT,
    VAULT_SEED,
    require_seed,
)
from need_to_know.models import (
    AccessLog,
    LogRequest,
    LogResponse,
    PolicyRequest,
    PolicyResponse,
    RedactRequest,
    RedactResponse,
)
from need_to_know.screen import screen_reply

AGENT_TIMEOUT = 45  # seconds to wait for our own Redactor / Consent agents
YES = {"allow", "allow once", "yes", "y", "approve", "ok", "send"}
NO = {"deny", "no", "n", "cancel", "stop", "don't", "dont"}

HELP = (
    "I keep your files on your own computer and share only what a task needs, after you approve.\n\n"
    "Try:\n"
    "- review my resume\n"
    "- book a flight to Toronto\n"
    "- am I eligible for the apartment?\n"
    "- show my access log\n"
    "- what files do you have?\n\n"
    "You can add an agent address (agent1q...) to send a task to a specific outside agent."
)

agent = Agent(
    name="need-to-know-vault",
    seed=require_seed("VAULT_SEED", VAULT_SEED),
    port=8001,
    mailbox=True,
    publish_agent_details=True,
    readme_path=str(ROOT / "agents" / "readme_vault.md"),
    description="Permission prompts for AI agents. Keeps your files local and shares only the minimum, after you approve.",
)


# ---------- helpers that call our other two agents (with local fallback) ----------

async def redact_via_agent(ctx: Context, text: str):
    if REDACTOR_ADDRESS:
        resp, status = await ctx.send_and_receive(
            REDACTOR_ADDRESS, RedactRequest(text=text), response_type=RedactResponse, timeout=AGENT_TIMEOUT
        )
        if isinstance(resp, RedactResponse):
            return resp.text, resp.removed, "Redactor agent"
        ctx.logger.warning(f"Redactor unreachable ({status.detail}); redacting locally")
    clean, removed = redaction.redact(text)
    return clean, removed, "local fallback"


async def policy_via_agent(ctx: Context, req: PolicyRequest) -> PolicyResponse:
    if CONSENT_ADDRESS:
        resp, status = await ctx.send_and_receive(
            CONSENT_ADDRESS, req, response_type=PolicyResponse, timeout=AGENT_TIMEOUT
        )
        if isinstance(resp, PolicyResponse):
            return resp
        ctx.logger.warning(f"Consent agent unreachable ({status.detail}); checking policy locally")
    verdict, reason, suggestion = policy.evaluate(req.files, req.categories)
    return PolicyResponse(verdict=verdict, reason=reason, suggestion=suggestion)


async def log_access(ctx: Context, entry: AccessLog) -> None:
    if CONSENT_ADDRESS:
        await ctx.send(CONSENT_ADDRESS, entry)


def outbound_map(ctx: Context) -> dict:
    return ctx.storage.get("outbound") or {}


# ---------- building a share request for each task ----------

def resolve_target(kind: str, explicit: str | None):
    if explicit:
        return explicit, f"agent {explicit[:14]}..."
    return OUTSIDE_AGENTS.get(kind, ""), OUTSIDE_AGENT_LABELS.get(kind, kind)


async def prepare_share(ctx: Context, user: str, kind: str, explicit_target: str | None) -> str:
    target, label = resolve_target(kind, explicit_target)
    if not target:
        return (
            f"I do not have an outside {label} connected yet. Add its address to .env "
            f"({kind.upper()}_AGENT_ADDRESS) or include it in your message."
        )

    if kind == "resume":
        source, categories, purpose = vault.RESUME_FILE, ["resume"], "resume review"
        raw = vault.resume_text()
        instructions = "Please review this resume and suggest improvements:\n\n"
    else:  # travel
        source, categories, purpose = vault.PASSPORT_FILE, ["travel_facts"], "travel booking"
        facts = vault.travel_facts()
        raw = f"Traveler name (as on passport): {facts['name']}\nPassport expiry: {facts['passport_expiry']}"
        instructions = "Traveler details for a booking:\n\n"

    decision = await policy_via_agent(
        ctx, PolicyRequest(requester=label, purpose=purpose, files=[source], categories=categories)
    )
    if decision.verdict == "deny":
        return f"Blocked by policy.\n\n- **Reason:** {decision.reason}" + (f"\n- **Instead:** {decision.suggestion}" if decision.suggestion else "")

    clean, removed, via = await redact_via_agent(ctx, raw)
    payload = instructions + clean
    ctx.storage.set(f"pending:{user}", {
        "target": target, "label": label, "purpose": purpose,
        "payload": payload, "shared": f"{source} (redacted)" if kind == "resume" else "name + passport expiry",
    })

    preview = clean if len(clean) < 900 else clean[:900] + "\n..."
    removed_line = ", ".join(removed) if removed else "nothing needed removing"
    return (
        f"**PERMISSION REQUEST**\n\n"
        f"- **Who:** {label}\n"
        f"- **Purpose:** {purpose}\n"
        f"- **From your vault:** {source}\n"
        f"- **Removed by the Redactor ({via}):** {removed_line}\n"
        f"- **Not shared:** every other file in your vault\n\n"
        f"Exactly what would be sent:\n\n```\n{preview}\n```\n\n"
        f"Reply **ALLOW** to send it once, or **DENY**."
    )


# ---------- chat handler ----------

chat_proto = Protocol(spec=chat_protocol_spec)


@chat_proto.on_message(ChatMessage)
async def handle_chat(ctx: Context, sender: str, msg: ChatMessage):
    await acknowledge(ctx, sender, msg)
    text = message_text(msg)
    if not text:
        return

    # 1. A reply from an outside agent we contacted: screen it, then relay to the user.
    outbound = outbound_map(ctx)
    if sender in outbound:
        info = outbound[sender]
        flags = screen_reply(text)
        note = ""
        if flags:
            note = "\n\n**WARNING from Need-to-Know:** this reply " + "; ".join(flags) + ". Nothing extra was shared."
            await log_access(ctx, AccessLog(requester=info["label"], purpose=info["purpose"],
                                            shared="nothing (reply flagged)", decision="flagged_reply"))
        await ctx.send(info["user"], text_message(f"**Reply from {info['label']}:**\n\n{text}{note}"))
        return

    # 2. The user answering a pending permission request.
    pending = ctx.storage.get(f"pending:{sender}")
    answer = text.lower().strip(" .!")
    if pending and (answer in YES or answer in NO):
        ctx.storage.set(f"pending:{sender}", None)
        if answer in NO:
            await log_access(ctx, AccessLog(requester=pending["label"], purpose=pending["purpose"],
                                            shared="nothing", decision="denied"))
            await ctx.send(sender, text_message("Denied. Nothing left your vault."))
            return
        outbound[pending["target"]] = {"user": sender, "label": pending["label"], "purpose": pending["purpose"]}
        ctx.storage.set("outbound", outbound)
        await ctx.send(pending["target"], text_message(pending["payload"]))
        await log_access(ctx, AccessLog(requester=pending["label"], purpose=pending["purpose"],
                                        shared=pending["shared"], decision="allowed"))
        await ctx.send(sender, text_message(
            f"Sent to **{pending['label']}**: {pending['shared']}.\n\nI will pass along its reply when it arrives."))
        return

    # 3. A new request.
    parsed = intent.parse(text)
    kind, target = parsed["intent"], parsed["target"]

    if kind in ("resume", "travel"):
        reply = await prepare_share(ctx, sender, kind, target)

    elif kind == "income":
        result = vault.income_check()
        verdict = "YES" if result["passes"] else "NO"
        reply = (
            f"**Income check: {verdict}**\n\n"
            f"- **Requirement:** income at least {result['multiplier']:g}x rent "
            f"(${result['required_income']:,.0f}/month)\n"
            f"- **Checked:** {result['months_checked']} months of statements, inside your vault\n\n"
            f"Shareable answer for the landlord:\n\n> Applicant meets the {result['multiplier']:g}x rent "
            f"income requirement: {verdict}.\n\n"
            f"No statements, balances, account numbers or exact income left your vault."
        )
        await log_access(ctx, AccessLog(requester="Landlord", purpose="income check",
                                        shared=f"yes/no answer ({verdict})", decision="allowed"))

    elif kind == "everything":
        label = f"agent {target[:14]}..." if target else "The requesting agent"
        decision = await policy_via_agent(ctx, PolicyRequest(
            requester=label, purpose="unspecified", files=["*"], categories=[]))
        reply = (f"Blocked by policy.\n\n- **Reason:** {decision.reason}\n"
                 f"- **Instead:** {decision.suggestion or 'ask for one item'}\n\nNothing left your vault.")

    elif kind == "log":
        rows = []
        if CONSENT_ADDRESS:
            resp, _ = await ctx.send_and_receive(CONSENT_ADDRESS, LogRequest(limit=10),
                                                 response_type=LogResponse, timeout=AGENT_TIMEOUT)
            rows = resp.entries if isinstance(resp, LogResponse) else []
        reply = "**Access log** (latest 10)\n\n" + "\n".join(f"- {r}" for r in rows) if rows else "The access log is empty."

    elif kind == "files":
        files = vault.list_files()
        reply = (f"Your vault holds {len(files)} files. They stay on your computer:\n- "
                 + "\n- ".join(files)
                 + "\n\nOutside agents never get this list or the files themselves.")
    else:
        reply = HELP

    await ctx.send(sender, text_message(reply))


@chat_proto.on_message(ChatAcknowledgement)
async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    pass


agent.include(chat_proto, publish_manifest=True)

if __name__ == "__main__":
    agent.run()
