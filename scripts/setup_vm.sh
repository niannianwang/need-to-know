#!/usr/bin/env bash
# One-time setup on a fresh Debian VM: runs the Redactor and Consent Agent 24/7.
# The Vault Keeper stays on your own computer (your files never leave it).
#
#   curl -fsSL https://raw.githubusercontent.com/niannianwang/need-to-know/main/scripts/setup_vm.sh | bash
#
# It asks for REDACTOR_SEED and CONSENT_SEED. Paste the same values as in your
# laptop's .env, so the agents keep their addresses, mailboxes and listings.
set -euo pipefail

REPO=https://github.com/niannianwang/need-to-know.git
DIR="$HOME/need-to-know"

echo "==> Installing git and Python"
sudo apt-get update -qq
sudo apt-get install -y -qq git python3 python3-venv python3-pip >/dev/null

echo "==> Getting the code"
if [ -d "$DIR/.git" ]; then git -C "$DIR" pull -q; else git clone -q "$REPO" "$DIR"; fi
cd "$DIR"

echo "==> Installing Python packages (takes a minute or two)"
python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt

if [ ! -f .env ]; then
  echo "==> Seeds (input is hidden; copy them from your laptop's .env)"
  read -rsp "REDACTOR_SEED: " REDACTOR_SEED </dev/tty; echo
  read -rsp "CONSENT_SEED: " CONSENT_SEED </dev/tty; echo
  umask 077
  printf 'REDACTOR_SEED=%s\nCONSENT_SEED=%s\n' "$REDACTOR_SEED" "$CONSENT_SEED" > .env
fi

echo "==> Checking addresses"
.venv/bin/python - <<'EOF'
import sys; sys.path.insert(0, ".")
from need_to_know.config import REDACTOR_SEED, CONSENT_SEED, address_from_seed
print("Redactor      ", address_from_seed(REDACTOR_SEED))
print("Consent Agent ", address_from_seed(CONSENT_SEED))
EOF
echo "    These must match your listings:"
echo "    Redactor       agent1qwuf27h33dhkepuk7t4hzanzjl68tjvxzphpx3hpgh2fuhgggapc2zq0hx2"
echo "    Consent Agent  agent1q09z4jknumhkem3627v4uy8ctvs0qnvawurywfdlf326ff6ve827qlgmm32"

echo "==> Creating services that start on boot and restart if they crash"
for name in redactor consent_agent; do
  sudo tee "/etc/systemd/system/ntk-$name.service" >/dev/null <<EOF
[Unit]
Description=Need-to-Know $name
After=network-online.target
Wants=network-online.target

[Service]
User=$USER
WorkingDirectory=$DIR
ExecStart=$DIR/.venv/bin/python agents/$name.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
done
sudo systemctl daemon-reload
sudo systemctl enable --now ntk-redactor ntk-consent_agent
sleep 8

echo
echo "==> Status"
systemctl --no-pager --lines=0 status ntk-redactor ntk-consent_agent | grep -E "ntk-|Active:"
echo
echo "Done. Watch the logs with:  journalctl -fu ntk-redactor -u ntk-consent_agent"
echo "Now STOP the Redactor and Consent Agent on your laptop (Ctrl+C), so only one copy answers."
