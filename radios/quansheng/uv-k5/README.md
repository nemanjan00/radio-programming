# Quansheng UV-K5 — F4HWN Fusion v7.0.0

Connect by USB-C (`/dev/ttyACM0`, the radio shows up as "PUYA CDC DEMO") or the CH340 cable (`/dev/ttyUSB0`), 38400 baud. `port = "auto"` tries USB-C first, then the cable. Callsign/boot message, power and groups come from `../../../profile.toml`.

| File | What |
|---|---|
| `program.py` | Writes the shared plan: channels, names, scan lists (one per group), boot message. Verifies, then reboots the radio. `--dry` previews. |
| `k5io.py` | Minimal serial client: hello `0x0514`, read `0x051B`, write `0x051D`, reboot `0x05DD`. |
| `msg.py` | Packet framing, CRC, obfuscation (from uv-k1-k5v3-firmware-custom/tools/serialtool, MIT, muzkr). |
| `dumpfusion.py` | Backs up attributes, VFOs, settings and the first channels into `backups/`. |
| `dump.py` | Raw dump of 0x0000–0x1FFF. On Fusion that is channel data, **not** the classic K5 EEPROM. |
| `reference/f4hwn.chirp.v7.0.0.py` | CHIRP driver from the release: the authoritative memory map. |
| `cheatsheet/` | Printable key bindings (HTML source + 300 dpi A4 PNG). |
| `backups/` | `uvk5-*-2026-12-020941.bin`: pre-Fusion backups. `radio-calib-B000.bin`: calibration read from Fusion, identical to the pre-Fusion one. |

## Fusion serial address map

Fusion's compat address space (`App/driver/eeprom_compat.c`), **not** the classic K5 EEPROM:

| Address | Content |
|---|---|
| `0x0000 + 16*n` | Channel n (1024): freq/10 Hz, offset, codes, flags, step |
| `0x4000 + 16*n` | Channel name (10 chars, NUL padded) |
| `0x8000 + 2*n` | Attributes: low byte = band (bits 0–2), high byte = scan list number (0 none, 1–24, 25 all) |
| `0x880E + 4*i` | Scan list names (24 × 4 chars) |
| `0xA000` | Settings (`0xA0AF` power-on display, `0xA0C8`/`0xA0D8` boot message lines) |
| `0xB000–0xB1FF` | **Calibration: never write** |

## Gotchas

- Reading classic 0x1E00 shows all FF and looks like lost calibration. It isn't: calibration is at 0xB000.
- Never flash a V3/Fusion image onto a 2.x-bootloader DP32G030 K5 V1: that once bricked a radio (recover with SWD, `uv-k1-k5v3-firmware-custom/tools/unbrick_k5_v1`).
- PMR446 is narrow (NFM) and legally limited to 0.5 W. Power is set on the radio.
