import sys; from k5io import Radio
r = Radio(); v = r.hello(); print("version:", v)
if not v: sys.exit(1)
size = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x2000
d = bytearray()
for off in range(0, size, 16): d += r.read(off)
open(sys.argv[1], "wb").write(d); print("dumped", len(d))
