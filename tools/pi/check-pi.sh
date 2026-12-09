#!/usr/bin/env bash
# FlightWall — Phase 2 health check. Read-only: changes nothing.
#
# Run ON THE PI from the repo root:   tools/pi/check-pi.sh
# Paste the whole output into the project thread so the results can be recorded.
set -uo pipefail

REPO_ROOT=$(cd "$(dirname "$0")/../.." && pwd)
VENV=$REPO_ROOT/.venv
pass=0; fail=0; warn=0
P() { printf '  \033[32mPASS\033[0m  %s\n' "$*"; pass=$((pass+1)); }
F() { printf '  \033[31mFAIL\033[0m  %s\n' "$*"; fail=$((fail+1)); }
W() { printf '  \033[33mWARN\033[0m  %s\n' "$*"; warn=$((warn+1)); }

echo "FlightWall Pi check — $(date '+%Y-%m-%d %H:%M %Z')"
echo "  Model:   $(tr -d '\0' </proc/device-tree/model 2>/dev/null)"
echo "  OS:      $(. /etc/os-release && echo "$PRETTY_NAME")"
echo "  Kernel:  $(uname -r)"
echo "  Memory:  $(free -m | awk '/Mem:/ {print $2" MB total, "$7" MB available"}')"
echo "  Disk /:  $(df -h / | awk 'NR==2 {print $2" size, "$4" free"}')"
echo "  Uptime:  $(uptime -p)"
echo

[[ $(uname -m) == aarch64 ]] && P "64-bit OS (aarch64)" || F "Not 64-bit: $(uname -m)"
[[ $(hostname) == flightwall ]] && P "Hostname is flightwall" || W "Hostname is $(hostname) (expected flightwall)"
[[ $(timedatectl show -p Timezone --value) == America/Chicago ]] && P "Time zone America/Chicago" \
  || W "Time zone is $(timedatectl show -p Timezone --value)"
[[ $(timedatectl show -p NTPSynchronized --value) == yes ]] && P "Clock synchronized (NTP)" || W "Clock not yet synchronized"

ip=$(ip -4 -o addr show wlan0 2>/dev/null | awk '{print $4}')
[[ -n $ip ]] && P "Wi-Fi connected, wlan0 $ip" || F "wlan0 has no IPv4 address"
if command -v iw >/dev/null; then
  sig=$(iw dev wlan0 link 2>/dev/null | awk '/signal/ {print $2" "$3}')
  [[ -n $sig ]] && echo "        Wi-Fi signal: $sig (better than -67 dBm is good)"
fi
getent hosts api.airplanes.live >/dev/null && P "Internet DNS works" || F "Cannot resolve api.airplanes.live"

if lsmod | grep -q '^snd_bcm2835'; then F "On-board audio module snd_bcm2835 is loaded (LED driver will refuse to run)"
else P "On-board audio disabled"; fi
grep -q 'isolcpus=' /proc/cmdline && P "CPU core 3 reserved for LED refresh" || W "isolcpus not active (run setup-os.sh and reboot)"

if command -v vcgencmd >/dev/null; then
  t=$(vcgencmd measure_temp | grep -o '[0-9.]*')
  awk "BEGIN{exit !($t < 70)}" && P "SoC temperature ${t} °C" || W "SoC temperature ${t} °C (high)"
  th=$(vcgencmd get_throttled | cut -d= -f2)
  [[ $th == 0x0 ]] && P "No under-voltage or throttling since boot (get_throttled=0x0)" \
    || F "get_throttled=$th — under-voltage or overheating has occurred since boot"
else
  W "vcgencmd not found; temperature/throttle not checked"
fi

[[ -x $HOME/src/rpi-rgb-led-matrix/examples-api-use/demo ]] && P "LED demo program built" || F "LED demo program not built (run install-dev.sh)"
if [[ -x $VENV/bin/python ]]; then
  "$VENV/bin/python" -c "import rgbmatrix" 2>/dev/null && P "rgbmatrix Python module imports" || F "rgbmatrix does not import"
  pil=$("$VENV/bin/python" -c "import PIL; print(PIL.__file__)" 2>/dev/null)
  [[ $pil == /usr/lib/python3/* ]] && P "Pillow is the system package (matches rgbmatrix build)" || F "Pillow not from system package: ${pil:-not importable}"
  "$VENV/bin/python" -c "import flightwall" 2>/dev/null && P "flightwall package imports" || F "flightwall does not import"
  if out=$(cd "$REPO_ROOT" && "$VENV/bin/python" -m pytest -q 2>&1 | tail -1); then P "pytest: $out"; else F "pytest: $out"; fi
else
  F "Virtual environment $VENV missing (run install-dev.sh)"
fi
git -C "$REPO_ROOT" fetch --quiet 2>/dev/null && P "GitHub reachable (git fetch works)" || W "git fetch failed (deploy key?)"
echo "        Repo at $(git -C "$REPO_ROOT" log -1 --format='%h %s' 2>/dev/null)"

echo
echo "Result: $pass passed, $warn warnings, $fail failed"
[[ $fail -eq 0 ]]
