# Channel database

Radio-neutral channel lists. Every `*.csv` here is loaded, and drivers pick what fits each radio (groups, bands, name length).

| Column | Meaning |
|---|---|
| `group` | Group id from `profile.toml` [[groups]] (favourites, vhf-repeaters, uhf-repeaters, ru-network, simplex, pmr446, aprs, airband, cb-am, cb-fm). Becomes a scan list or zone. |
| `name` | Short name, max 10 chars (UV-K5). Radios with shorter limits shorten it in their driver (UV-16: 7). |
| `rx_mhz` | Frequency the radio listens on (repeater output). |
| `tx_mhz` | Frequency the radio transmits on (repeater input). Same as rx for simplex. |
| `tone_tx` | CTCSS sent on transmit (Hz), blank for none. |
| `tone_rx` | CTCSS required on receive (Hz), blank = open squelch (my default). |
| `mode` | `FM` (wide, amateur), `NFM` (narrow, PMR446) or `AM` (air band: receive only, `tx_mhz` = `rx_mhz`, checked against the radio's `rx_bands_mhz`). |
| `notes` | Free text. |
| `source` | Where the data came from. |

Order inside a group is kept; groups follow the order in `profile.toml`.

`serbia.csv`: 128 channels. RU726 Banatsko Novo Selo first; VHF/UHF FM repeaters (DMR skipped); VHF + UHF FM simplex at 25 kHz spacing; PMR446 1–16.
Skipped from the source as duplicates or garbled: Arilje 434.95, Kraljevo 438.7/438.1, Zrenjanin "RU72", map Paraćin 145.7875.

`serbia-air.csv`: 47 air band channels (AM, receive only). Emergency 121.5, Beograd TWR/GND/DEL/ATIS/APP/Radar, VOLMET, Batajnica, Vršac, Beograd Control (ACC) sectors, Niš, Kraljevo, GA fields. Source: SMATSA eAIP and VFR AIP (AIRAC 26 NOV 2026), cross-checked against the RATEL licence register in the sigint-srbija MCP (its OurAirports data is out of date, e.g. BEG ATIS 122.925). 8.33 kHz channels are stored as the real tune frequency (`122.216667`); the published channel name is in `notes`.

`cb.csv`: CB 27 MHz, the 40 CEPT channels twice: `cb-am` (AM) and `cb-fm` (NFM). Receive only (`rx_only` groups in `profile.toml`); radios get them when their `rx_bands_mhz` covers 27 MHz.
