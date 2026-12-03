# Channel database

Radio-neutral channel lists. Every `*.csv` here is loaded, and drivers pick what fits each radio (groups, bands, name length).

| Column | Meaning |
|---|---|
| `group` | Group id from `profile.toml` [[groups]] (favourites, vhf-repeaters, uhf-repeaters, simplex, pmr446). Becomes a scan list or zone. |
| `name` | Short name, max 10 chars (UV-K5). Radios with shorter limits shorten it in their driver (UV-16: 7). |
| `rx_mhz` | Frequency the radio listens on (repeater output). |
| `tx_mhz` | Frequency the radio transmits on (repeater input). Same as rx for simplex. |
| `tone_tx` | CTCSS sent on transmit (Hz), blank for none. |
| `tone_rx` | CTCSS required on receive (Hz), blank = open squelch (my default). |
| `mode` | `FM` (wide, amateur) or `NFM` (narrow, PMR446). |
| `notes` | Free text. |
| `source` | Where the data came from. |

Order inside a group is kept; groups follow the order in `profile.toml`.

`serbia.csv`: 128 channels. RU726 Banatsko Novo Selo first; VHF/UHF FM repeaters (DMR skipped); VHF + UHF FM simplex at 25 kHz spacing; PMR446 1–16.
Skipped from the source as duplicates or garbled: Arilje 434.95, Kraljevo 438.7/438.1, Zrenjanin "RU72", map Paraćin 145.7875.
