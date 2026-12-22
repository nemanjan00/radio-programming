# Icom ID-52A Plus

Serial 42001905. USB-C shows up as CDC serial `ID-52PLUS` (`/dev/ttyACM*`).
CI-V address **0xB4**, answers at any baud. Transceiver ID (`19 00`) and frequency (`03`) work;
memory contents (`1A 00`) answers NG, so channels are not written over CI-V.

## Programming route: SD card CSV
The radio imports/exports Memory CH and Repeater List CSVs on its microSD card
(same format as CS-52PLUS). Workflow:
1. On the radio: save a full backup (SD Card > Save Setting) and export the current
   Memory CH CSV. Copy the `.icf` to `backups/` and the CSV to `reference/`.
2. `python3 program.py --dry`, then `python3 program.py`: writes `export/MchYYYYMMDD_plan.csv`
   and the same file to the card's `ID-52/Csv/MemoryCh/`.
3. On the radio: SD Card > Import > Memory CH, pick the `_plan` file. The import replaces
   the memory channels; the `.icf` in `backups/` restores the old ones.

The format matches the radio's own export: `;`-separated, decimal commas (`439,075000`), CRLF,
20 columns. One memory group per plan group (group name = profile label), so the groups
work as scan groups. `NFM` becomes `FM-N`. Air band and CB channels are simplex (the radio
cannot transmit there). The CSV has no power column, so set power on the radio, and use
Low on PMR446 (0.5 W ERP limit).

Gets every group: favourites, VHF/UHF repeaters, simplex, PMR446, APRS, air band, CB AM and CB FM (receive only).

## SD card layout (seen on the card)
`ID-52/Setting/SetYYYYMMDD_NN.icf` full backups, `ID-52/Csv/MemoryCh/` Memory CH CSVs,
`QsoLog/`, `Voice/`, `Gps/` the radio's logs, `52PLUSE113.dat` (used to detect the card).
