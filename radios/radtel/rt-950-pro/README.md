# Radtel RT-950 Pro

Stock firmware, programmed over **Bluetooth LE** from Linux with `bleak`; no cable or CPS.

```
python3 backup.py          # read-only full image -> backups/rt950pro-<date>.img (~2.5 min)
python3 program.py --dry   # plan per zone + how many blocks would change (no radio)
python3 program.py         # backup, write changed blocks, read them back to verify
```

The radio's Bluetooth must be on and it must **not** be connected to the phone app (it stops
advertising). Address and limits are in `radio.toml`.

## Layout

One zone per group, zone name = group label: zone *z*, channel *n* is channel `(z-1)*99 + n`
(FAV 1, VHF 100-, UHF 199-, SIMP 298-, PMR 397-, APRS 496). Channels are written at the profile
power (`tx_power = "max"` -> High); PMR446 legally needs 0.5 W, so switch to low on the radio.

`program.py` only writes channel blocks `0x0000-0x77FF` (channels 1-960) and zone names `0xC000`.
Never written: channels 961-990 (`0x7800-`; older firmware keeps calibration-like data there),
VFOs, function settings, DTMF, FM/AM/SSB, APRS.

## Link

`rt950ble.py`. BLE service `FFE0`:

1. Write the fixed unlock frame `3F3F3F3F022E171D5E57252F57136256044B2342` to `FF31`
   (with response); the radio notifies `2121...` on `FFE1`, which is dropped.
2. Then the cable clone protocol over `FFE1` (write in 20-byte pieces, answers by notify):
   `PROGRAMBT9000U` -> ACK, `F` -> 16 bytes, `M` -> `RT-950`, 25-byte `SEND` frame -> ACK
   (picks one of 20 XOR keys), blocks `R`/`W`/`T` + addr + `0x80`, `E` to end.

MTU is pinned at 23, so a full read is ~2 blocks/s. The link drops now and then (once at block
~245 of 277); `rt950ble.run()` reconnects, redoes the handshake and resumes at the failed block.
The first connect sometimes fails in service discovery; it scans again and retries.

## Sources

- Memory map and protocol: [pe1hvh/chirp_radtel_rt950pro](https://github.com/pe1hvh/chirp_radtel_rt950pro)
  (`docs/memory-map.md`, `docs/protocol.md`, stock fw 0.29), from Nathan Barguss (2E0NBS)'s cable work.
- BLE unlock: [nivingoonesekera BLE bridge](https://github.com/nivingoonesekera/Radtel-RT-950Pro-BLE-bridge-for-CHIRP-and-CPS).
