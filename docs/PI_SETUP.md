# Phase 2 — Raspberry Pi setup

Goal (from PROJECT_STATUS.md): the Pi boots Raspberry Pi OS Lite 64-bit, you can SSH in by key from
the Mac, `flightwall.local` resolves, rpi-rgb-led-matrix is built, the repo is cloned and `pytest`
passes on the Pi.

Time: about 1 to 1.5 hours, most of it waiting for downloads and compiles.

**Nothing in this phase needs the bonnet, panels or LED power supply.** Keep the bonnet off the Pi
for now; it goes on in Phase 3. Wi-Fi name/password and SSH keys never go into the repo.

## What you need

- Raspberry Pi 4 (2 GB), official 5.1 V / 3 A USB-C supply.
- A microSD card. The SanDisk High Endurance 32 GB is the long-term card. Until it arrives, **any
  microSD card of 16 GB or more works** — everything below is scripted, so moving to the new card
  later just means repeating this guide (about an hour).
- A microSD reader for the Mac (built-in slot or USB adapter).
- The Mac, on the same Wi-Fi network the Pi will use. The Pi 4 supports 2.4 GHz and 5 GHz.
- Not needed: keyboard, monitor, micro-HDMI cable (keep it handy only for troubleshooting).

## Step 1 — Make an SSH key on the Mac (2 min)

Open **Terminal** on the Mac and check whether you already have a key:

```bash
ls ~/.ssh/id_ed25519.pub
```

If it says "No such file", create one (press Enter to accept the location; a passphrase is
optional but recommended — macOS remembers it in Keychain):

```bash
ssh-keygen -t ed25519 -C "scott-mac"
```

This key is how the Mac logs in to the Pi without a password. The private half (`id_ed25519`, no
`.pub`) never leaves the Mac.

## Step 2 — Flash the card with Raspberry Pi Imager (10–15 min)

Copy the Mac's public key to the clipboard first (prints nothing):

```bash
pbcopy < ~/.ssh/id_ed25519.pub
```

1. Install Raspberry Pi Imager from <https://www.raspberrypi.com/software/> (drag it to
   Applications) and open it. Insert the microSD card; if macOS asks about the card, click Ignore.
