"""Vault Keeper: the gate between your files and every other agent.

Two ways data can leave, and both need your ALLOW:
1. You start a task on ASI:One ("review my resume").
2. An outside agent messages the vault asking for data. The vault does not
   answer it. It asks you, its owner, instead.

Files stay on this laptop. Every share goes through the Consent Agent
(policy) and the Redactor (personal info removed) first."""
import os
import secrets
from datetime import datetime, timezone
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, chat_protocol_spec

from need_to_know import intent, policy, redaction, requests, vault
from need_to_know.chat import acknowledge, message_text, text_message
from need_to_know.config import (
    AGENT_NAMES,
    CONSENT_ADDRESS,
    OWNER_CLAIM_CODE,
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

# ASI:One rejects messages the user did not ask for (HTTP 500), so by default the
# vault only stores prompts and notices and shows them on the owner's next message.
PUSH_TO_OWNER = os.getenv("PUSH_TO_OWNER", "").lower() in ("1", "true", "yes")
STALE_SECONDS = 120
AGENT_TIMEOUT = 45  # seconds to wait for our own Redactor / Consent agents
YES = {"allow", "allow once", "yes", "y", "approve", "ok", "send"}
NO = {"deny", "no", "n", "cancel", "stop", "decline", "reject"}
INBOX_WORDS = {"pending", "requests", "inbox", "pending requests"}

HELP = (
    "I keep your files on your own computer and share only what a task needs, after you approve.\n\n"
    "- **review my resume**\n"
    "- **book a flight to Toronto**\n"
    "- **am I eligible for the apartment?**\n"
    "- **show my access log**\n"
    "- **pending**: requests from other agents waiting for you\n"
    "- **what files do you have?**\n\n"
    "Other agents can message me directly to ask for your data. I will ask you first, every time."
)

agent = Agent(
    name="need-to-know-vault",
    seed=require_seed("VAULT_SEED", VAULT_SEED),
    port=8001,
    mailbox=True,
    publish_agent_details=True,
    report_events=False,  # usage telemetry needs an Agentverse API key; without one it only logs 401s
    readme_path=str(ROOT / "agents" / "readme_vault.md"),
    description="Permission prompts for AI agents. Keeps your files local and shares only the minimum, after you approve.",
)


# ---------- calls to our other two agents (with local fallback) ----------

async def redact_via_agent(ctx: Context, text: str):
    if REDACTOR_ADDRESS:
        resp, status = await ctx.send_and_receive(
            REDACTOR_ADDRESS, RedactRequest(text=text), response_type=RedactResponse, timeout=AGENT_TIMEOUT
        )
        if isinstance(resp, RedactResponse):
            ctx.logger.info(f"   Redactor removed: {', '.join(resp.removed) or 'nothing'}")
            return resp.text, resp.removed, "Redactor agent"
        ctx.logger.warning(f"Redactor unreachable ({status.detail}); redacting locally")
    clean, removed = redaction.redact(text)
    return clean, removed, "local fallback"


async def policy_via_agent(ctx: Context, req: PolicyRequest) -> PolicyResponse:
    if CONSENT_ADDRESS:
        resp, status = await ctx.send_and_receive(CONSENT_ADDRESS, req, response_type=PolicyResponse, timeout=AGENT_TIMEOUT)
        if isinstance(resp, PolicyResponse):
            ctx.logger.info(f"   Consent Agent verdict: {resp.verdict.upper()}")
            return resp
        ctx.logger.warning(f"Consent agent unreachable ({status.detail}); checking policy locally")
    verdict, reason, suggestion = policy.evaluate(req.files, req.categories)
    return PolicyResponse(verdict=verdict, reason=reason, suggestion=suggestion)


async def log_access(ctx: Context, requester: str, purpose: str, shared: str, decision: str) -> None:
    ctx.logger.info(f"ACCESS {decision}: {requester} / {purpose} / {shared}")
    if CONSENT_ADDRESS:
        await ctx.send(CONSENT_ADDRESS, AccessLog(requester=requester, purpose=purpose, shared=shared, decision=decision))


# ---------- small storage helpers ----------

def get_owners(ctx: Context) -> list:
    """Every chat address that has claimed the vault. ASI:One can give one person a
    different address per chat surface, so each claim adds one."""
    owners = list(ctx.storage.get("owners") or [])
    for extra in (os.getenv("OWNER_ADDRESS"), ctx.storage.get("owner")):
        if extra and extra not in owners:
            owners.append(extra)
    return owners


def get_owner(ctx: Context) -> str:
    owners = get_owners(ctx)
    return owners[0] if owners else ""


def get_list(ctx: Context, key: str) -> list:
    return ctx.storage.get(key) or []


def get_dict(ctx: Context, key: str) -> dict:
    return ctx.storage.get(key) or {}


async def notify_owner(ctx: Context, owner: str, text: str) -> None:
    """Try to push a notice now, and also keep it so it shows on the owner's next message
    (ASI:One does not always accept messages the user did not ask for)."""
    ctx.storage.set("notices", get_list(ctx, "notices") + [text])
    if PUSH_TO_OWNER:
        await ctx.send(owner, text_message(text))


def label_for(address: str) -> str:
    if address in AGENT_NAMES:
        return AGENT_NAMES[address]
    if address == REDACTOR_ADDRESS:
        return "Need-to-Know Redactor"
    if address == CONSENT_ADDRESS:
        return "Need-to-Know Consent Agent"
    for kind, addr in OUTSIDE_AGENTS.items():
        if addr and addr == address:
            return OUTSIDE_AGENT_LABELS[kind]
    return f"Agent {address[:10]}...{address[-4:]}"


# ---------- building a share for review ----------

async def build_item(ctx: Context, kind: str, target: str, label: str, purpose: str,
                     asked_for: str = "", origin: str = "you"):
    """Return (item, None) ready for the owner to approve, or (None, reason) if policy blocks it."""
    if kind == "resume":
        source, categories = vault.RESUME_FILE, ["resume"]
        raw = "Resume for review:\n\n" + vault.resume_text()
        shared = f"{source} (redacted)"
    elif kind == "travel":
        source, categories = vault.PASSPORT_FILE, ["travel_facts"]
        facts = vault.travel_facts()
        raw = f"Traveler name (as on passport): {facts['name']}\nPassport expiry: {facts['passport_expiry']}"
        shared = "name + passport expiry only"
    else:  # income
        source, categories = vault.BANK_FILE, ["income_answer"]
        r = vault.income_check()
        raw = (f"Applicant meets the {r['multiplier']:g}x rent income requirement: "
               f"{'YES' if r['passes'] else 'NO'} (verified from 3 months of statements by the applicant's vault).")
        shared = "yes/no income answer only"

    decision = await policy_via_agent(ctx, PolicyRequest(requester=label, purpose=purpose, files=[source], categories=categories))
    if decision.verdict == "deny":
        return None, f"{decision.reason} {decision.suggestion or ''}".strip()

    clean, removed, via = await redact_via_agent(ctx, raw)
    return {
        "target": target, "label": label, "purpose": purpose, "payload": clean, "shared": shared,
        "source": source, "removed": removed, "via": via, "origin": origin, "asked_for": asked_for,
        "flags": [],
    }, None


def prompt_text(item: dict, waiting: int = 1) -> str:
    lines = ["**PERMISSION REQUEST**", ""]
    if item["origin"] == "agent":
        lines.append(f"- **{item['label']}** messaged your vault asking for: **{item['asked_for']}**")
    else:
        lines.append(f"- **Send to:** {item['label']}")
    lines += [
        f"- **Purpose:** {item['purpose']}",
        f"- **Would send:** {item['shared']}",
        f"- **Removed by the Redactor ({item['via']}):** {', '.join(item['removed']) or 'nothing needed removing'}",
        "- **Not shared:** every other file in your vault",
    ]
    if item.get("flags"):
        lines.append(f"- **Warning:** their message {'; '.join(item['flags'])}")
    shown = [ln for ln in item["payload"][:1200].splitlines() if ln.strip()]
    lines += ["", "Exactly what would be sent:", ""]
    lines += [f"> {ln.strip()}\n>" for ln in shown]
    lines += ["", "Reply **ALLOW** to send it once, or **DENY**."]
    if waiting > 1:
        lines.append(f"\n_{waiting - 1} more request(s) waiting after this one._")
    return "\n".join(lines)


# ---------- messages from other agents ----------

async def handle_outside(ctx: Context, sender: str, text: str):
    owner = get_owner(ctx)
    outbound = get_dict(ctx, "outbound")
    known = outbound.get(sender)
    flags = screen_reply(text)
    if known:
        # An agent we already sent something to. Its replies pass through, unless the
        # message asks for sensitive data again: then it is a new request like any other.
        # Replies often quote what we sent (a resume mentioning "bank", say), so a known
        # agent only makes a new request when it clearly asks: sensitive data or everything
        # at any point, or an ask verb right next to a data word.
        req = requests.classify(text, first_contact=False)
        if req and req["kind"] not in ("never", "everything") and "asks for more personal data" not in flags:
            req = None
    else:
        req = requests.classify(text, first_contact=True)

    # A normal reply from an agent we sent something to: screen it and pass it on.
    if req is None:
        note = ("\n\n**WARNING from Need-to-Know:** this reply " + "; ".join(flags) + ". Nothing extra was shared.") if flags else ""
        if flags:
            await log_access(ctx, known["label"], known["purpose"], "nothing (reply flagged)", "flagged_reply")
        ctx.logger.info(f"   reply from {label_for(sender)} saved for the owner")
        await notify_owner(ctx, known["user"], f"**Reply from {label_for(sender)}:**\n\n{text}{note}")
        return

    label = label_for(sender)  # always the current name from .env, never a stale saved one
    kind, asked_for = req["kind"], req["asked_for"]
    purpose = {"travel": "travel booking", "income": "apartment / income check",
               "resume": "resume review"}.get(kind, f"request from {label}")

    if kind in ("everything", "never", "unknown"):
        if kind == "everything":
            decision = await policy_via_agent(ctx, PolicyRequest(requester=label, purpose=purpose, files=["*"], categories=[]))
            reason = decision.reason
        elif kind == "never":
            reason = f"{asked_for[0].upper() + asked_for[1:]} never leave this vault, for any agent."
            await log_access(ctx, label, purpose, "nothing", "blocked_by_policy")
        else:
            reason = ("This vault shares one file or one fact for one task, and the request did not "
                      "name one. Ask for something specific, like passport details for a booking.")
            await log_access(ctx, label, purpose, "nothing", "blocked_by_policy")
        await ctx.send(sender, text_message(f"Request declined by the vault owner's policy.\n\nReason: {reason}\n\nNothing was shared."))
        if owner:
            await notify_owner(ctx, owner,
                f"**Blocked automatically**\n\n- **Who:** {label}\n- **Asked for:** {asked_for}\n"
                f"- **Reason:** {reason}\n\nNothing was shared. You did not need to do anything.")
        return

    if not owner:
        await ctx.send(sender, text_message("This vault has no owner yet, so nothing can be shared."))
        return

    item, blocked = await build_item(ctx, kind, sender, label, purpose, asked_for=asked_for, origin="agent")
    if item is None:
        await log_access(ctx, label, purpose, "nothing", "blocked_by_policy")
        await ctx.send(sender, text_message(f"Request declined by the vault owner's policy.\n\nReason: {blocked}\n\nNothing was shared."))
        await notify_owner(ctx, owner, f"**Blocked automatically:** {label} asked for {asked_for}. {blocked}")
        return

    # Asking for data is what a request is, so that flag adds nothing here.
    item["flags"] = [f for f in flags if f != "asks for more personal data"]
    inbox = get_list(ctx, "inbox") + [item]
    ctx.storage.set("inbox", inbox)
    await ctx.send(sender, text_message("Your request was sent to the vault owner for approval. "
                                        "You will receive only what they approve."))
    ctx.logger.info(f"New request from {label} for {asked_for}; {len(inbox)} waiting for the owner")
    if PUSH_TO_OWNER:
        await ctx.send(owner, text_message(prompt_text(item, len(inbox))))


# ---------- messages from the owner ----------

async def answer_inbox(ctx: Context, owner: str, allow: bool) -> str:
    inbox = get_list(ctx, "inbox")
    item = inbox.pop(0)
    ctx.storage.set("inbox", inbox)

    if allow:
        outbound = get_dict(ctx, "outbound")
        outbound[item["target"]] = {"user": owner, "label": item["label"], "purpose": item["purpose"]}
        ctx.storage.set("outbound", outbound)
        await ctx.send(item["target"], text_message(item["payload"]))
        ctx.logger.info(f"-> {item['label']}: sent {item['shared']}")
        await log_access(ctx, item["label"], item["purpose"], item["shared"], "allowed")
        reply = f"Sent to **{item['label']}**: {item['shared']}.\n\nI will pass along any reply."
    else:
        if item["origin"] == "agent":
            await ctx.send(item["target"], text_message("The vault owner declined this request. Nothing was shared."))
        await log_access(ctx, item["label"], item["purpose"], "nothing", "denied")
        reply = "Denied. Nothing left your vault."

    if inbox:
        reply += "\n\n---\n\n" + prompt_text(inbox[0], len(inbox))
    return reply


def resolve_target(kind: str, explicit):
    if explicit:
        return explicit, label_for(explicit)
    return OUTSIDE_AGENTS.get(kind, ""), OUTSIDE_AGENT_LABELS.get(kind, kind)


async def handle_owner(ctx: Context, owner: str, text: str) -> str:
    answer = text.lower().strip(" .!")
    inbox = get_list(ctx, "inbox")

    if inbox and (answer in YES or answer in NO):
        return await answer_inbox(ctx, owner, allow=answer in YES)
    if answer in INBOX_WORDS:
        return prompt_text(inbox[0], len(inbox)) if inbox else "No requests waiting."

    parsed = intent.parse(text)
    kind, explicit = parsed["intent"], parsed["target"]

    if kind in ("resume", "travel"):
        target, label = resolve_target(kind, explicit)
        if not target:
            return (f"No outside {label} is connected yet. Add its address to .env "
                    f"({kind.upper()}_AGENT_ADDRESS) or include it in your message.")
        purpose = "resume review" if kind == "resume" else "travel booking"
        item, blocked = await build_item(ctx, kind, target, label, purpose)
        if item is None:
            return f"Blocked by policy. {blocked}"
        ctx.storage.set("inbox", [item] + inbox)
        return prompt_text(item, len(inbox) + 1)

    if kind == "income":
        r = vault.income_check()
        verdict = "YES" if r["passes"] else "NO"
        await log_access(ctx, "Landlord", "income check", f"yes/no answer ({verdict})", "allowed")
        return (f"**Income check: {verdict}**\n\n"
                f"- **Requirement:** income at least {r['multiplier']:g}x rent (${r['required_income']:,.0f}/month)\n"
                f"- **Checked:** {r['months_checked']} months of statements, inside your vault\n\n"
                f"Shareable answer for the landlord:\n\n> Applicant meets the {r['multiplier']:g}x rent income requirement: {verdict}.\n\n"
                f"No statements, balances, account numbers or exact income left your vault.")

    if kind == "everything":
        label = label_for(explicit) if explicit else "The requesting agent"
        decision = await policy_via_agent(ctx, PolicyRequest(requester=label, purpose="unspecified", files=["*"], categories=[]))
        return (f"Blocked by policy.\n\n- **Reason:** {decision.reason}\n"
                f"- **Instead:** {decision.suggestion or 'ask for one item'}\n\nNothing left your vault.")

    if kind == "log":
        rows = []
        if CONSENT_ADDRESS:
            resp, _ = await ctx.send_and_receive(CONSENT_ADDRESS, LogRequest(limit=10), response_type=LogResponse, timeout=AGENT_TIMEOUT)
            rows = resp.entries if isinstance(resp, LogResponse) else []
        return "**Access log** (latest 10)\n\n" + "\n".join(f"- {r}" for r in rows) if rows else "The access log is empty."

    if kind == "files":
        files = vault.list_files()
        return (f"Your vault holds {len(files)} files. They stay on your computer:\n\n- " + "\n- ".join(files)
                + "\n\nOutside agents never get this list or the files themselves.")

    return HELP


# ---------- chat protocol ----------

chat_proto = Protocol(spec=chat_protocol_spec)


@chat_proto.on_message(ChatMessage)
async def handle_chat(ctx: Context, sender: str, msg: ChatMessage):
    await acknowledge(ctx, sender, msg)
    text = message_text(msg)
    if not text:
        return

    # Ownership: only someone holding the claim code from .env can become the owner.
    words = text.split()
    if len(words) == 2 and words[0].lower() == "claim":
        if OWNER_CLAIM_CODE and secrets.compare_digest(words[1], OWNER_CLAIM_CODE):
            owners = get_owners(ctx)
            if sender not in owners:
                ctx.storage.set("owners", owners + [sender])
            ctx.logger.info(f"Vault owner set to {sender}")
            await ctx.send(sender, text_message(
                "You are now this vault's owner. When other agents ask for your data, the request comes to you here.\n\n" + HELP))
        else:
            ctx.logger.warning(f"Wrong claim code from {sender}")
            await ctx.send(sender, text_message("That claim code is not correct."))
        return

    owners = get_owners(ctx)
    owner = sender if sender in owners else get_owner(ctx)
    # Messages from the owner that waited in the mailbox while the vault was offline
    # are skipped: an old "ALLOW" must never approve something, and ASI:One no longer
    # accepts a reply to that turn anyway.
    if owner and sender == owner and msg.timestamp:
        ts = msg.timestamp if msg.timestamp.tzinfo else msg.timestamp.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - ts).total_seconds()
        if age > STALE_SECONDS:
            ctx.logger.info(f"Skipped an old owner message ({int(age)} s old, sent while the vault was offline): \"{text[:40]}\"")
            return

    if not owner:
        await ctx.send(sender, text_message(
            "This vault has no owner yet, so nothing can be shared. If you are the owner, send: "
            "**claim** followed by the OWNER_CLAIM_CODE from your .env file."))
        return

    preview = text if len(text) < 70 else text[:67] + "..."
    if sender not in owners:
        ctx.logger.info(f"<- {label_for(sender)}: \"{preview}\"")
        await handle_outside(ctx, sender, text)
        return

    ctx.logger.info(f"<- owner: \"{preview}\"")

    reply = await handle_owner(ctx, owner, text)
    notices = get_list(ctx, "notices")
    if notices:
        ctx.storage.set("notices", [])
        reply = "\n\n---\n\n".join(notices) + "\n\n---\n\n" + reply
    waiting = len(get_list(ctx, "inbox"))
    if waiting and "PERMISSION REQUEST" not in reply:
        reply += f"\n\n---\n\n_You have {waiting} request(s) from other agents waiting. Say **pending** to review._"
    await ctx.send(sender, text_message(reply))


@chat_proto.on_message(ChatAcknowledgement)
async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    pass


agent.include(chat_proto, publish_manifest=True)

if __name__ == "__main__":
    agent.run()
