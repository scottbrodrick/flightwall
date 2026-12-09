#!/usr/bin/env bash
# FlightWall — one-time OS preparation for the Raspberry Pi 4.
#
# Run ON THE PI, from the repo root:   sudo tools/pi/setup-os.sh
# Safe to run more than once (every step checks before changing anything).
# Reboot afterwards:                   sudo reboot
#
# What it does (see docs/PI_SETUP.md for the why):
#   1. Checks this is a 64-bit Raspberry Pi OS.
#   2. Updates all packages.
#   3. Installs build tools needed for the LED matrix library and the app.
#   4. Sets the time zone to America/Chicago.
#   5. Turns off the on-board audio (it shares the timing hardware the LED driver needs).
#   6. Reserves CPU core 3 for refreshing the LED panels (reduces flicker).
set -euo pipefail

BOOT=/boot/firmware
CONFIG_TXT=$BOOT/config.txt
CMDLINE_TXT=$BOOT/cmdline.txt
ISOL="isolcpus=domain,managed_irq,3 nohz_full=3 rcu_nocbs=3 irqaffinity=0,1,2"
TZ_NAME="America/Chicago"

say()  { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
ok()   { printf '    \033[32mOK\033[0m  %s\n' "$*"; }
die()  { printf '\n\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "Run with sudo:  sudo $0"

say "1/6 Checking the system"
[[ $(uname -m) == aarch64 ]] || die "Expected 64-bit (aarch64), found $(uname -m). Re-flash with Raspberry Pi OS Lite (64-bit)."
[[ -f $CONFIG_TXT && -f $CMDLINE_TXT ]] || die "$CONFIG_TXT or $CMDLINE_TXT not found. Is this Raspberry Pi OS (Bookworm or later)?"
model=$(tr -d '\0' </proc/device-tree/model 2>/dev/null || echo unknown)
ok "Model: $model"
ok "OS: $(. /etc/os-release && echo "$PRETTY_NAME")"
[[ $model == *"Raspberry Pi 4"* ]] || echo "    NOTE: FlightWall is designed for a Pi 4; continuing anyway."

say "2/6 Updating packages (this can take 5-15 minutes)"
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get -y full-upgrade
ok "Packages up to date"

say "3/6 Installing build tools"
apt-get install -y --no-install-recommends \
  git build-essential cmake python3-dev python3-venv python3-pip cython3 python3-pil
ok "git, compiler, cmake, Python headers, venv, Cython, Pillow (with its C headers) installed"

say "4/6 Time zone"
timedatectl set-timezone "$TZ_NAME"
ok "Time zone: $(timedatectl show -p Timezone --value)"

say "5/6 Disabling on-board audio"
if grep -qE '^\s*dtparam=audio=on' "$CONFIG_TXT"; then
  sed -i -E 's/^\s*dtparam=audio=on/dtparam=audio=off/' "$CONFIG_TXT"
  ok "Changed dtparam=audio=on -> off in $CONFIG_TXT"
elif grep -qE '^\s*dtparam=audio=off' "$CONFIG_TXT"; then
  ok "Already off in $CONFIG_TXT"
else
  printf '\n# FlightWall: on-board audio conflicts with the LED matrix driver\ndtparam=audio=off\n' >>"$CONFIG_TXT"
  ok "Added dtparam=audio=off to $CONFIG_TXT"
fi
BL=/etc/modprobe.d/flightwall-blacklist-audio.conf
if [[ ! -f $BL ]]; then
  printf '# FlightWall: on-board audio conflicts with the LED matrix driver\nblacklist snd_bcm2835\n' >"$BL"
  ok "Blacklisted snd_bcm2835 ($BL)"
else
  ok "snd_bcm2835 already blacklisted"
fi

say "6/6 Reserving CPU core 3 for the LED refresh"
if grep -q 'isolcpus=' "$CMDLINE_TXT"; then
  ok "cmdline.txt already has isolcpus — left unchanged"
else
  cp "$CMDLINE_TXT" "$CMDLINE_TXT.flightwall-backup"
  # cmdline.txt must stay ONE line: append to the end of the first line.
  sed -i "1 s|\$| $ISOL|" "$CMDLINE_TXT"
  ok "Appended to cmdline.txt (backup: $CMDLINE_TXT.flightwall-backup)"
fi

say "Done. Reboot now so the audio and CPU changes take effect:"
echo "    sudo reboot"
