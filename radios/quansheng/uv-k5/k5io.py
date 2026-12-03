import sys, time, struct, serial
import msg as mm

# USB-C (radio's own CDC port, "PUYA CDC DEMO") first, then the CH340 cable
CANDIDATES = ["/dev/ttyACM0", "/dev/ttyACM1", "/dev/ttyUSB0", "/dev/ttyUSB1"]

class Radio:
    def __init__(self, port="auto"):
        if port == "auto":
            port = find_port()
        self.port = port
        self.ser = serial.Serial(port, 38400, timeout=0.05)
        self.buf = bytearray()
        self.ts = int(time.time()) & 0xFFFFFFFF
    def send(self, m):
        self.ser.write(mm.make_packet(m.buf)); self.ser.flush()
    def recv(self, want, timeout=1.5):
        end = time.time() + timeout
        while time.time() < end:
            self.buf.extend(self.ser.read(256))
            while True:
                m = mm.fetch(self.buf)
                if m is None: break
                if m.get_msg_type() == want: return m
        return None
    def hello(self):
        self.ser.reset_input_buffer()
        m = mm.Msg(8); m.set_msg_type(0x0514); m.set_word_LE(4, self.ts); self.send(m)
        r = self.recv(0x0515)
        if not r: return None
        end = r.buf.find(b"\0", 4, 20)
        return r.buf[4:end if end != -1 else 20].decode("ascii", "replace")
    def read(self, off, n=16):
        for _ in range(5):
            m = mm.Msg(12); m.set_msg_type(0x051B); m.set_hw_LE(4, off); m.buf[6] = n; m.set_word_LE(8, self.ts); self.send(m)
            r = self.recv(0x051C)
            if r and r.get_hw_LE(4) == off: return bytes(r.buf[8:8 + n])
        raise IOError(f"read fail {off:#x}")
    def write(self, off, data):
        assert len(data) == 16
        for _ in range(5):
            m = mm.Msg(28); m.set_msg_type(0x051D); m.set_hw_LE(4, off); m.buf[6] = 16; m.buf[7] = 1
            m.set_word_LE(8, self.ts); m.buf[12:28] = data; self.send(m)
            r = self.recv(0x051E)
            if r and r.get_hw_LE(4) == off: return
        raise IOError(f"write fail {off:#x}")
    def reboot(self):
        m = mm.Msg(4); m.set_msg_type(0x05DD); self.send(m)

def find_port():
    import os
    for p in CANDIDATES:
        if not os.path.exists(p): continue
        try:
            r = Radio(p)
            ok = r.hello()
            r.ser.close()
            if ok: return p
        except (OSError, serial.SerialException):
            pass
    raise IOError("no radio answered on " + ", ".join(CANDIDATES))
