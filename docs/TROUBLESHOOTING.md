# Troubleshooting

Known issues and fixes. Entries marked (expected) are common for this hardware class and will be
confirmed or removed as we test.

| Symptom | Likely cause | Fix |
|---|---|---|
| Panel shows overlapping / doubled rows (64×64) | Address E line on wrong pin | Flip the bonnet's E-line slide switch (expected) |
| Panel blank or garbled with default settings | Panel driver chip needs init sequence | Try `--led-panel-type=FM6126A`; check chip markings (expected) |
| Only half or a quarter of rows light, wrong order | Row address type | Try `--led-row-addr-type=1..5` / `--led-multiplexing` (expected) |
| Flicker, random sparkles | GPIO too fast for panel; audio module active | Increase `--led-slowdown-gpio`; disable onboard audio (`dtparam=audio=off`, blacklist `snd_bcm2835`) (expected) |
| Panels in wrong order | Ribbon on different port | Swap ribbons or set port order in config |
| Lightning-bolt icon / `get_throttled` ≠ 0 | Pi under-voltage | Use 5.1 V/3 A supply; in final build raise PSU trim to ~5.15 V, shorten/thicken Pi feed |
| Colors dim/reddish when lots of white | Voltage drop on panel power | Thicker/shorter wires, check fuse holder contacts |
| Web UI unreachable | Pi IP changed | Use `flightwall.local` (mDNS) or set DHCP reservation in router |
| `install-dev.sh`: `fatal error: Imaging.h: No such file or directory` building rgbmatrix | Pillow's C headers not installed | `sudo apt install -y python3-pil`, then re-run `tools/pi/install-dev.sh` (D-020) |
