"""Export the shared plan (profile.toml + channels/*.csv) as a Memory CH CSV for the ID-52A Plus SD card import.

  python3 program.py --dry              # print what would be written
  python3 program.py                    # write export/ and the ID-52 SD card (auto-detected under /run/media)
  python3 program.py --sd /mnt/sd       # SD card mounted elsewhere
  python3 program.py -o plan.csv        # write a local file only

Format follows the radio's own export (reference/Mch*.csv): ';'-separated, decimal commas, CRLF.
One memory group per plan group, groups 00.. in profile order. On the radio: SD Card > Import > Memory CH.
"""
import argparse, getpass, sys, time, tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
from plan import build_plan

HEADER = ("Group No;Group Name;CH No;Name;Frequency;Dup;Offset;TS;Mode;SKIP;TONE;Repeater Tone;TSQL Frequency;"
          "DTCS Code;DTCS Polarity;DV SQL;DV CSQL Code;Your Call Sign;RPT1 Call Sign;RPT2 Call Sign")
MODE = {"FM": "FM", "NFM": "FM-N", "AM": "AM"}


def find_sd():
    roots = [p for base in (Path("/run/media") / getpass.getuser(), Path("/media") / getpass.getuser())
             if base.is_dir() for p in base.iterdir()]
    cards = [p for p in roots if any((p / "ID-52").glob("52PLUS*.dat"))]
    if len(cards) != 1:
        sys.exit(f"found {len(cards)} ID-52 SD cards ({', '.join(map(str, cards)) or 'none'}); pass --sd")
    return cards[0]


def mhz(hz):
    return f"{hz // 1_000_000},{hz % 1_000_000:06d}"


def tone(t):
    return f"{t:.1f}Hz".replace(".", ",")


def row(group, gname, ch, c):
    rx, tx = round(c["rx_mhz"] * 1e6), round(c["tx_mhz"] * 1e6)
    dup = "OFF" if tx == rx or c["rx_only"] else ("DUP+" if tx > rx else "DUP-")
    tmode = "TSQL" if c["tone_rx"] else ("TONE" if c["tone_tx"] else "OFF")
    return ";".join([f"{group:02d}", gname, f"{ch:02d}", c["name"], mhz(rx), dup, mhz(abs(tx - rx) if dup != "OFF" else 0),
                     "25kHz" if rx % 25_000 == 0 else "Auto", MODE[c["mode"].upper()], "OFF", tmode,
                     tone(c["tone_tx"] or 88.5), tone(c["tone_rx"] or c["tone_tx"] or 88.5),
                     "023", "BOTH N", "", "", "", "", ""])


def render(profile, chans, cfg):
    labels = {g["id"]: g["label"] for g in profile["groups"]}
    lines, groups, n = [HEADER], [], cfg["name_length"]
    for c in chans:
        if not groups or groups[-1][0] != c["group"] or groups[-1][2] == cfg["group_size"]:
            groups.append([c["group"], labels[c["group"]][:cfg["group_name_length"]], 0])
        g = groups[-1]
        lines.append(row(len(groups) - 1, g[1], g[2], dict(c, name=c["name"].replace(";", " ")[:n])))
        g[2] += 1
    if len(groups) > cfg["max_channels"] // cfg["group_size"]:
        sys.exit(f"{len(groups)} memory groups, the radio has {cfg['max_channels'] // cfg['group_size']}")
    return "\r\n".join(lines) + "\r\n", groups


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry", action="store_true", help="print, do not write")
    ap.add_argument("--sd", type=Path, help="SD card mount point (default: auto-detect)")
    ap.add_argument("-o", "--out", type=Path, help="write this file only, not export/ or the SD card")
    args = ap.parse_args()

    cfg = tomllib.loads((HERE / "radio.toml").read_text())
    profile, chans = build_plan(cfg)
    text, groups = render(profile, chans, cfg)
    print(f"{len(chans)}/{cfg['max_channels']} channels in {len(groups)} memory groups: "
          + ", ".join(f"{i:02d} {g[1]} ({g[2]})" for i, g in enumerate(groups)))
    if args.dry:
        print(text.replace("\r\n", "\n"), end="")
        return
    if args.out:
        args.out.write_bytes(text.encode("ascii"))
        print("wrote", args.out)
        return
    stamp = time.strftime("%Y%m%d")
    local = HERE / "export" / f"Mch{stamp}_plan.csv"
    local.write_bytes(text.encode("ascii"))
    print("wrote", local.relative_to(HERE))
    target = (args.sd or find_sd()) / "ID-52" / "Csv" / "MemoryCh" / local.name
    target.write_bytes(text.encode("ascii"))
    print("wrote", target)


if __name__ == "__main__":
    main()
