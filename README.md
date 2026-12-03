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

## Workflow

1. Edit preferences in `profile.toml`, or channels in `channels/*.csv`.
2. For each radio: `cd radios/<brand>/<model>` and run `python3 program.py --dry`, then `python3 program.py`.
3. Back up before writing (each radio README says how).

## Adding a radio

1. Add it to `inventory.toml`.
2. Create `radios/<brand>/<model>/` with a `radio.toml` (limits + groups) and a `program.py` that calls `lib/plan.py`'s `build_plan()`. If CHIRP supports the radio, a driver can export a CHIRP CSV instead of talking to the radio.
3. Take a backup first and put it in `backups/`.

## Data sources

Repeaters come from the sigint-srbija MCP (yu1srs repeater lists). Ask Claude to refresh `channels/serbia.csv` from it when repeaters change. Simplex follows the IARU Region 1 band plan; PMR446 is licence-exempt.
