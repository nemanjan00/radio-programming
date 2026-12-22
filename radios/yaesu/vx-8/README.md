# Yaesu VX-8DR

ID block `AH29D` (VX-8DR, the E version: 50/144/430 MHz TX, built-in APRS TNC, GPS on the mic/clip).
Programmed through CHIRP's `VX8DRadio` driver over the clone cable on the DATA jack
(CH343 USB serial, `/dev/ttyACM0`, 38400 baud).

## Clone mode

Power off, hold **[F/W]** and power on: `CLONE` appears.

- Radio -> PC (backup): start `backup.py`, then press **[BAND]** on the radio.
- PC -> radio (write): press **[MODE]** on the radio (`-WAIT-`), then run `program.py --upload IMG`.

A download is ~65 KB and takes about a minute.

## Workflow

```
python3 backup.py                    # backups/vx8-VX-8DR-<ts>.img, checksums checked
python3 program.py --dry             # plan preview
python3 program.py                   # backups/vx8-planned-<ts>.img built from the newest backup
python3 program.py --upload backups/vx8-planned-<ts>.img
python3 backup.py                    # read back to verify
```

`program.py` builds on a real backup, so APRS, DTMF and menu settings not managed here stay as they are.
It erases all 900 memories, writes the plan from memory 1, puts each group into its own bank
(banks 1-9 renamed FAV/VHF/UHF/SIMP/PMR/APRS/AIR/CBAM/CBFM; air band and CB are outside the TX bands, so receive only) and sets the APRS callsign, the opening message and beep off.

## Gotchas

- CHIRP's `apply_ff_padded_yaesu` (opening message) does `size() / 8` and crashes on Python 3
  with a float range. `program.py` writes `opening_message` directly in the memory map.
- CHIRP's VX-8 driver has no NFM mode: PMR446 channels are written as FM.
- The image's checksums are only refreshed by CHIRP at upload time; `program.py` calls
  `update_checksums()` before saving so the planned image is valid on its own.
- First backup (2026-12-22) had the old callsign YU4NOP as the APRS callsign, and 45 memories
  (PMR, old R0-R7X / RU0-RU10 repeater grid, RU726).