2. Work down Imager's tabs, clicking **Next** after each:
   - **Device:** Raspberry Pi 4.
   - **OS:** *Raspberry Pi OS (other)* → **Raspberry Pi OS Lite (64-bit)**.
     (Lite = no desktop. The LED library's author strongly advises against running a desktop.)
   - **Storage:** the microSD card (check the size; never pick another drive). Large cards
     (e.g. 512 GB) are fine.
   - **Customisation** sub-tabs:

     | Sub-tab | Value |
     |---|---|
     | Hostname | `flightwall` |
     | Localisation | capital city Washington, D.C.; time zone **America/Chicago**; keyboard `us` |
     | User | lower-case username, e.g. `bashless`, and a password (needed for `sudo`) |
     | Wi-Fi | **Secure network**; SSID and password exactly as written; Hidden SSID unchecked |
     | Remote access | **Enable SSH** → **Use public key authentication** → paste (⌘V) the key → **Add** |
     | Raspberry Pi Connect | off |
     | Interfaces & Features (if shown) | all off |

   - **Writing:** review the summary → **Write** → **I understand, erase and write**. Let it write
     and verify (5–10 min), then **Finish** and remove the card.

## Step 3 — First boot (5 min)

1. Put the card in the Pi (underside, contacts facing the board). Leave the bonnet off.
2. Plug in the USB-C supply. The red LED stays on; the green LED flickers while it boots.
3. The first boot resizes the card and joins Wi-Fi; it can take **2–3 minutes** and may reboot once.

## Step 4 — Connect from the Mac (2 min)

```bash
ping -c 3 flightwall.local
ssh bashless@flightwall.local          # use the username you chose
```

The first time, type `yes` to trust the Pi's fingerprint. You should get a prompt like
`bashless@flightwall:~ $` with no password asked (only your key passphrase, if you set one).

Optional convenience — add this to `~/.ssh/config` on the Mac so `ssh flightwall` is enough:

```
Host flightwall
    HostName flightwall.local
    User bashless
```

If `flightwall.local` doesn't resolve, see "If something goes wrong" below.

## Step 5 — Give the Pi read-only access to the GitHub repo (5 min)

The repo is private, so the Pi needs its own key. It gets a **read-only deploy key**: the Pi can
pull code but can never push or touch other repos. All development happens on the Mac.

On the **Pi** (in the SSH session):

```bash
sudo apt update && sudo apt install -y git
ssh-keygen -t ed25519 -C "flightwall-pi-deploy" -f ~/.ssh/id_ed25519 -N ""
cat ~/.ssh/id_ed25519.pub
```

Copy the line that starts with `ssh-ed25519`. On GitHub: repo **flightwall → Settings → Deploy
keys → Add deploy key**, title `flightwall-pi`, paste the key, leave **Allow write access
unchecked**, Add key.

Back on the Pi:

```bash
ssh -T git@github.com               # type "yes"; expect "...successfully authenticated..."
git clone git@github.com:scottbrodrick/flightwall.git ~/flightwall
cd ~/flightwall
```

## Step 6 — Prepare the OS (15–25 min, mostly waiting)

```bash
cd ~/flightwall
sudo tools/pi/setup-os.sh
sudo reboot
```

`setup-os.sh` updates every package, installs build tools (git, compiler, cmake, Python headers,
Cython), sets the time zone, **turns off the on-board audio** (it uses the same timing hardware the
LED driver needs; the library refuses to run while it's on), and reserves CPU core 3 for refreshing
the panels (reduces flicker). It's safe to run again; it skips anything already done and keeps a
backup of `cmdline.txt`.

The SSH session drops at the reboot. Wait about a minute and reconnect with `ssh flightwall`.

## Step 7 — Build the LED library and the FlightWall environment (15–20 min)

```bash
cd ~/flightwall
tools/pi/install-dev.sh            # no sudo
```

This downloads rpi-rgb-led-matrix at a pinned version into `~/src/rpi-rgb-led-matrix`, compiles
it and its demo programs (used in Phase 3), creates a Python virtual environment in
`~/flightwall/.venv`, builds the `rgbmatrix` Python module into it, installs FlightWall, and runs
the test suite. It ends with the pytest summary (expected: `23 passed`).

## Step 8 — Health check and report back

```bash
tools/pi/check-pi.sh
```

It changes nothing; it prints PASS / WARN / FAIL for 64-bit OS, hostname, time zone and clock,
Wi-Fi and signal, internet, audio off, CPU core reserved, temperature, under-voltage, LED library,
Python modules, tests and GitHub access. **Paste the whole output into the project thread** so the
results can be recorded in TESTING.md and Phase 2 closed.

## Step 9 — Optional: VS Code on the Mac, editing on the Pi

For Phase 3 hardware work it's handy to edit and run on the Pi from VS Code:
install the **Remote - SSH** extension, then *Command Palette → Remote-SSH: Connect to Host →
flightwall*, and open the `~/flightwall` folder. Normal development (simulator, data, rendering)
stays on the Mac.

## Day-to-day commands

| Task | Command (on the Pi, in `~/flightwall`) |
|---|---|
| Get latest code | `git pull` |
| Run tests | `.venv/bin/python -m pytest -q` |
| Health check | `tools/pi/check-pi.sh` |
| Temperature / under-voltage | `vcgencmd measure_temp; vcgencmd get_throttled` |
| OS updates | `sudo apt update && sudo apt full-upgrade -y` |
| Shut down before unplugging | `sudo shutdown -h now` (wait for the green LED to stop) |

Programs that drive the LEDs run with `sudo` (the library needs root for precise GPIO timing, then
drops privileges), e.g. in Phase 3: `sudo .venv/bin/python …`.

## About the fan

The HighPi Pro fan is not needed for Phase 2 — an idle Pi 4 without a case stays well within limits
(check-pi.sh reports the temperature). Whether the fan can sit alongside the bonnet is still open
(HARDWARE.md §7 #4); we'll settle that in Phase 3 with both in hand.

## If something goes wrong

| Symptom | Fix |
|---|---|
| `flightwall.local` not found after 5 minutes | Check the Pi shows up in your router's device list. If it does, `ssh bashless@<its IP>`. If not, Wi-Fi details were likely mistyped: re-flash (Imager remembers the settings). 5 GHz-only networks with DFS channels sometimes fail — try the 2.4 GHz network. |
| `Permission denied (publickey)` | The Mac key wasn't loaded into Imager. Re-flash, making sure the SSH public key field contains the `ssh-ed25519 …` line. |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` after a re-flash | Expected. On the Mac: `ssh-keygen -R flightwall.local`, then connect again. |
| `ssh -T git@github.com` says permission denied | Deploy key not added, or added to a different repo. Repeat Step 5. |
| Lightning-bolt / `get_throttled` not `0x0` | Use the official 5.1 V / 3 A supply directly; avoid USB hubs and long thin cables. |
| install-dev.sh fails while building `rgbmatrix` | Paste the last ~30 lines of output into the thread. Re-running is safe. |

## Moving to the High Endurance card later

Repeat Steps 2–8 on the new card. Before Step 5, delete the old deploy key on GitHub (or keep it and
reuse it by not generating a new one — simpler to just replace it). The Mac will warn about a
changed host key; see the table above.
