"""Program a Yaesu VX-8DR from the shared plan (profile.toml + channels/*.csv) via CHIRP's VX-8DR driver.

  python3 program.py --dry            # print what would be written
  python3 program.py [base.img]       # build backups/vx8-planned-*.img from base (default: newest backup)
  python3 program.py --upload IMG     # radio in CLONE mode, press [MODE] (-WAIT-), then run this

Take a fresh backup first (backup.py); the planned image is built from it, so settings
not managed here (APRS, DTMF, menus) are kept as they are on the radio.
"""
import sys, time, tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
from plan import build_plan

POWER = {"max": "Hi", "mid": "L3", "low": "L1"}


def memory(chirp_common, i, c, power):
    m = chirp_common.Memory(i)
    m.freq = round(c["rx_mhz"] * 1e6)
    diff = round(c["tx_mhz"] * 1e6) - m.freq
    m.duplex, m.offset = ("", 0) if diff == 0 else ("+" if diff > 0 else "-", abs(diff))
    m.name = c["name"]
    m.mode = "FM" if c["mode"] == "NFM" else c["mode"]  # CHIRP's VX-8 has no NFM
    m.power = power
    if c["tone_tx"] and c["tone_rx"]:
        m.tmode, m.rtone, m.ctone = "TSQL", c["tone_tx"], c["tone_rx"]
    elif c["tone_tx"]:
        m.tmode, m.rtone = "Tone", c["tone_tx"]
    return m


def upload(img, port):
    import serial
    from chirp.drivers import vx8
    r = vx8.VX8DRadio(str(img))
    r.set_pipe(serial.Serial(port, r.BAUD_RATE, timeout=2))
    r.status_fn = lambda s: print(f"\r{s.cur}/{s.max}", end="", flush=True)
    r.sync_out()
    print(f"\nuploaded {img.name}")


def main():
    cfg = tomllib.loads((HERE / "radio.toml").read_text())
    if "--upload" in sys.argv:
        return upload(Path(sys.argv[sys.argv.index("--upload") + 1]), cfg["port"])

    profile, chans = build_plan(cfg)
    assert len(chans) <= cfg["max_channels"], f"{len(chans)} channels > {cfg['max_channels']}"
    labels = {g["id"]: g["label"] for g in profile["groups"]}
    groups = list(dict.fromkeys(c["group"] for c in chans))
    assert len(groups) <= cfg["banks"]
    for i, c in enumerate(chans, 1):
        print(f"{i:4d} {c['name'][:cfg['name_length']]:<16} rx {c['rx_mhz']:9.5f} tx {c['tx_mhz']:9.5f} "
              f"tone {c['tone_tx'] or '-':>5} {c['mode']:<3} bank {groups.index(c['group']) + 1} {labels[c['group']]}")
    call = profile["operator"]["callsign"]
    msg = profile["preferences"].get("boot_message", "")
    print(f"{len(chans)}/{cfg['max_channels']} channels, {len(groups)} banks, "
          f"APRS callsign {call}, opening message {msg!r}, beep {profile['preferences']['key_beep']}")
    if "--dry" in sys.argv:
        return

    from chirp import chirp_common, settings as cs
    from chirp.drivers import vx8
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    base = Path(args[0]) if args else max((HERE / "backups").glob("vx8-VX-8DR-*.img"))
    r = vx8.VX8DRadio(str(base))
    print("base:", base.name)

    power = next(p for p in r.get_features().valid_power_levels
                 if str(p).startswith(POWER[profile["preferences"]["tx_power"]]))
    bm = r.get_bank_model()
    banks = bm.get_mappings()
    lo, hi = r.get_features().memory_bounds
    for i in range(lo, hi + 1):
        if not r.get_memory(i).empty:
            r.erase_memory(i)  # also drops it from its banks
    for b, g in zip(banks, groups):
        b.set_name(labels[g])
    for i, c in enumerate(chans, lo):
        m = memory(chirp_common, i, c, power)
        r.set_memory(m)
        bm.add_memory_to_mapping(r.get_memory(i), banks[groups.index(c["group"])])

    st = r.get_settings()
    want = {"aprs.my_callsign.callsign": call,
            "beep_select.beep": "On" if profile["preferences"]["key_beep"] else "Off"}
    for grp in st:
        for e in grp:
            if isinstance(e, cs.RadioSetting) and e.get_name() in want:
                e.value = want[e.get_name()]
    r.set_settings(st)
    if msg:  # set directly: CHIRP's apply_ff_padded_yaesu uses '/' (float) and crashes on py3
        om = r._memobj.opening_message
        om.flag = r._OPENING_MESSAGE.index("Message")
        om.message.padded_yaesu = [vx8.CHARSET.index(x) for x in msg[:16]] + [0xFF] * (16 - len(msg[:16]))

    out = HERE / "backups" / f"vx8-planned-{time.strftime('%Y-%m-%d-%H%M%S')}.img"
    r.update_checksums()
    r.save_mmap(str(out))
    print("planned image:", out.name)


if __name__ == "__main__":
    main()
