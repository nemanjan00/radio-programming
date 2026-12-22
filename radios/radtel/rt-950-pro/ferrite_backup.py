#!/usr/bin/env python3
"""Whole-radio backup through Ferrite's reader image, over the programming cable at a fixed 115200.

The reader (ferrite-reader.btf, flashed with Ferrite's tools/flash.py) speaks a line console with `fdump`
(binary dump of the SPI flash) and `mdump` (hex dump of the MCU's own flash). Protocol: Ferrite's
crates/ferrite-core/src/reader.rs. Everything stays at 115200 because the Glasgow UART can't change rate
mid-session (`fdump ... 115200`). Read only: the reader has no write commands.

Writes into OUT_DIR, as Ferrite's flash.py expects beside --backup:
  flash.bin   the whole SPI flash (4 MB), checked against the radio's own `flashcrc`
  marker.bin  the 16 bytes at 0x080F0000 (stock's marker sector)
  icons.bin   stock's menu icons, 161,472 bytes from 0x08080000

    python3 ferrite_backup.py PORT OUT_DIR
"""
import hashlib
import struct
import sys
import time
import zlib
from pathlib import Path

import serial

BLOCK_HDR = 10
ACK, NAK, CAN = b"\x06", b"\x15", b"\x18"
CHUNK = 0x80000                         # one fdump per 512 KB, so a failure only repeats that much
MARKER, MARKER_LEN = 0x080F0000, 16
ICONS, ICONS_LEN = 0x08080000, 161_472


