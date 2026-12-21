#!/usr/bin/env python3
"""Read-only backup of a Radtel RT-950 Pro over Bluetooth LE. Never sends a write command.

    python3 backup.py [--addr DC:04:5A:2D:C7:5F]
"""

import argparse
import asyncio
import time
from pathlib import Path

from rt950ble import DEFAULT_ADDR, read_image


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--addr", default=DEFAULT_ADDR)
    args = ap.parse_args()

    data = await read_image(args.addr)
    out = Path(__file__).parent / "backups" / time.strftime("rt950pro-%Y-%m-%d-%H%M%S.img")
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(data)
    print(f"wrote {out} ({len(data)} bytes)")


if __name__ == "__main__":
    asyncio.run(main())
