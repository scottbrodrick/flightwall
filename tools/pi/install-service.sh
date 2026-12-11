#!/usr/bin/env bash
# FlightWall — install and start the background service (starts at every boot).
#
# Run ON THE PI from the repo root:   sudo tools/pi/install-service.sh
# Undo:                               sudo tools/pi/install-service.sh --remove
# Requires config/flightwall.toml with your home location (see docs/LIVE_DATA.md).
set -euo pipefail

REPO=$(cd "$(dirname "$0")/../.." && pwd)
UNIT=/etc/systemd/system/flightwall.service

say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
ok()  { printf '    \033[32mOK\033[0m  %s\n' "$*"; }
die() { printf '\n\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "Run with sudo:  sudo tools/pi/install-service.sh"

if [[ ${1:-} == --remove ]]; then
  systemctl disable --now flightwall 2>/dev/null || true
  rm -f "$UNIT"
  systemctl daemon-reload
  ok "Service removed. Your config file is untouched."
  exit 0
fi

say "1/4 Checking the set-up"
[[ -x $REPO/.venv/bin/python ]] || die "No .venv in $REPO. Run tools/pi/install-dev.sh first."
[[ -f $REPO/config/flightwall.toml ]] \
  || die "No config/flightwall.toml yet. Create it first (docs/LIVE_DATA.md, step 2)."
"$REPO/.venv/bin/python" - "$REPO/config/flightwall.toml" <<'PY' || die "Fix the config file first."
import sys
from pathlib import Path
from flightwall.config import load_config
cfg = load_config(Path(sys.argv[1]))
if cfg.is_placeholder_location:
    sys.exit("    config/flightwall.toml still has the placeholder location; enter your home coordinates.")
print(f"    location set ({cfg.location.timezone}), radius {cfg.tracking.radius_miles:g} mi")
PY
ok "Config looks good"

say "2/4 Stopping anything else using the panels"
pkill -f 'flightwall.display.panel_test' 2>/dev/null || true
systemctl stop flightwall 2>/dev/null || true
ok "Done"

say "3/4 Installing $UNIT"
sed "s#@REPO@#$REPO#g" "$REPO/deploy/systemd/flightwall.service" > "$UNIT"
systemctl daemon-reload
systemctl enable --now flightwall
ok "Enabled (starts at boot) and started"

say "4/4 Checking it is running"
sleep 6
systemctl is-active --quiet flightwall || { journalctl -u flightwall -n 30 --no-pager; die "Service did not stay running (log above)."; }
journalctl -u flightwall -n 8 --no-pager
ok "Running. Watch the log with:  journalctl -u flightwall -f"
