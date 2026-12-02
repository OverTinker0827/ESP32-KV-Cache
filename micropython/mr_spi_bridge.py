# Entry 8: microredis behind the same WiFi co-processor as the C cache.
# The ESP8266 (spilink/esp8266_bridge) owns WiFi and the TCP clients; this script is the SPI master
# on the ESP32 (VSPI: SCK 18, MOSI 23, MISO 19, CS 5) speaking the same link protocol as
# kvcache/main/server_spi.c, and hands every client connection to microredis's own connection
# handler through small reader/writer objects. microredis itself is unchanged.
#   frame: [0] seq [1] type|rx_full<<4 [2] conn [3] len [4..27] payload [28..31] crc32 (= binascii.crc32)
#   status: [7:0] seq applied, bit 8 crc bad, bit 9 more, [19:16] conn buffers full, [31:24] 0xA5
import gc
import struct
import time

import machine
from binascii import crc32
from machine import Pin, SPI

try:
    import asyncio
except ImportError:
    import uasyncio as asyncio

machine.freq(240_000_000)
from microredis.main import MicroRedisServer  # noqa: E402

NCONN = 4
PAY = 24
T_NONE, T_DATA, T_OPEN, T_CLOSE = 0, 1, 2, 3

cs = Pin(5, Pin.OUT, value=0)  # idles low: the ESP8266 boot pin (GPIO15) must stay low
spi = SPI(2, baudrate=16_000_000, polarity=0, phase=1, sck=Pin(18), mosi=Pin(23), miso=Pin(19))
txb = bytearray(34)
rxb = bytearray(34)
sts_tx = bytearray(5)
sts_rx = bytearray(5)
sts_tx[0] = 0x04
stats = {"ex": 0, "rewrite": 0, "reread": 0}


def pulse():
    cs.value(1)
    time.sleep_us(2)
    cs.value(0)


def xfer(tx, rx):
    pulse()
    spi.write_readinto(tx, rx)
    pulse()
    time.sleep_us(20)


def read_status():
    xfer(sts_tx, sts_rx)
    return struct.unpack("<I", sts_rx[1:5])[0]


def exchange(frame):
    """write frame, wait for the slave to apply it, read its reply; returns (status, reply) or None"""
    seq = frame[0]
    for w in range(8):
        if w:
            stats["rewrite"] += 1
        txb[0] = 0x02
        txb[1] = 0
        txb[2:34] = frame
        xfer(txb, rxb)
        t0 = time.ticks_us()
        got = False
        while time.ticks_diff(time.ticks_us(), t0) < 3000:
            s = read_status()
            if (s >> 24) == 0xA5 and (s & 0xFF) == seq:
                got = True
                break
        if not got or (s & 0x100):
            continue
        for k in range(4):
            if k:
                stats["reread"] += 1
            txb[0] = 0x03
            txb[1] = 0
            for i in range(2, 34):
                txb[i] = 0
            xfer(txb, rxb)
            r = bytes(rxb[2:34])
            if r[0] == seq and struct.unpack("<I", r[28:32])[0] == crc32(r[:28]):
                stats["ex"] += 1
                return s, r
    return None


def cmd_end(b):
    """end offset of the first complete RESP array command in b, or -1"""
    if not b or b[0] != 42:  # '*'
        return 0 if b else -1  # not an array: pass the bytes through (microredis reports the error)
    e = b.find(b"\r\n")
    if e < 0:
        return -1
    n = int(b[1:e])
    p = e + 2
    for _ in range(n):
        e = b.find(b"\r\n", p)
        if e < 0:
            return -1
        p = e + 2 + int(b[p + 1:e]) + 2
        if p > len(b):
            return -1
    return p


