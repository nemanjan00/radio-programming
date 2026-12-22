"""Back up a Yaesu VX-8R/DR/GE over the clone cable.

  python3 backup.py [port]   # then on the radio (in CLONE mode) press [BAND] to send

Waits up to 3 minutes for the radio, picks the CHIRP class from the ID block,
writes backups/vx8-<model>-<timestamp>.img (CHIRP image, loads in CHIRP).
"""
import sys, time
from pathlib import Path
import serial
from chirp import memmap
from chirp.drivers import vx8

HERE = Path(__file__).resolve().parent
CLASSES = {c._model: c for c in (vx8.VX8Radio, vx8.VX8DRadio, vx8.VX8GERadio)}
ACK = 0x06


def read_exact(s, n, wait):
    buf, end = b"", time.time() + wait
    while len(buf) < n and time.time() < end:
        buf += s.read(n - len(buf))
    return buf


def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyACM0"
    s = serial.Serial(port, 38400, timeout=0.5)
    s.reset_input_buffer()
    print(f"listening on {port}: press [BAND] on the radio to send", flush=True)
    ident = read_exact(s, 10, 180)
    if len(ident) < 10:
        sys.exit(f"no ID block from radio (got {ident.hex()})")
    print("ID block:", ident.hex(), ident, flush=True)
    cls = next((c for m, c in CLASSES.items() if m in ident), None)
    if cls is None:
        sys.exit(f"unknown model in ID block {ident!r}")
    s.write(bytes([ACK]))
    rest_len = cls._memsize - 10
    rest = read_exact(s, 1, 5)
    if rest == bytes([ACK]):  # 2-pin cables echo our ack (same check as CHIRP)
        rest = b""
    while len(rest) < rest_len:
        chunk = read_exact(s, min(4096, rest_len - len(rest)), 5)
        if not chunk:
            break
        rest += chunk
        print(f"\r{len(rest)}/{rest_len}", end="", flush=True)
    print()
    s.close()
    data = ident + rest
    if len(data) != cls._memsize:
        sys.exit(f"incomplete image: {len(data)}/{cls._memsize}")
    r = cls(memmap.MemoryMapBytes(data))
    bad = [c for c in r._checksums() if c.get_existing(r._mmap) != c.get_calculated(r._mmap)]
    out = HERE / "backups" / f"vx8-{cls.MODEL}-{time.strftime('%Y-%m-%d-%H%M%S')}.img"
    r.save_mmap(str(out))
    print(f"saved {out} ({cls.MODEL}), checksums {'OK' if not bad else 'BAD: %d' % len(bad)}")


main()
