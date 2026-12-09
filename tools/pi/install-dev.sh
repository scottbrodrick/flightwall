#!/usr/bin/env bash
# FlightWall — build the LED matrix library and set up the Python environment.
#
# Run ON THE PI as your normal user (NOT sudo), from the repo root:
#     tools/pi/install-dev.sh
# Run tools/pi/setup-os.sh and reboot first. Safe to run more than once.
#
# Result:
#   ~/src/rpi-rgb-led-matrix   library source at a pinned commit + compiled demo programs
#   <repo>/.venv               Python virtual environment with rgbmatrix + flightwall (+ pytest)
set -euo pipefail

# Pinned so every rebuild is identical. Bump deliberately and record it in CHANGELOG.md.
RGBMATRIX_REPO=https://github.com/hzeller/rpi-rgb-led-matrix.git
RGBMATRIX_REF=${RGBMATRIX_REF:-faa35bb36e7bccee78dd8b433216f172d4a1a2d2}   # master, 2026-12-05
RGBMATRIX_DIR=$HOME/src/rpi-rgb-led-matrix

REPO_ROOT=$(cd "$(dirname "$0")/../.." && pwd)
VENV=$REPO_ROOT/.venv

say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
ok()  { printf '    \033[32mOK\033[0m  %s\n' "$*"; }
die() { printf '\n\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

[[ $EUID -ne 0 ]] || die "Run as your normal user, without sudo."
command -v cmake >/dev/null && command -v cython3 >/dev/null \
  || die "Build tools missing. Run:  sudo tools/pi/setup-os.sh  then reboot."
# The rgbmatrix bindings compile against Pillow's C header Imaging.h, which Debian ships in
# python3-pil. The venv must then use that same system Pillow at run time (the binding reads
# Pillow's internal image struct), so it is created with --system-site-packages.
PYINC=$(python3 -c 'import sysconfig; print(sysconfig.get_path("include"))')
[[ -f $PYINC/Imaging.h ]] \
  || die "Pillow C headers missing ($PYINC/Imaging.h). Run:  sudo apt install -y python3-pil"

say "1/5 Getting rpi-rgb-led-matrix ($RGBMATRIX_REF)"
mkdir -p "$(dirname "$RGBMATRIX_DIR")"
if [[ ! -d $RGBMATRIX_DIR/.git ]]; then
  git clone "$RGBMATRIX_REPO" "$RGBMATRIX_DIR"
fi
git -C "$RGBMATRIX_DIR" fetch --quiet origin
git -C "$RGBMATRIX_DIR" -c advice.detachedHead=false checkout --quiet "$RGBMATRIX_REF"
ok "At $(git -C "$RGBMATRIX_DIR" log -1 --format='%h %cs')"

say "2/5 Compiling the C++ library and demo programs (about 2-5 minutes)"
make -C "$RGBMATRIX_DIR/examples-api-use" -j2
ok "Demo program: $RGBMATRIX_DIR/examples-api-use/demo"

say "3/5 Creating Python virtual environment at $VENV"
if [[ -f $VENV/pyvenv.cfg ]] && ! grep -q '^include-system-site-packages = true' "$VENV/pyvenv.cfg"; then
  echo "    Existing .venv cannot see the system Pillow; recreating it"
  rm -rf "$VENV"
fi
[[ -x $VENV/bin/python ]] || python3 -m venv --system-site-packages "$VENV"
"$VENV/bin/pip" install --quiet --upgrade pip
ok "$("$VENV/bin/python" --version)"

say "4/5 Building the rgbmatrix Python bindings (about 5-10 minutes on a Pi 4)"
"$VENV/bin/pip" install "$RGBMATRIX_DIR"
"$VENV/bin/python" -c "import rgbmatrix; print('    rgbmatrix imported from', rgbmatrix.__file__)"

say "5/5 Installing FlightWall and running the tests"
"$VENV/bin/pip" install --quiet -e "$REPO_ROOT[dev]"
pil=$("$VENV/bin/python" -c 'import PIL; print(PIL.__file__)')
[[ $pil == /usr/lib/python3/* ]] && ok "Pillow from system package: $pil" \
  || die "Pillow is loading from $pil, not the system package. Run:  .venv/bin/pip uninstall -y pillow  and re-run this script."
( cd "$REPO_ROOT" && "$VENV/bin/python" -m pytest -q )

say "All done. Next:  tools/pi/check-pi.sh"