class Reader:
    """microredis's parser mis-parses a command split across two reads (reproduced on the laptop
    with its own RESPParser) and parses only one command per read. The link delivers 24-byte
    pieces, so we hand microredis exactly one complete command per read: its best case."""

    def __init__(self):
        self.buf = bytearray()
        self.ev = asyncio.Event()
        self.eof = False

    def feed(self, b):
        self.buf.extend(b)
        self.ev.set()

    async def read(self, n=-1):
        while True:
            end = cmd_end(self.buf)
            if end > 0 or self.eof:
                break
            if end == 0:  # not RESP: give it everything
                end = len(self.buf)
                break
            self.ev.clear()
            await self.ev.wait()
        if not self.buf:
            return b""
        if end <= 0:
            end = len(self.buf)
        out = bytes(self.buf[:end])
        self.buf = self.buf[end:]
        return out


class Writer:
    def __init__(self, cid):
        self.cid = cid
        self.out = bytearray()
        self.closed = False

    def get_extra_info(self, name, default=None):
        return ("spi-conn", self.cid)

    def write(self, data):
        self.out.extend(data)

    async def drain(self):
        while len(self.out) > 4096 and not self.closed:  # let the link catch up
            await asyncio.sleep_ms(1)

    def close(self):
        self.closed = True

    async def wait_closed(self):
        pass


conns = [None] * NCONN  # (reader, writer, close_sent)


async def link(srv):
    seq = 1
    st = 0
    rr = 0
    idle = 0
    t_stat = time.ticks_ms()
    while True:
        frame = bytearray(32)
        frame[0] = seq
        sent = None
        rx_full = 0
        for k in range(NCONN):
            i = (rr + k) % NCONN
            c = conns[i]
            if c is None:
                continue
            rd, wr, _ = c
            if len(rd.buf) > 2048:
                rx_full |= 1 << i
            if sent is None and wr.out and not (st & (1 << (16 + i))):
                n = min(PAY, len(wr.out))
                frame[1] = T_DATA
                frame[2] = i
                frame[3] = n
                frame[4:4 + n] = wr.out[:n]
                sent = (i, n, False)
            elif sent is None and wr.closed and not wr.out:
                frame[1] = T_CLOSE
                frame[2] = i
                sent = (i, 0, True)
        rr = (rr + 1) % NCONN
        frame[1] |= rx_full << 4
        frame[28:32] = struct.pack("<I", crc32(bytes(frame[:28])))
        res = exchange(frame)
        if res is None:
            await asyncio.sleep_ms(10)
            continue
        st, r = res
        seq = 1 if seq == 255 else seq + 1
        if sent:
            i, n, closing = sent
            if closing:
                conns[i] = None
            elif conns[i]:
                wr = conns[i][1]
                wr.out = wr.out[n:]
        t, ci, ln = r[1] & 15, r[2], r[3]
        if ci < NCONN:
            if t == T_OPEN:
                rd, wr = Reader(), Writer(ci)
                conns[ci] = (rd, wr, False)
                asyncio.create_task(serve(srv, ci, rd, wr))
            elif t == T_CLOSE and conns[ci]:
                conns[ci][0].eof = True
                conns[ci][0].ev.set()
                conns[ci][1].closed = True
                conns[ci] = None
            elif t == T_DATA and conns[ci] and ln:
                conns[ci][0].feed(r[4:4 + ln])
        if sent or t != T_NONE or (st & 0x200):
            idle = 0
            await asyncio.sleep_ms(0)  # let microredis run
        else:
            idle += 1
            await asyncio.sleep_ms(1 if idle > 20 else 0)
        if time.ticks_diff(time.ticks_ms(), t_stat) > 10000:
            t_stat = time.ticks_ms()
            print("MRSPI exchanges=%d rewrites=%d rereads=%d heap_free=%d" % (stats["ex"], stats["rewrite"], stats["reread"], gc.mem_free()))


async def serve(srv, ci, rd, wr):
    try:
        await srv._client_connected(rd, wr)
    except Exception as e:  # microredis out of memory etc.: close this client
        print("MRSPI conn", ci, "error", e)
    wr.closed = True


async def main():
    srv = MicroRedisServer("127.0.0.1", 6380)  # its own socket server stays unused; we feed its handler
    asyncio.create_task(srv.start())
    await asyncio.sleep_ms(500)
    gc.collect()
    print("MRSPI READY heap_free=%d" % gc.mem_free())
    await link(srv)


asyncio.run(main())
