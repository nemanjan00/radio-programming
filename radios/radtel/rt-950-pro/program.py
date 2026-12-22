#!/usr/bin/env python3
"""Program the shared plan (profile.toml + channels/*.csv) into a Radtel RT-950 Pro over Bluetooth LE.

Each group goes into its own zone (99 channels each, zone name = group label).
Also sets key beep and voice prompt (profile preferences) and the APRS callsign.
Writes only the blocks that differ, after a full backup, then reads them back to verify:
channels 0x0000-0x77FF (1-960), zone names 0xC000, function settings 0x9000, APRS.
VFOs, DTMF, FM/AM/SSB and channels 961-990 are never written.

  python3 program.py --dry     # print the plan and which blocks would change (no radio)
  python3 program.py           # backup, write, verify
"""

import argparse
import asyncio
import glob
import sys
import time
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
from plan import build_plan
from rt950ble import BLOCK, R, T, offset, read_image, run

CHANNELS_END = 0x7800   # channels 1-960; 0x7800- is never written
ZONE_NAMES = 0xC000
FUNCTIONS = 0x9000
KEY_BEEP, VOICE = 0x06, 0x07            # in the function settings: low nibble, high nibble kept
APRS_CALL, APRS_SSID = 0x11, 0x17       # in the APRS block: 6 chars 0xFF padded; SSID low nibble
POWER = {"max": 0, "mid": 1, "low": 2}   # byte 14 low nibble: High, Medium, Low


def bcd(mhz):
    return bytes.fromhex(f"{round(mhz * 1e5):08d}")[::-1]   # little-endian BCD, 10 Hz units


def tone(hz):
    return (round(hz * 10) if hz else 0).to_bytes(2, "little")


def text(s, n):
    return s.encode("ascii", "replace")[:n].ljust(n, b"\xff")


def record(c, cfg, power):
    flags = 0x06                      # scan on + bit 1, as the radio's factory channels have
    if c["mode"].upper() == "NFM":
        flags |= 0x40                 # narrow
    return (bcd(c["rx_mhz"]) + bcd(c["tx_mhz"]) + tone(c["tone_rx"]) + tone(c["tone_tx"])
            + bytes((0x00, 0x00, power, flags))  # signalling, PTT ID, scramble off + power, flags
            + b"\xff" * 4                         # no FHSS code
            + text(c["name"], cfg["name_length"]))


def layout(profile, chans, cfg):
    """[(zone_name, [channels])], one zone per group, split at zone_size."""
    labels = {g["id"]: g["label"] for g in profile["groups"]}
    zones = []
    for c in chans:
        label = labels.get(c["group"], c["group"])
        if not zones or zones[-1][2] != c["group"] or len(zones[-1][1]) == cfg["zone_size"]:
            zones.append([label, [], c["group"]])
        zones[-1][1].append(c)
    if len(zones) > cfg["zones"]:
        sys.exit(f"plan needs {len(zones)} zones, radio has {cfg['zones']}")
    used = (len(zones) - 1) * cfg["zone_size"] + len(zones[-1][1])
    if used > cfg["max_channels"]:
        sys.exit(f"last channel would be {used}, only 1-{cfg['max_channels']} are written")
    return [(name, cs) for name, cs, _ in zones]


def nibble(old, value):
    return (old & 0xF0) | value


