# Deepace KC908 — ham_memory KCApp

The KC908 is an SDR / spectrum analyser with a signal source, not a transceiver with a codeplug. Its channels live in the **ham_memory** KCApp (source: `kcapp-sdk/c/apps/ham_memory.c`), which reads a plain CSV from its sandboxed storage on the SD card: `apps/data/ham_memory/memories.csv`. There is nothing to back up on the radio itself; the file is regenerated from the plan.

| File | What |
|---|---|
| `program.py` | Turns the plan into `memories.csv` and writes it to the KC908 SD card (auto-detected by `sdr_908.kc` / `KC908-SYSTEM.log`). `--dry` previews, `--sd` picks the card, `-o` writes a local file. |
| `radio.toml` | Limits (512 memories, 16 zones, 15-char names) and groups. |

## Procedure

1. Take the SD card out of the KC908 and mount it on the PC.
2. `python3 program.py --dry`: check the channel count and zones.
3. `python3 program.py`: writes `apps/data/ham_memory/memories.csv`.
4. Make sure `apps/ham_memory.kcapp` is on the card (build it from `kcapp-sdk`), put the card back, open **Home → Apps → ham_memory**.

## File format

```
# callsign YT7OP
zone,name,rx_hz,tx_hz,ctcss_tx_x10,ctcss_rx_x10,mode
FAV,RU726 BNS,439075000,431475000,0,0,FM
```

Zones are the profile group labels, in profile order. `mode` is `FM` (25 kHz, ±5 kHz) or `NFM` (12.5 kHz, ±2.5 kHz). Tones are tenths of a hertz, 0 = none. TX power is set in the app (it starts at the source's maximum, as `profile.toml` asks).

## Using the app

| Key | RX | TX |
|---|---|---|
| Knob | Turns whatever ENTER selected: channel, zone, volume, squelch, TX power, mic gain, mic, ports, scan (off / this zone / all zones; any key stops it) | same |
| ENTER | Next knob target | |
| F1 | Next zone | |
| F2 | Monitor (open squelch) / squelch | |
| F3 | Reverse (listen on the repeater input) | 1750 Hz tone burst (1 s) |
| F4 | Tap: PTT on (latching). Hold: talk while held | Tap: PTT off |
| F5 | Exit | Exit |

TX uses the firmware's FM modulator with the mic as its audio source: on firmware 1.5.0 the mic and the live TX IQ source exclude each other, so **no CTCSS on transmit** (repeaters that need an access tone will not open; the 1750 Hz burst works). Tap F4 to latch, hold F4 to talk; 180 s timeout. The KC908V receives only on P2 and transmits only on P1, so TX needs its own antenna or load on P1. If you hear nothing, check the device's receiver volume (`RX_VOLUME`), which the app's audio goes through.

## Gotchas

- The app's data folder is named after the `.kcapp` file (seen on the card: `apps/data/pocsag/`, `apps/data/ism_analyzer/`). Keep the file name `ham_memory.kcapp`, or change `data_dir` in `radio.toml` to match.
- Commas in channel names become spaces (the app's CSV reader has no quoting).
