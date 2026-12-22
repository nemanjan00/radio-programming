# Radtel RT-950 Pro

Runs **Ferrite 0.9.17** since 2026-12-21 (see [Ferrite](#ferrite)): channels go in with
`program_ferrite.py PORT` (the cable's device, or `ble:ID`). The rest of this section and Layout/Link describe
the stock firmware, programmed over **Bluetooth LE** from Linux with `bleak`; no cable or CPS.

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

`program.py` writes only blocks that differ: channels `0x0000-0x77FF` (1-960), zone names `0xC000`,
function settings `0x9000` (key beep and voice prompt from `profile.toml` [preferences]; nothing
else in the block changes) and the APRS block (callsign from `profile.toml`, SSID and the rest
kept; APRS stays off). Stock has no other callsign field. Never written: channels 961-990
(`0x7800-`; older firmware keeps calibration-like data there), VFOs, DTMF, FM/AM/SSB.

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

## No firmware flashing over BLE (tested 2026-12-21)

`PROGRAMBT9000U` -> `UPDATE` over BLE (the stock way into the bootloader) resets the radio at once: the
`UPDATE` write itself gets a GATT error, the radio reboots straight into stock and advertises again.
The firmware powers the BLE module (PB9); after a reset it is off, and the bootloader's ~200 ms
listen window (cable, UART4) passes long before BLE could reconnect. Bootloader probes (`AA 42 ...`)
sent after reconnecting go to stock firmware and get no answer. Firmware needs the cable: a 3.3 V
USB-UART on the side connector's UART4 (PC10/PC11), 115200 8N1.

## Cable (no official cable: Glasgow on the lab PC)

UART4 on the side connector, 3.3 V, 115200 8N1: Glasgow TX (B1) -> radio RXD, Glasgow RX (B0) <- radio TXD,
plus GND. On the lab PC (10.69.1.91) `~/rt950/with_glasgow.sh CMD` runs CMD with the Glasgow exposed as a
pty in `$PORT` (pyserial and Ferrite's tools open it like a CH340).

Gotchas found getting it to work:
- Radtel's speaker-mic drawing shows "pin 3 = GND": that is the **accessory detect** (PC15). Grounding it puts
  stock in speaker-mic mode: UART4 bytes become mic key presses (the keys act up) and TXD is held high, never
  answering. Leave it open; use the other GND.
- A perfect echo of everything sent, at any baud, was crosstalk between the probe leads (the floating line
  copies its neighbour), not a connection.
- Stock answers `PROGRAMBT9000U` with `06` on the cable exactly as over BLE.

## Ferrite

Installed with Ferrite's own tools (`~/rt950/ferrite` = FerriteFW/ferrite v0.9.17, release files in
`~/rt950/rel`, minisign signatures verified, key `5B2C47F45817851B`):

1. `flash.py $PORT rel/ferrite-reader.btf`: the read-only reader (stock left through `PROGRAMBT9000U`/`UPDATE`).
2. `ferrite_backup.py $PORT backup`: the whole 4 MB SPI flash (checked against the radio's `flashcrc`),
   `marker.bin` (0x080F0000, all FF on this radio: stock never wrote it) and `icons.bin` (stock's menu icons).
   Kept in `~/rt950/backup/` on the lab PC. Everything at 115200: the Glasgow can't change rate mid-session.
3. `flash.py $PORT rel/ferrite-0.9.17.ffw --backup backup/flash.bin`: the MCU image, then its SPI parts over
   Ferrite's link.
4. `program_ferrite.py $PORT`: the channel plan as Ferrite link records (one zone per group). It reads the
   `[ferrite]` table in `radio.toml` over the stock limits: 4000 channels, 16-char names, plus the receive-only
   air band zone (AM; Ferrite refuses TX outside the TX bands).

Way back to stock: Radtel's `.BTF` (V0.29 and V0.30 in `~/rt950/stock`, from radtels.com's download page)
with `flash.py $PORT stock.BTF --backup backup/flash.bin` (puts the marker and icons back), and the backup
restored with the restorer image, as Ferrite Console's "Back to stock" does.

## Sources

- Memory map and protocol: [pe1hvh/chirp_radtel_rt950pro](https://github.com/pe1hvh/chirp_radtel_rt950pro)
  (`docs/memory-map.md`, `docs/protocol.md`, stock fw 0.29), from Nathan Barguss (2E0NBS)'s cable work.
- BLE unlock: [nivingoonesekera BLE bridge](https://github.com/nivingoonesekera/Radtel-RT-950Pro-BLE-bridge-for-CHIRP-and-CPS).