def build(image, zones, cfg, power, profile):
    new = bytearray(image)
    o = offset(0)
    new[o:o + CHANNELS_END] = b"\xff" * CHANNELS_END
    for z, (_, cs) in enumerate(zones):
        for n, c in enumerate(cs):
            at = o + 32 * (z * cfg["zone_size"] + n)
            new[at:at + 32] = record(c, cfg, power)
    zo = offset(ZONE_NAMES)
    for z in range(cfg["zones"]):
        name = zones[z][0] if z < len(zones) else ""
        new[zo + 16 * z:zo + 16 * z + 16] = text(name, cfg["zone_name_length"]).ljust(16, b"\xff")
    prefs = profile["preferences"]
    fo = offset(FUNCTIONS)
    new[fo + KEY_BEEP] = nibble(new[fo + KEY_BEEP], int(prefs.get("key_beep", True)))
    new[fo + VOICE] = nibble(new[fo + VOICE], 1 if prefs.get("voice_prompt", True) else 0)   # 1 English
    ao = offset(0, T)
    call, _, ssid = profile["operator"]["callsign"].upper().partition("-")
    new[ao + APRS_CALL:ao + APRS_CALL + 6] = text(call, 6)
    if ssid:
        new[ao + APRS_SSID] = nibble(new[ao + APRS_SSID], int(ssid))
    return bytes(new)


def block(img, space, a):
    return img[offset(a, space):offset(a, space) + BLOCK]


def changed(old, new):
    """(space, address) of every writable block that differs; APRS last, as CHIRP and the CPS do."""
    blocks = ([(R, a) for a in range(0, CHANNELS_END, BLOCK)]
              + [(R, FUNCTIONS), (R, ZONE_NAMES), (T, 0)])
    return [b for b in blocks if block(old, *b) != block(new, *b)]


def show(zones, cfg):
    for z, (name, cs) in enumerate(zones, 1):
        print(f"zone {z} {name!r}: {len(cs)} channels")
        for n, c in enumerate(cs, 1):
            tones = "/".join(f"{t:g}" if t else "-" for t in (c["tone_tx"], c["tone_rx"]))
            print(f"  {(z - 1) * cfg['zone_size'] + n:4} {c['name']:<12} {c['rx_mhz']:10.5f} "
                  f"{c['tx_mhz']:10.5f} {tones:>11} {c['mode']}")


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry", action="store_true", help="print, do not touch the radio")
    args = ap.parse_args()

    cfg = tomllib.loads((HERE / "radio.toml").read_text())
    profile, chans = build_plan(cfg)
    zones = layout(profile, chans, cfg)
    power = POWER[profile["preferences"]["tx_power"]]
    show(zones, cfg)

    if args.dry:
        backups = sorted(glob.glob(str(HERE / "backups" / "*.img")), key=lambda f: Path(f).stat().st_mtime)
        if backups:
            image = Path(backups[-1]).read_bytes()
            print(f"against {Path(backups[-1]).name}: {len(changed(image, build(image, zones, cfg, power, profile)))} blocks would change")
        return

    print("reading radio (backup) ...", flush=True)
    image = await read_image(cfg["ble_addr"])
    stamp = time.strftime("%Y-%m-%d-%H%M%S")
    (HERE / "backups").mkdir(exist_ok=True)
    (HERE / "backups" / f"rt950pro-before-write-{stamp}.img").write_bytes(image)
    new = build(image, zones, cfg, power, profile)
    todo = changed(image, new)
    names = lambda bs: " ".join(("APRS:" if s == T else "") + f"{a:04X}" for s, a in bs)
    print(f"writing {len(todo)} blocks: {names(todo)}", flush=True)
    if not todo:
        return

    jobs = ([lambda link, s=s, a=a: link.write_block(a, block(new, s, a), s) for s, a in todo]
            + [lambda link, s=s, a=a: link.read_block(s, a) for s, a in todo])
    results = await run(cfg["ble_addr"], jobs)
    bad = [b for b, got in zip(todo, results[len(todo):]) if got != block(new, *b)]
    if bad:
        sys.exit(f"verify FAILED for blocks {names(bad)}; before-write backup is in backups/")
    (HERE / "backups" / f"rt950pro-after-write-{stamp}.img").write_bytes(new)
    print(f"verified {len(todo)} blocks; {sum(len(cs) for _, cs in zones)} channels in {len(zones)} zones")


if __name__ == "__main__":
    asyncio.run(main())
