"""Reads the local vault and pulls out the smallest useful piece for a task.
Nothing in here talks to the network."""
import re
from collections import defaultdict
from pathlib import Path
from typing import Dict, List

from pypdf import PdfReader

from .config import VAULT_DIR

BOILERPLATE = ("SAMPLE / DEMO", "FICTIONAL SAMPLE DOCUMENT")

RESUME_FILE = "resume_jordan_lee.pdf"
PASSPORT_FILE = "passport_info_SPECIMEN.pdf"
BANK_FILE = "bank_statements_oct_dec.pdf"
APARTMENT_FILE = "apartment_application_rent_info.pdf"


def list_files(vault: Path = VAULT_DIR) -> List[str]:
    return sorted(p.name for p in vault.iterdir() if p.is_file() and not p.name.startswith("."))


def read_file(name: str, vault: Path = VAULT_DIR) -> str:
    path = (vault / name).resolve()
    if path.parent != vault.resolve():  # no ../ tricks
        raise ValueError(f"{name} is not in the vault")
    if path.suffix.lower() == ".pdf":
        text = "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    else:
        text = path.read_text()
    lines = [ln for ln in text.splitlines() if not ln.strip().startswith(BOILERPLATE)]
    return "\n".join(lines).strip()


def resume_text(vault: Path = VAULT_DIR) -> str:
    return read_file(RESUME_FILE, vault)


def travel_facts(vault: Path = VAULT_DIR) -> Dict[str, str]:
    """Only what a booking needs: name as printed and the expiry date."""
    text = read_file(PASSPORT_FILE, vault)
    surname = re.search(r"Surname:\s*([A-Z' -]+?)\s{2,}", text)
    given = re.search(r"Given names:\s*([A-Z' -]+)", text)
    expiry = re.search(r"Date of expiry:\s*(.+)", text)
    return {
        "name": f"{given.group(1).strip()} {surname.group(1).strip()}" if surname and given else "unknown",
        "passport_expiry": expiry.group(1).strip() if expiry else "unknown",
    }


def _money(s: str) -> float:
    return float(s.replace(",", ""))


def income_check(vault: Path = VAULT_DIR) -> Dict[str, object]:
    """Answer 'is income at least Nx rent?' without sharing any statement."""
    bank = read_file(BANK_FILE, vault)
    apt = read_file(APARTMENT_FILE, vault)

    by_month: Dict[str, float] = defaultdict(float)
    for month, amount in re.findall(r"^(\d{2})/\d{2} Payroll Deposit .*? ([\d,]+\.\d{2}) ", bank, re.M):
        by_month[month] += _money(amount)
    monthly = min(by_month.values()) if by_month else 0.0  # lowest month, to be conservative

    rent_m = re.search(r"Monthly rent:\s*\$([\d,]+(?:\.\d{2})?)", apt)
    mult_m = re.search(r"at least (\d+(?:\.\d+)?)x", apt)
    rent = _money(rent_m.group(1)) if rent_m else 0.0
    multiplier = float(mult_m.group(1)) if mult_m else 3.0
    required = rent * multiplier

    return {
        "passes": bool(rent) and monthly >= required,
        "months_checked": len(by_month),
        "multiplier": multiplier,
        "rent": rent,
        "required_income": required,
        "lowest_monthly_income": monthly,
    }
