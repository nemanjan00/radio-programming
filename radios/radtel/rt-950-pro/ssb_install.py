#!/usr/bin/env python3
"""Send the Si4732 SSB patch to an RT-950 Pro running Ferrite, over its link: cable or Bluetooth.

The patch comes from the owner's own stock firmware file (Ferrite's tools/ssbpatch.py extracts it); Ferrite
never ships it. Ferrite accepts only the known stock patch and stores it in SPI flash, where firmware updates
leave it alone. Protocol: `SSB_WRITE` (LINK-73, crates/ferrite-core/src/link.rs `ssb`): BEGIN (length, SHA-256),
PROGRAM (offset, up to 64 bytes of whole 8-byte records), FINISH, then CHECK until the store is done.

    python3 ssb_install.py ble:DC:04:5A:2D:C7:5F ssb.bin     # Bluetooth (Ferrite: MENU 0 9 2 1 on)
    python3 ssb_install.py /dev/ttyUSB0 ssb.bin              # the cable
"""
import hashlib
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.environ.get("FERRITE_TOOLS", str(Path.home() / "rt950/ferrite/tools")))
import ferrite_link as fl  # noqa: E402

BEGIN, PROGRAM, FINISH, CHECK = 0, 1, 2, 3
PIECE = 64
BUSY = fl.STATUS.index("busy")


def ask(link, payload, what):
    for _ in range(200):                                   # the store queues writes: busy means "again shortly"
        s, rest = link.ask(fl.SSB_WRITE, bytes(payload))
        if s == 0:
            return rest
        if s != BUSY:
            sys.exit(f"{what}: {fl.STATUS[s] if s < len(fl.STATUS) else s} {bytes(rest)!r}")
        time.sleep(0.1)
    sys.exit(f"{what}: still busy")


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    port, patch = sys.argv[1], Path(sys.argv[2]).read_bytes()
    sha = hashlib.sha256(patch).digest()
    print(f"patch: {len(patch)} bytes, sha256 {sha.hex()}")
    if len(patch) % 8 or patch[0] != 0x15:
        sys.exit("not an SSB patch (whole 8-byte records, starting with 0x15)")
    r = fl.Radio(port, name=b"ssb_install")
    try:
        held = ask(r.link, [CHECK], "CHECK")
        if held[:1] == b"\x01" and bytes(held[1:33]) == sha:
            print("the radio already holds this patch, verified")
            return
        if ask(r.link, [BEGIN] + list(len(patch).to_bytes(4, "little")) + list(sha), "BEGIN")[:1] == b"\x01":
            print("the radio already holds this patch, verified")
            return
        t0 = time.monotonic()
        for off in range(0, len(patch), PIECE):
            ask(r.link, [PROGRAM] + list(off.to_bytes(2, "little")) + list(patch[off:off + PIECE]), f"PROGRAM {off}")
            if off % 2048 == 0:
                print(f"\r  {off} / {len(patch)} bytes, {time.monotonic() - t0:.0f} s", end="", flush=True)
        print(f"\r  {len(patch)} / {len(patch)} bytes, {time.monotonic() - t0:.0f} s")
        ask(r.link, [FINISH], "FINISH")
        held = ask(r.link, [CHECK], "CHECK")
        if held[:1] != b"\x01" or bytes(held[1:33]) != sha:
            sys.exit(f"the radio doesn't report the patch as stored and verified: {bytes(held).hex()}")
        print("SSB patch stored and verified: USB, LSB and CW work in HF mode")
    finally:
        r.close()


if __name__ == "__main__":
    main()
