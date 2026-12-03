"""Program a Baofeng UV-16 from the shared plan (profile.toml + channels/*.csv) via CHIRP's BF-F8HP driver.

  python3 program.py --dry   # print what would be written
  python3 program.py         # download, back up, write channels + boot message, upload, verify
"""
import logging, sys, time, tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
from plan import build_plan

POWER = {"max": "High", "mid": "Med", "low": "Low"}


def short(name, n):
    """'RU726 BNS' -> 'RU726BN': drop spaces, cut to the radio's name length."""
    return name.replace(" ", "")[:n] if len(name) > n else name


def memory(chirp_common, i, c, name, power):
    m = chirp_common.Memory(i)
    m.freq = round(c["rx_mhz"] * 1e6)
    diff = round(c["tx_mhz"] * 1e6) - m.freq
    m.duplex, m.offset = ("", 0) if diff == 0 else ("+" if diff > 0 else "-", abs(diff))
    m.name = name
    m.mode = c["mode"]
    m.power = power
    if c["tone_tx"] and c["tone_rx"]:
        m.tmode, m.rtone, m.ctone = "TSQL", c["tone_tx"], c["tone_rx"]
    elif c["tone_tx"]:
        m.tmode, m.rtone = "Tone", c["tone_tx"]
    return m


def download(directory, cls, port, tries=4):
    """The radio often ignores the first handshake (always right after a transfer): reopen and retry."""
    import serial
    from chirp import errors
    for n in range(tries):
        s = serial.Serial(port, cls.BAUD_RATE, timeout=0.5)
        r = cls(s)
        try:
            r.sync_in()
            return r, s
        except errors.RadioNoContactLikelyK1:
            s.close()
            if n == tries - 1:
                raise
            time.sleep(3)


def upload(r, port, tries=4):
    """Same retry as download(). A failed ident writes nothing."""
    import serial
    from chirp import errors
    for n in range(tries):
        time.sleep(3)
        s = serial.Serial(port, r.BAUD_RATE, timeout=0.5)
        r.set_pipe(s)
        try:
            r.sync_out()
            return
        except errors.RadioNoContactLikelyK1:
            if n == tries - 1:
                raise
        finally:
            s.close()


def main():
    cfg = tomllib.loads((HERE / "radio.toml").read_text())
    profile, chans = build_plan(cfg)
    n = cfg["name_length"]
    names = [short(c["name"], n) for c in chans]
    assert len(chans) <= cfg["max_channels"], f"{len(chans)} channels > {cfg['max_channels']}"
    dup = {x for x in names if names.count(x) > 1}
    assert not dup, f"duplicate short names: {dup}"

    for i, (c, name) in enumerate(zip(chans, names)):
        print(f"{i:4d} {name:<7} rx {c['rx_mhz']:9.5f} tx {c['tx_mhz']:9.5f} "
              f"tone {c['tone_tx'] or '-':>5} {c['mode']:<3} {c['group']}")
    msg = profile["preferences"].get("boot_message", "")[:7]
    print(f"{len(chans)}/{cfg['max_channels']} channels, boot message {msg!r}")
    if "--dry" in sys.argv:
        return

    from chirp import chirp_common, directory, settings as cs
    directory.import_drivers()
    logging.disable(logging.CRITICAL)
    cls = directory.get_radio(cfg["chirp_model"])
    r, s = download(directory, cls, cfg["port"])
    f = HERE / "backups" / f"uv16-before-write-{time.strftime('%Y-%m-%d-%H%M%S')}.img"
    r.save_mmap(str(f))
    print("backup:", f.name)

    power = next(p for p in r.get_features().valid_power_levels
                 if str(p).startswith(POWER[profile["preferences"]["tx_power"]]))
    lo, hi = r.get_features().memory_bounds
    want = {}
    for i in range(lo, hi + 1):
        if i < len(chans):
            m = memory(chirp_common, i, chans[i], names[i], power)
            r.set_memory(m)
            want[i] = m
        elif not r.get_memory(i).empty:
            r.erase_memory(i)
    if msg:
        st = r.get_settings()
        for grp in st:
            for e in grp:
                if isinstance(e, cs.RadioSetting) and e.get_name() == "poweron_msg.line1":
                    e.value = msg
                elif isinstance(e, cs.RadioSetting) and e.get_name() == "ponmsg":
                    e.value = "Message"
        r.set_settings(st)
    s.close()
    upload(r, cfg["port"])
    time.sleep(2)

    v, s = download(directory, cls, cfg["port"])
    s.close()
    bad = [i for i, m in want.items()
           if (lambda g: (g.freq, g.duplex, g.offset, g.name.strip(), g.mode, g.tmode, g.rtone))(v.get_memory(i))
           != (m.freq, m.duplex, m.offset, m.name, m.mode, m.tmode, m.rtone)]
    print(f"written {len(want)} channels; verify mismatches: {bad}")


if __name__ == "__main__":
    main()
