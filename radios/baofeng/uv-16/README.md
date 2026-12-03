# Baofeng UV-16 — firmware HN5RV01

No CHIRP driver of its own ([CHIRP #9833](https://chirpmyradio.com/issues/9833)). It speaks the UV-5R-family protocol and works with CHIRP's **Baofeng / BF-F8HP** driver (3 power levels, 2 bands). Program it through the Kenwood 2-pin jack with the CH340 K1 cable (`/dev/ttyUSB0`). The USB-C port only charges. Callsign/boot message, power and groups come from `../../../profile.toml`.

| File | What |
|---|---|
| `program.py` | Downloads, saves a `backups/uv16-before-write-*.img`, writes the plan (channels, names, power, boot message), uploads, re-downloads and verifies. `--dry` previews. |
| `radio.toml` | Limits and groups. |
| `backups/uv16-bf-f8hp-2026-12-03-1211.img` | Factory state as a CHIRP image (open in CHIRP as BF-F8HP). PMR 1–16 + `PAPAGAJ` 446.11875 CTCSS 186.2. |
| `backups/uv16-after-write-2026-12-03.img` | State after programming: the plan + `YT7OP`. |
| `backups/uv16-raw-2026-12-03-1210.bin` | Raw 0x2000 dump + 8-byte ident (main + aux block incl. calibration), from the probe. |

## Procedure

### Programming (every time)

1. Radio off, plug the K1 cable firmly into the 2-pin jack (CH340 → `/dev/ttyUSB0`), radio on. Leave it on a channel, not in a menu.
2. `python3 program.py --dry`: check the list fits (128/128), names are unique, and RU726 BNS is channel 0.
3. `python3 program.py`: downloads the radio, saves `backups/uv16-before-write-*.img`, writes the plan and boot message, uploads, re-downloads and prints the number of mismatches. The radio's own state (current channel, VFOs, menu settings) is kept.
4. Power-cycle the radio. If the splash shows garbage, power-cycle again before reading anything into it (see Gotchas).
5. Check on the radio: channel 0 = `RU726BN`, splash = `YT7OP`.

To go back to factory: open `backups/uv16-bf-f8hp-2026-12-03-1211.img` in CHIRP (Baofeng / BF-F8HP) and upload it.

### How the radio was first set up (2026-12-03)

1. **Identify.** The radio isn't in CHIRP under its own name. A read-only probe (`sync_in` only) tried each Baofeng CHIRP driver's handshake in turn. The UV-5R-family handshake answered with ident `AA 30 76 04 00 05 20 DD` and firmware `HN5RV01`. CHIRP #9833 confirms: use **BF-F8HP**.
2. **Back up before anything else.** Kept a raw dump from the probe (`uv16-raw-*.bin`, includes calibration) and a CHIRP image through BF-F8HP (`uv16-bf-f8hp-*.img`).
3. **Read limits from the image.** 128 memories, 7-char names, 3 power levels, VHF 136–174 / UHF 400–520 MHz → `radio.toml`.
4. **Fit the plan.** The full plan is 129 channels in band; APRS is dropped. Names are shortened to 7 characters and checked for collisions.
5. **Write.** `program.py`. The first upload failed on the handshake (nothing written). The fix was to reopen the port and retry, for downloads and uploads both.
6. **Verify.** Re-downloaded and compared all 128 channels (freq, TX freq, name, mode, tones, power): 0 mismatches. A byte diff against the factory image showed that only the channels and the power-on message changed.

## Identity

| What | Value |
|---|---|
| Ident (end of image) | `AA 30 76 04 00 05 20 DD` |
| Firmware message | `HN5RV01` |
| 6+power-on message | `151123H` |
| Limits | VHF 136–174, UHF 400–520 MHz |
| Memories | 128 (0–127), 7-char names, High/Med/Low |

## Gotchas

- 128 channels and 7-char names: APRS is left out (the radio can't decode it) so the plan fits exactly. Names are shortened by removing spaces and cutting to 7 characters (`RU726 BNS` → `RU726BN`). `program.py` fails if two short names collide.
- No scan lists or zones: every channel has scan on.
- The radio ignores the first handshake right after a transfer (download → upload, upload → verify), and CHIRP raises "No response from radio". `program.py` reopens the port and retries. A failed handshake writes nothing.
- CHIRP hides stdout once its drivers are imported. If a run seems to stop after the plan listing, catch the traceback into a file.
- After an upload the power-on screen showed garbled CJK characters until a power cycle. The message bytes at `0x1828` (line 1 + line 2, 7 chars each, space padded, `FF FF`) were clean ASCII each time. `WELCOME` and then `YT7OP` both displayed correctly after a restart. The factory text is also at `0x1EE0` in the aux block (next to `151123H` / `HN5RV01`), and CHIRP doesn't write that.
- Per the CHIRP issue, menu 41 R-TONE on some UV-16 units isn't in the BF-F8HP map. It survives an upload untouched.
- PMR446 is narrow (NFM) and legally limited to 0.5 W. Power is set on the radio (Low on this radio is ~1 W, so PMR from here is over the limit).
