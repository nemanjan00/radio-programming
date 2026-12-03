from k5io import Radio
r = Radio(); print(r.hello())
regions = {"attr": (0x8000, 0x8870), "vfo": (0x9000, 0x90F0), "settings": (0xA000, 0xA180)}
for name, (a, b) in regions.items():
    d = b"".join(r.read(o) for o in range(a, b, 16))
    open(f"{__import__("os").path.dirname(__file__) or "."}/backups/fusion-{name}-{a:04X}.bin", "wb").write(d)
# also channels+names region first 0x200
open(f"{__import__("os").path.dirname(__file__) or "."}/backups/fusion-ch-0000.bin","wb").write(b"".join(r.read(o) for o in range(0, 0x100, 16)))
