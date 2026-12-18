"""Settings loaded from .env, plus agent addresses derived from seeds."""
import os
from pathlib import Path

from dotenv import load_dotenv
from uagents.crypto import Identity

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

ASIONE_API_KEY = os.getenv("ASIONE_API_KEY", "")
ASIONE_BASE_URL = os.getenv("ASIONE_BASE_URL", "https://api.asi1.ai/v1")
ASIONE_MODEL = os.getenv("ASIONE_MODEL", "asi1")

VAULT_DIR = ROOT / os.getenv("VAULT_DIR", "demo_vault")
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

VAULT_SEED = os.getenv("VAULT_SEED", "")
OWNER_CLAIM_CODE = os.getenv("OWNER_CLAIM_CODE", "")
REDACTOR_SEED = os.getenv("REDACTOR_SEED", "")
CONSENT_SEED = os.getenv("CONSENT_SEED", "")

# Agents bought from other builders. Fill these in .env once you buy them.
OUTSIDE_AGENTS = {
    "resume": os.getenv("RESUME_AGENT_ADDRESS", ""),
    "travel": os.getenv("TRAVEL_AGENT_ADDRESS", ""),
    "summary": os.getenv("SUMMARY_AGENT_ADDRESS", ""),
}
OUTSIDE_AGENT_LABELS = {
    "resume": os.getenv("RESUME_AGENT_LABEL", "Resume Reviewer"),
    "travel": os.getenv("TRAVEL_AGENT_LABEL", "Travel Agent"),
    "summary": os.getenv("SUMMARY_AGENT_LABEL", "Summarizer"),
}


# Names for agents you know, e.g. AGENT_NAMES=agent1qabc...=Travel Bot;agent1qdef...=Landlord Bot
AGENT_NAMES = dict(
    pair.split("=", 1) for pair in os.getenv("AGENT_NAMES", "").split(";") if "=" in pair
)
AGENT_NAMES = {k.strip(): v.strip() for k, v in AGENT_NAMES.items()}


def address_from_seed(seed: str) -> str:
    return Identity.from_seed(seed, 0).address if seed else ""


# Our own agents run on the same laptop, so their addresses come from their
# seeds. An explicit address in .env wins if one is set.
REDACTOR_ADDRESS = os.getenv("REDACTOR_ADDRESS") or address_from_seed(REDACTOR_SEED)
CONSENT_ADDRESS = os.getenv("CONSENT_ADDRESS") or address_from_seed(CONSENT_SEED)


def require_seed(name: str, seed: str) -> str:
    if not seed:
        raise SystemExit(
            f"{name} is missing from .env. Run `python scripts/setup_env.py` once to create seeds."
        )
    return seed
