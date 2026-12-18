"""Add random agent seeds to .env (if missing) and print each agent's address.
Never prints or changes ASIONE_API_KEY."""
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
env = ROOT / ".env"
text = env.read_text() if env.exists() else ""
existing = {line.split("=", 1)[0].strip(): line.split("=", 1)[1].strip()
            for line in text.splitlines() if "=" in line and not line.lstrip().startswith("#")}

added = []
for name in ("VAULT_SEED", "REDACTOR_SEED", "CONSENT_SEED"):
    if not existing.get(name):
        value = f"need-to-know-{name.lower()}-{secrets.token_hex(16)}"
        text = text.rstrip("\n") + ("\n" if text else "") + f"{name}={value}\n"
        existing[name] = value
        added.append(name)
if not existing.get("OWNER_CLAIM_CODE"):
    code = secrets.token_hex(4)
    text = text.rstrip("\n") + f"\nOWNER_CLAIM_CODE={code}\n"
    existing["OWNER_CLAIM_CODE"] = code
    added.append("OWNER_CLAIM_CODE")
env.write_text(text)
print("Added:", ", ".join(added) if added else "nothing, seeds already set")

from uagents.crypto import Identity  # noqa: E402
for name, label in (("VAULT_SEED", "Vault Keeper"), ("REDACTOR_SEED", "Redactor"), ("CONSENT_SEED", "Consent Agent")):
    print(f"{label:<14} {Identity.from_seed(existing[name], 0).address}")
print(f"\nTo become the vault's owner, send this to the Vault Keeper on ASI:One once:\n  claim {existing['OWNER_CLAIM_CODE']}")