class Console:
    def __init__(self, port):
        self.s = serial.Serial(port, 115200, timeout=0.2)

    def read_until(self, token, timeout):
        buf, end = b"", time.monotonic() + timeout
        while token not in buf:
            if time.monotonic() > end:
                raise TimeoutError(f"waiting for {token!r}, got {buf[-200:]!r}")
            buf += self.s.read(4096)
        return buf

    def cmd(self, line, timeout=10):
        self.s.reset_input_buffer()
        self.s.write(line.encode() + b"\r")
        out = self.read_until(b"> ", timeout).decode("latin-1")
        return out.split("\n", 1)[1] if "\n" in out else out   # drop the echoed command

    def read_exact(self, n, timeout):
        buf, end = b"", time.monotonic() + timeout
        while len(buf) < n:
            if time.monotonic() > end:
                raise TimeoutError(f"got {len(buf)} of {n} bytes")
            buf += self.s.read(n - len(buf))
        return buf

    def fdump(self, addr, length):
        """One `fdump` of the SPI flash; returns the bytes, checked per frame and by the end frame's CRC-32."""
        self.s.reset_input_buffer()
        self.s.write(f"fdump 0x{addr:X} 0x{length:X} 115200\r".encode())
        ready = self.read_until(b"ready", 5)
        if b"\n" not in ready.split(b"ready", 1)[1]:         # the rest of the line, unless it came already
            ready += self.read_until(b"\n", 2)
        if b"fdump:" in ready:
            raise RuntimeError(ready.decode("latin-1").strip())
        for _ in range(30):                                  # FDS1 until FDOK (the radio gives up after 3 s)
            self.s.write(b"FDS1")
            got = self.s.read(64)
            if b"FDOK" in got:
                break
        else:
            raise RuntimeError("no FDOK")
        data, resends = bytearray(), 0
        while True:
            # find the frame start, then header, payload and CRC
            b = b""
            while not b.endswith(b"FD"):
                b = (b + self.read_exact(1, 3))[-2:]
            hdr = b"FD" + self.read_exact(BLOCK_HDR - 2, 3)
            kind, faddr, flen = hdr[2], *struct.unpack("<IH", hdr[4:10])
            body = self.read_exact(flen, 5)
            crc = struct.unpack("<I", self.read_exact(4, 3))[0]
            if zlib.crc32(hdr + body) != crc:
                resends += 1
                self.s.write(NAK)
                continue
            if kind == ord("B"):
                want = addr + len(data)
                if faddr == want:
                    data += body
                elif faddr + flen != want:                   # an old frame again (lost ACK): ACK, keep data
                    self.s.write(CAN)
                    raise RuntimeError(f"frame at 0x{faddr:X}, expected 0x{want:X}")
                self.s.write(ACK)
                if len(data) % 0x10000 == 0:
                    print(f"\r  0x{addr + len(data):06X}", end="", flush=True)
            elif kind == ord("E"):
                start, total, dcrc, _ = struct.unpack("<IIII", body)
                self.s.write(ACK)
                if (start, total) != (addr, length) or len(data) != length or zlib.crc32(data) != dcrc:
                    raise RuntimeError(f"end frame disagrees: 0x{start:X}+0x{total:X} crc {dcrc:08X}, "
                                       f"have {len(data)} bytes crc {zlib.crc32(data):08X}")
                break
        tail = self.read_until(b"> ", 5).decode("latin-1")
        if f"crc32 {zlib.crc32(data):08X}" not in tail.upper().replace("CRC32", "crc32"):
            raise RuntimeError(f"radio's end line disagrees: {tail.strip()}")
        return bytes(data), resends

    def mdump(self, addr, length):
        out = self.cmd(f"mdump 0x{addr:X} {length}", timeout=60 + length // 200)
        data = bytearray()
        for line in out.splitlines():
            line = line.strip()
            if ":" not in line or "*" not in line:
                continue
            a, rest = line.split(":", 1)
            hexs, total = rest.split("*", 1)
            chunk = bytes.fromhex(hexs.strip())
            if int(a, 16) != addr + len(data) or sum(chunk) & 0xFF != int(total.strip()[:2], 16) & 0xFF:
                raise RuntimeError(f"bad mdump line: {line[:80]}")
            data += chunk
        if len(data) != length or "dump: end" not in out:
            raise RuntimeError(f"mdump 0x{addr:X}: got {len(data)} of {length} bytes")
        return bytes(data)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    c = Console(sys.argv[1])
    c.s.write(b"\r")
    c.read_until(b"> ", 10)
    print("sys:", c.cmd("sys").strip())
    info = c.cmd("flash").strip()
    print("flash:", info)
    kb = int(info.split("(")[1].split(",")[1].split("KB")[0])   # "flash id EF4016 (Winbond, 4096 KB) ..."
    size = kb * 1024

    have = lambda f, n: (out / f).exists() and (out / f).stat().st_size == n   # kept from an earlier run
    if not have("marker.bin", MARKER_LEN):
        (out / "marker.bin").write_bytes(c.mdump(MARKER, MARKER_LEN))
    print(f"marker: {(out / 'marker.bin').read_bytes().hex()}")
    if not have("icons.bin", ICONS_LEN):
        print("icons (hex dump, a minute or two) ...", flush=True)
        (out / "icons.bin").write_bytes(c.mdump(ICONS, ICONS_LEN))

    flash, resends = bytearray(), 0
    t0 = time.monotonic()
    for a in range(0, size, CHUNK):
        for attempt in range(3):
            try:
                part, r = c.fdump(a, min(CHUNK, size - a))
                break
            except (RuntimeError, TimeoutError) as e:
                print(f"\n  chunk 0x{a:06X} attempt {attempt + 1}: {e}")
                c.s.write(CAN)
                time.sleep(4)
                c.s.write(b"\r")
                c.read_until(b"> ", 10)
        else:
            sys.exit("giving up")
        flash += part
        resends += r
        print(f"\r  {len(flash) >> 10} / {size >> 10} KB, {time.monotonic() - t0:.0f} s", flush=True)
    (out / "flash.bin.unverified").write_bytes(flash)
    # flashcrc runs in the background on the radio: the prompt comes back at once, the result line later
    c.s.reset_input_buffer()
    c.s.write(b"flashcrc\r")
    radio_crc = c.read_until(b"flash crc32", 180)
    if b"\n" not in radio_crc.split(b"flash crc32", 1)[1]:   # the rest of the line, unless it came already
        radio_crc += c.read_until(b"\n", 5)
    radio_crc = radio_crc.decode("latin-1")
    radio_crc = radio_crc[radio_crc.index("flash crc32"):].splitlines()[0]
    mine = f"{zlib.crc32(flash):08X}"
    print(f"flashcrc: {radio_crc}\nours:     {mine}, {resends} resent frames")
    if mine not in radio_crc.upper():
        sys.exit("the whole-chip CRC doesn't match the radio's: backup NOT good")
    (out / "flash.bin.unverified").rename(out / "flash.bin")
    for f in ("flash.bin", "marker.bin", "icons.bin"):
        print(f"{f}: {hashlib.sha256((out / f).read_bytes()).hexdigest()}")
    print("backup good")


if __name__ == "__main__":
    main()
