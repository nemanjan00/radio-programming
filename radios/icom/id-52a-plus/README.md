# Icom ID-52A Plus

Serial 42001905. USB-C shows up as CDC serial `ID-52PLUS` (`/dev/ttyACM*`).
CI-V address **0xB4**, answers at any baud. Transceiver ID (`19 00`) and frequency (`03`) work;
memory contents (`1A 00`) answers NG, so channels are not written over CI-V.

## Programming route: SD card CSV
The radio imports/exports Memory CH and Repeater List CSVs on its microSD card
(same format as CS-52PLUS). Workflow:
1. On the radio: save a full backup (SD Card > Save Setting) and export the current
   Memory CH / Repeater List CSV. Copy them to `backups/` and `reference/`.
2. Generate CSVs from the shared plan into `export/` using the exported files as the exact column template.
3. Copy to the SD card, import on the radio.

Gets: favourites, VHF/UHF repeaters, simplex, APRS (113 channels). No PMR446: not approved for PMR TX.
