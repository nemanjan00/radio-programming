#!/usr/bin/env python3
"""Program the shared plan into an RT-950 Pro running Ferrite, over Ferrite's link (cable or Bluetooth).

One zone per group (zone name = group label), channels numbered 1.. in plan order. Channels and zones not in
the plan are deleted. Every channel and zone record on the radio is first saved to backups/, in the same session
(over Bluetooth the radio may stop advertising once a session closes, until it is power-cycled). Record layouts are Ferrite's link records (crates/ferrite-app/src/link.rs channel_save /
zone_save, persist.rs SlotCfg); the link itself is Ferrite's tools/ferrite_link.py (FERRITE_TOOLS points at it).

  python3 program_ferrite.py --dry        # print the records, no radio
  python3 program_ferrite.py PORT         # PORT: the cable's device, or ble:ID
"""
import argparse
import json
import os
import struct
import sys
import time
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
from plan import build_plan

MODE = {"FM": 0, "NFM": 1, "AM": 2, "USB": 3, "LSB": 4}   # slot.rs MODES (the mode carries the bandwidth)
POWER = {"max": 2, "mid": 1, "low": 0}            # SlotCfg::power: 0 low, 1 mid, 2 high
STEP_5K, STEP_6K25, STEP_12K5 = 6, 7, 10          # slot.rs STEPS indexes
SQ_GLOBAL = 10
NO_PRI = 0xFFFF


def f10(mhz):
    return round(mhz * 100_000)                    # 10 Hz units


def tone(hz):
    return round(hz * 10) if hz else 0             # CTCSS in 0.1 Hz; 0 none


def zone_rec(name):
    # name[16] · scan_all, shown, by_distance · resume · dwell · reserved · pri[2]  (NEW_ZONE's settings)
    return name.encode("ascii", "replace")[:16].ljust(16, b"\0") + bytes((1, 1, 0, 0, 255, 0)) \
        + struct.pack("<HH", NO_PRI, NO_PRI)


def channel_rec(idx, zone, c, power):
    rx, tx = f10(c["rx_mhz"]), f10(c["tx_mhz"])
    mode = MODE[c["mode"].upper()]
    step = STEP_12K5 if rx % 1250 == 0 else STEP_6K25 if rx % 625 == 0 else STEP_5K if rx % 500 == 0 else STEP_6K25
    return (struct.pack("<HHI", idx, zone, rx)
            + c["name"].encode("ascii", "replace")[:16].ljust(16, b"\0")
            + struct.pack("<BBHHiBBBBB", mode, int(mode == 1), tone(c["tone_rx"]), tone(c["tone_tx"]),
                          tx - rx, power, step, SQ_GLOBAL, 0, 0)
            + bytes((0, 0)))                       # flags (none), end tone / tail (Global)


def build(profile, chans):
    labels = {g["id"]: g["label"] for g in profile["groups"]}
    power = POWER[profile["preferences"]["tx_power"]]
    zones, recs = [], []
    for i, c in enumerate(chans):
        label = labels.get(c["group"], c["group"])
        if label not in zones:
            zones.append(label)
        recs.append((i, channel_rec(i, zones.index(label), c, power)))
    return [(z, zone_rec(n)) for z, n in enumerate(zones)], recs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("port", nargs="?")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--pin")
    a = ap.parse_args()

    cfg = tomllib.loads((HERE / "radio.toml").read_text())
    cfg |= cfg.pop("ferrite", {})
    profile, chans = build_plan(cfg)
    if len(chans) > cfg["max_channels"]:
        sys.exit(f"{len(chans)} channels > {cfg['max_channels']}")
    zones, recs = build(profile, chans)
    names = [z[1][:16].rstrip(b"\0").decode() for z in zones]
    print(f"{len(recs)} channels in {len(zones)} zones: {', '.join(names)}")
    if a.dry or not a.port:
        for (i, r), c in zip(recs, chans):
            print(f"  {i + 1:3} {c['name']:<12} {r.hex()}")
        return

    sys.path.insert(0, os.environ.get("FERRITE_TOOLS", str(Path.home() / "rt950/ferrite/tools")))
    import ferrite_link as fl
    radio = fl.Radio(a.port, a.pin, name=b"program_ferrite")
    link = radio.link
    if a.port.startswith("ble:"):
        link.streams = False  # streamed READ_MANY drops frames over BLE: one request per answer instead
    try:
        old_ch = set(link.used(fl.CHANNEL))
        old_z = set(link.used(fl.ZONE))
        print(f"radio holds {len(old_ch)} channels, {len(old_z)} zones; backing them up")
        held = {k: link.read_many(what)[0] for k, what in (("channel", fl.CHANNEL), ("zone", fl.ZONE))}
        if len(held["channel"]) != len(old_ch) or len(held["zone"]) != len(old_z):
            sys.exit(f"backup incomplete: {len(held['channel'])}/{len(old_ch)} channels, "
                     f"{len(held['zone'])}/{len(old_z)} zones; nothing written")
        out = HERE / "backups" / f"rt950pro-ferrite-before-write-{time.strftime('%Y-%m-%d-%H%M%S')}.json"
        out.write_text(json.dumps({k: {str(i): r.hex() for i, r in v} for k, v in held.items()}, indent=0))
        print("backup:", out.name)
        link.ok(fl.BEGIN, struct.pack("<H", len(zones) + len(recs)))
        link.write_many(fl.ZONE, zones)
        link.write_many(fl.CHANNEL, recs)
        extra = sorted(old_ch - {i for i, _ in recs})
        if extra:
            link.delete_many(fl.CHANNEL, extra)
        for z in sorted(old_z - {z for z, _ in zones}, reverse=True):
            link.ok(fl.DELETE, struct.pack("<BH", fl.ZONE, z))
        link.ok(fl.END)
        got, _ = link.read_many(fl.CHANNEL, 0, len(recs))
        bad = [i + 1 for (i, r), (j, g) in zip(recs, got) if i != j or g[:len(r)] != r]
        if len(got) != len(recs) or bad:
            sys.exit(f"read-back differs: {len(got)} of {len(recs)} channels back, mismatched {bad[:20]}")
        print(f"written and read back: {len(recs)} channels, {len(zones)} zones"
              + (f"; deleted {len(extra)} old channels" if extra else ""))
    finally:
        radio.close()


if __name__ == "__main__":
    main()
