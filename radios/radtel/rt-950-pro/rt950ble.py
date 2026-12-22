"""Radtel RT-950 Pro clone protocol over Bluetooth LE.

Link: FF31 unlock frame, then the cable clone protocol over FFE1
(write + notify). Protocol and image layout follow pe1hvh/chirp_radtel_rt950pro
(docs/protocol.md, docs/memory-map.md), so images are comparable with theirs.
"""

import asyncio
import random
import time

from bleak import BleakClient, BleakScanner

DEFAULT_ADDR = "DC:04:5A:2D:C7:5F"
FFE1 = "0000ffe1-0000-1000-8000-00805f9b34fb"
FF31 = "0000ff31-0000-1000-8000-00805f9b34fb"
UNLOCK = bytes.fromhex("3F3F3F3F022E171D5E57252F57136256044B2342")

XOR_KEYS = (
    b"BHT ", b"CO 7", b"A ES", b" EIY", b"M PQ",
    b"XN Y", b"RVB ", b" HQP", b"W RC", b"MS N",
    b" SAT", b"K DH", b"ZO R", b"C SL", b"6RB ",
    b" JCG", b"PN V", b"J PK", b"EK L", b"I LZ",
)

R, W, T, X = 0x52, 0x57, 0x54, 0x58   # read/write main, read/write APRS
WRITE = {R: W, T: X}
BLOCK = 0x80
# (command, start, length, name), concatenated in this order (35456 bytes)
SEGMENTS = (
    (R, 0x0000, 0x8000, "channels"),
    (R, 0x8000, 0x0100, "VFO A/B/C and radio state"),
    (R, 0x9000, 0x0100, "function settings"),
    (R, 0xA000, 0x0200, "DTMF"),
    (R, 0xB000, 0x0200, "FM/AM/SSB parameters"),
    (R, 0xD000, 0x0300, "FM/AM/SSB names"),
    (T, 0x0000, 0x0080, "APRS"),
    (R, 0xC000, 0x0100, "zone names"),
)


def offset(addr, space=R):
    """Image offset of an address in the main (R) or APRS (T) space."""
    pos = 0
    for cmd, start, length, _ in SEGMENTS:
        if cmd == space and start <= addr < start + length:
            return pos + addr - start
        pos += length
    raise ValueError(f"0x{addr:04X} is not in the image")


def select_key(frame):
    code = frame[4]
    pos = 5 + 2 * (code - 0x10) if code < 0x20 else 6 + 2 * (code - 0x20)
    return XOR_KEYS[frame[pos]]


def xor_block(data, key):
    """Encode or decode a block (the operation is its own inverse)."""
    out = bytearray(data)
    for i, v in enumerate(out):
        k = key[i % 4]
        if k != 0x20 and v not in (0x00, 0xFF) and v not in (k, k ^ 0xFF):
            out[i] = v ^ k
    return bytes(out)


class Link:
    def __init__(self, client):
        self.c = client
        self.buf = bytearray()
        self.key = None

    async def write(self, data):
        for i in range(0, len(data), 20):   # MTU is pinned at 23
            await self.c.write_gatt_char(FFE1, data[i:i + 20], response=True)

    async def read(self, n, timeout=5.0):
        end = time.monotonic() + timeout
        while len(self.buf) < n and time.monotonic() < end:
            await asyncio.sleep(0.01)
        if len(self.buf) < n:
            raise RuntimeError(f"timeout: got {len(self.buf)} of {n} bytes")
        out = bytes(self.buf[:n])
        del self.buf[:n]
        return out

    async def open(self):
        await self.c.start_notify(FFE1, lambda _c, d: self.buf.extend(d))
        await self.c.write_gatt_char(FF31, UNLOCK, response=True)
        await asyncio.sleep(0.5)
        self.buf.clear()  # unlock reply ("!!!!...")
        await self.write(b"PROGRAMBT9000U")
        if await self.read(1) != b"\x06":
            raise RuntimeError("no ACK to PROGRAMBT9000U")
        await self.write(b"F")
        ident = await self.read(16)
        await self.write(b"M")
        model = (await self.read(12)).decode("ascii", "replace").strip()
        if not model.startswith("RT-950"):
            raise RuntimeError(f"unexpected model {model!r}")
        frame = bytearray(25)
        frame[0:4] = b"SEND"
        frame[4] = (random.randint(1, 2) << 4) | random.randint(0, 4)
        for i in range(19):
            frame[5 + i] = random.randrange(len(XOR_KEYS))
        await self.write(bytes(frame))
        if await self.read(1) != b"\x06":
            raise RuntimeError("no ACK to SEND frame")
        self.key = select_key(frame)
        return model, ident

    async def read_block(self, cmd, addr):
        hdr = bytes((cmd, addr >> 8, addr & 0xFF, BLOCK))
        await self.write(hdr)
        ans = await self.read(4 + BLOCK)
        if ans[:4] != hdr:
            raise RuntimeError(f"bad echo {ans[:4].hex()} for {hdr.hex()}")
        return xor_block(ans[4:], self.key)

    async def write_block(self, addr, data, space=R):
        """Write one block; the radio ACKs after storing it in flash."""
        assert len(data) == BLOCK
        await self.write(bytes((WRITE[space], addr >> 8, addr & 0xFF, BLOCK)) + xor_block(data, self.key))
        # CHIRP's timings: 10 s for the main space; the APRS block up to 30 s, then a 0.6 s pause
        ack = await self.read(1, timeout=30.0 if space == T else 10.0)
        if ack != b"\x06":
            raise RuntimeError(f"no ACK writing 0x{addr:04X} (got {ack.hex()})")
        if space == T:
            await asyncio.sleep(0.6)

    async def close(self):
        await self.write(b"E")


async def connect(addr, tries=5):
    for attempt in range(1, tries + 1):
        dev = await BleakScanner.find_device_by_address(addr, timeout=10)
        if dev is None:
            print(f"attempt {attempt}: radio not seen", flush=True)
            continue
        client = BleakClient(dev, timeout=20)
        try:
            await client.connect()
            return client
        except Exception as e:
            print(f"attempt {attempt}: {e}", flush=True)
            await asyncio.sleep(2)
    raise SystemExit("could not connect")


async def run(addr, jobs, sessions=10):
    """Run a list of block jobs (async fn(link)), reconnecting on link loss.

    BLE drops now and then; each job is one independent block transfer, so a
    new session (connect, handshake) resumes at the job that failed.
    Returns the jobs' results in order.
    """
    results = []
    t0 = time.monotonic()
    for session in range(1, sessions + 1):
        client = await connect(addr)
        link = Link(client)
        try:
            model, ident = await link.open()
            print(f"session {session}: model {model}, F {ident.hex()}", flush=True)
            while len(results) < len(jobs):
                results.append(await jobs[len(results)](link))
                n = len(results)
                if n % 16 == 0 or n == len(jobs):
                    print(f"{n}/{len(jobs)} blocks, {time.monotonic() - t0:.0f}s", flush=True)
            await link.close()
            return results
        except Exception as e:
            print(f"link lost at block {len(results)}: {e!r}", flush=True)
        finally:
            try:
                await client.disconnect()
            except Exception:
                pass
        await asyncio.sleep(2)
    raise SystemExit(f"gave up after {sessions} sessions")


async def read_image(addr):
    jobs = [lambda link, cmd=cmd, a=a: link.read_block(cmd, a)
            for cmd, start, length, _ in SEGMENTS
            for a in range(start, start + length, BLOCK)]
    return b"".join(await run(addr, jobs))
