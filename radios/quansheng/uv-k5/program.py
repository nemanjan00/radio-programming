"""Program a UV-K5 running F4HWN Fusion from the shared plan (profile.toml + channels/*.csv).

  python3 program.py --dry   # print what would be written
  python3 program.py         # write channels, names, scan lists, boot message; verify; reboot
"""
import struct, sys, tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
from plan import build_plan

CTCSS = [67.0,69.3,71.9,74.4,77.0,79.7,82.5,85.4,88.5,91.5,94.8,97.4,100.0,103.5,107.2,110.9,114.8,118.8,123.0,127.3,
         131.8,136.5,141.3,146.2,151.4,156.7,159.8,162.2,165.5,167.9,171.3,173.8,177.3,179.9,183.5,186.2,189.9,192.8,196.6,199.5,
         203.5,206.5,210.7,218.1,225.7,229.1,233.6,241.8,250.3,254.1]
POWER = {"max": 7, "mid": 6, "low": 1}  # Fusion: 0 USER, 1-5 LOW1-5, 6 MID, 7 HIGH
STEP_12_5K = 4


def band(mhz):  # Fusion BAND1..7 -> 0..6
    for i, top in enumerate((76, 137, 174, 350, 400, 470)):
        if mhz < top:
            return i
    return 6


def record(c, power):
    rx10, tx10 = round(c["rx_mhz"] * 1e5), round(c["tx_mhz"] * 1e5)
    off = abs(tx10 - rx10)
    direction = 0 if off == 0 else (1 if tx10 > rx10 else 2)
    txc, txt = (CTCSS.index(c["tone_tx"]), 1) if c["tone_tx"] else (0, 0)
    rxc, rxt = (CTCSS.index(c["tone_rx"]), 1) if c["tone_rx"] else (0, 0)
    narrow = c["mode"] == "NFM"
    flags = (power << 2) | (int(narrow) << 1)
    return struct.pack("<IIBBBBBBBB", rx10, off, rxc, txc, (txt << 4) | rxt, direction, flags, 0, STEP_12_5K, 0)


def main():
    cfg = tomllib.loads((HERE / "radio.toml").read_text())
    profile, chans = build_plan(cfg)
    power = POWER[profile["preferences"]["tx_power"]]
    lists = {g["id"]: (i + 1, g["label"]) for i, g in enumerate(profile["groups"]) if g["id"] in cfg["groups"]}
    assert len(chans) <= cfg["max_channels"] and len(lists) <= cfg["scan_lists"]
    too_long = [c["name"] for c in chans if len(c["name"]) > cfg["name_length"]]
    assert not too_long, f"names longer than {cfg['name_length']}: {too_long}"

    for i, c in enumerate(chans):
        print(f"{i+1:4d} {c['name']:<10} rx {c['rx_mhz']:9.5f} tx {c['tx_mhz']:9.5f} "
              f"tone {c['tone_tx'] or '-':>5} {c['mode']:<3} {lists[c['group']][1]}")
    if "--dry" in sys.argv:
        return

    sys.path.insert(0, str(HERE))
    from k5io import Radio
    r = Radio(cfg.get("port", "auto"))
    print("port:", r.port)
    print(r.hello())
    for i, c in enumerate(chans):
        r.write(i * 16, record(c, power))
        r.write(0x4000 + i * 16, c["name"].encode().ljust(16, b"\0"))
    attr = bytearray(b"".join(r.read(o) for o in range(0x8000, 0x8000 + 2 * len(chans) + 16, 16)))
    for i, c in enumerate(chans):
        struct.pack_into("<H", attr, 2 * i, band(c["rx_mhz"]) | (lists[c["group"]][0] << 8))
    for o in range(0, len(attr), 16):
        r.write(0x8000 + o, bytes(attr[o:o + 16]))
    blk = bytearray(b"".join(r.read(o) for o in range(0x8800, 0x8870, 16)))
    for n, label in lists.values():
        blk[0x0E + 4 * (n - 1):0x0E + 4 * n] = label.encode()[:4].ljust(4, b"\0")
    for o in range(0, len(blk), 16):
        r.write(0x8800 + o, bytes(blk[o:o + 16]))
    msg = profile["preferences"].get("boot_message")
    if msg:
        blk = bytearray(r.read(0xA0A0)); blk[0x0F] = 0  # power-on display: message + voltage + sound
        r.write(0xA0A0, bytes(blk))
        r.write(0xA0C8, msg.encode()[:16].ljust(16, b"\0"))
    bad = [i + 1 for i, c in enumerate(chans) if r.read(i * 16) != record(c, power)]
    print(f"written {len(chans)} channels; verify mismatches: {bad}")
    r.reboot()


if __name__ == "__main__":
    main()
