# radio-programming

One place for my radios (YT7OP): who I am and how I like radios set up, the channels I want, and per-radio tooling to program them. Covers all brands and models.

```
profile.toml              operator + preferences shared by every radio (callsign, power, favourites, channel groups)
inventory.toml            the radios I own, and where each one's folder is
channels/                 radio-neutral channel database (CSV), see channels/README.md
lib/plan.py               shared loader: profile + channels -> ordered plan for one radio
radios/<brand>/<model>/   one folder per radio model
    radio.toml            model, firmware, port, limits (channels, name length, bands), which groups it gets
    program.py            driver: plan -> radio (`--dry` previews)
    README.md             model-specific notes, memory map, gotchas
    backups/              codeplug / EEPROM / calibration backups (never delete)
    reference/            vendor or CHIRP drivers, manuals, memory maps
    cheatsheet/           printable key-binding sheets
```

## Radios

| Radio | Folder | Programming | Channels | Name | Groups |
|---|---|---|---|---|---|
| Quansheng UV-K5 (F4HWN Fusion v7) | [radios/quansheng/uv-k5](radios/quansheng/uv-k5) | USB-C or CH340 cable, own serial protocol (`k5io.py`) | 1024 | 10 | all |
| Icom ID-52A Plus | [radios/icom/id-52a-plus](radios/icom/id-52a-plus) | SD card Memory CH CSV import (`program.py`; CI-V can't write memories) | 1000 | 16 | all + air band, CB |
| Baofeng UV-16 (HN5RV01) | [radios/baofeng/uv-16](radios/baofeng/uv-16) | CH340 K1 cable, CHIRP BF-F8HP driver | 128 | 7 | no APRS |
| Deepace KC908 | [radios/deepace/kc908](radios/deepace/kc908) | SD card `ham_memory/memories.csv` | 512 | 15 | all |
| Radtel RT-950 Pro (Ferrite 0.9.17) | [radios/radtel/rt-950-pro](radios/radtel/rt-950-pro) | Ferrite link over cable or Bluetooth (`program_ferrite.py`), one zone per group | 4000 | 16 | all + air band (Ferrite) |
| Yaesu VX-8DR | [radios/yaesu/vx-8](radios/yaesu/vx-8) | Clone cable on DATA jack, CHIRP VX-8DR driver, one bank per group | 900 | 16 | all + air band, CB |

`inventory.toml` has serials, firmware and ports; each folder's README has the details.

## Channel groups

Defined in `profile.toml` (`[[groups]]`, programming order), channels in `channels/*.csv`. A radio gets the groups
listed in its `radio.toml` `groups`, limited to its `modes` and bands: TX channels must fit `bands_mhz`, receive-only
ones (an `rx_only` group, or a channel that transmits outside `bands_mhz`) must fit `rx_bands_mhz`.

| Group | Label | Ch | File | What | RX only | Radios |
|---|---|---|---|---|---|---|
| `favourites` | FAV | 7 | serbia.csv | RU726 BNS, R1 Avala, RU690 Avala, SU22, PMR 6, PMR 10, CB Call (27.555 USB) | CB Call | all (CB Call: RT-950 Ferrite only, USB) |
| `vhf-repeaters` | VHF | 46 | serbia.csv | 2 m FM repeaters (yu1srs) | | all |
| `uhf-repeaters` | UHF | 29 | serbia.csv | 70 cm FM repeaters (yu1srs), except RU Mreža | | all |
| `ru-network` | RUM | 12 | serbia.csv | RU Mreža repetitora: linked UHF repeaters (Avala, Kopaonik, Rudnik, Fruška gora, ...): the SRS table lists 10 as RUM, the SRS map adds Cer and Valjevo | | all |
| `simplex` | SIMP | 24 | serbia.csv | 2 m + 70 cm FM simplex, 25 kHz | | all |
| `pmr446` | PMR | 16 | serbia.csv | PMR446 1-16, NFM | | all |
| `aprs` | APRS | 1 | serbia.csv | 144.800 | | all but UV-16 |
| `airband` | AIR | 47 | serbia-air.csv | Serbian ATC, AM | yes | ID-52, VX-8, RT-950 Ferrite |
| `cb-am` | CBAM | 40 | cb.csv | CB 27 MHz, CEPT 1-40, AM | yes | ID-52, VX-8, RT-950 Ferrite |
| `cb-fm` | CBFM | 40 | cb.csv | CB 27 MHz, CEPT 1-40, NFM | yes | ID-52, VX-8, RT-950 Ferrite |

Short on memory: `dedupe_favourites = true` in `radio.toml` drops the copies of favourites from their own groups (UV-16).

## Workflow

1. Edit preferences in `profile.toml`, or channels in `channels/*.csv`.
2. For each radio: `cd radios/<brand>/<model>` and run `python3 program.py --dry`, then `python3 program.py`.
3. Back up before writing (each radio README says how).

## Adding a radio

1. Add it to `inventory.toml`.
2. Create `radios/<brand>/<model>/` with a `radio.toml` (limits + groups) and a `program.py` that calls `lib/plan.py`'s `build_plan()`. If CHIRP supports the radio, a driver can export a CHIRP CSV instead of talking to the radio.
3. Take a backup first and put it in `backups/`.

## Data sources

Repeaters come from the sigint-srbija MCP (yu1srs repeater lists). Ask Claude to refresh `channels/serbia.csv` from it when repeaters change. Simplex follows the IARU Region 1 band plan; PMR446 is licence-exempt. Air band (`channels/serbia-air.csv`) is receive-only AM, from the Serbian AIP; CB (`channels/cb.csv`) is the 40 CEPT channels in AM and FM, also receive only. Receive-only groups have `rx_only = true` in `profile.toml`; radios get them when they list the group in `groups` and its frequencies fit `rx_bands_mhz`.
