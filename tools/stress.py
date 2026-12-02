"""Stress test for the cache over the network (Entry 8: WiFi -> ESP8266 -> SPI -> ESP32).

Parts (each prints one RESULT {json} line):
  soak     : 4 connections for --soak seconds, 70/30 GET/SET, 8 pipelined; every value carries
             (client, key, version) and every GET is checked against what that client last wrote
  churn    : --churn cycles of connect -> SET/GET -> close
  sizes    : SET + GET of values from 1 B to 60 KB, verified byte for byte
  overload : open 6 connections (the bridge serves 4): the extra ones must be refused cleanly and
             the 4 accepted ones must keep working; afterwards a new connection must work again
  fill     : SET 100 B values until the cache refuses (-OOM) or evicts; reports keys stored
Usage: python tools/stress.py --host 192.168.1.12 [--soak 60] [--churn 200]
"""
import argparse
import json
import multiprocessing as mp
import random
import socket
import time


def resp(*args):
    return b"*%d\r\n" % len(args) + b"".join(b"$%d\r\n%s\r\n" % (len(a), a) for a in args)


class Conn:
    def __init__(self, host, port, timeout=10):
        self.s = socket.create_connection((host, port), timeout=timeout)
        self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.buf = b""

    def _fill(self):
        d = self.s.recv(65536)
        if not d:
            raise ConnectionError("closed by server")
        self.buf += d

    def reply(self):
        """read one RESP reply: (type, value)"""
        while b"\r\n" not in self.buf:
            self._fill()
        i = self.buf.index(b"\r\n")
        line, t = self.buf[:i], self.buf[:1]
        if t == b"$":
            n = int(line[1:])
            if n < 0:
                self.buf = self.buf[i + 2:]
                return "$", None
            while len(self.buf) < i + 2 + n + 2:
                self._fill()
            v = self.buf[i + 2:i + 2 + n]
            self.buf = self.buf[i + 2 + n + 2:]
            return "$", v
        self.buf = self.buf[i + 2:]
        return t.decode(), line[1:]

    def cmd(self, *a):
        self.s.sendall(resp(*a))
        return self.reply()

    def close(self):
        self.s.close()


def soak_worker(args):
    host, port, cid, secs = args
    rnd = random.Random(cid)
    c = Conn(host, port)
    nkeys = 200
    ver = [0] * nkeys
    keys = [b"soak:%d:%04d" % (cid, k) for k in range(nkeys)]
    gets = sets = bad = miss = 0
    lat = []
    t_end = time.time() + secs
    while time.time() < t_end:
        batch = []
        for _ in range(8):
            k = rnd.randrange(nkeys)
            if rnd.random() < 0.3 or ver[k] == 0:
                ver[k] += 1
                batch.append(("S", k, ver[k]))
            else:
                batch.append(("G", k, ver[k]))
        out = b"".join(resp(b"SET", keys[k], b"%d:%d:%d:" % (cid, k, v) + b"p" * 20) if op == "S" else resp(b"GET", keys[k])
                       for op, k, v in batch)
        t0 = time.perf_counter()
        c.s.sendall(out)
        for op, k, v in batch:
            t, val = c.reply()
            if op == "S":
                sets += 1
                if t != "+":
                    bad += 1
            else:
                gets += 1
                if val is None:
                    miss += 1
                elif not val.startswith(b"%d:%d:%d:" % (cid, k, v)):
                    bad += 1
        lat.append((time.perf_counter() - t0) * 1e6)
    c.close()
    return gets, sets, bad, miss, lat


def soak(host, port, secs):
    with mp.Pool(4) as p:
        res = p.map(soak_worker, [(host, port, i, secs) for i in range(4)])
    g = sum(r[0] for r in res)
    s = sum(r[1] for r in res)
    bad = sum(r[2] for r in res)
    miss = sum(r[3] for r in res)
    lat = sorted(x for r in res for x in r[4])
    return {"part": "soak", "seconds": secs, "conns": 4, "pipeline": 8, "gets_checked": g, "sets": s,
            "wrong_values": bad, "missing": miss, "ops_per_s": round((g + s) / secs),
            "batch_p50_us": round(lat[len(lat) // 2]), "batch_p99_us": round(lat[len(lat) * 99 // 100]),
            "pass": bad == 0 and miss == 0}


def churn(host, port, n):
    ok = fail = 0
    t0 = time.time()
    for i in range(n):
        try:
            c = Conn(host, port, timeout=5)
            k = b"churn:%d" % i
            a = c.cmd(b"SET", k, b"v%d" % i)
            b = c.cmd(b"GET", k)
            c.cmd(b"DEL", k)
            c.close()
            ok += a == ("+", b"OK") and b == ("$", b"v%d" % i)
            fail += not (a == ("+", b"OK") and b == ("$", b"v%d" % i))
        except OSError:
            fail += 1
    dt = time.time() - t0
    return {"part": "churn", "cycles": n, "ok": ok, "failed": fail, "cycles_per_s": round(n / dt, 1), "pass": fail == 0}


def sizes(host, port):
    c = Conn(host, port, timeout=20)
    rows = []
    allok = True
    for n in (1, 100, 1000, 4000, 10000, 30000, 60000):
        v = bytes(random.Random(n).randrange(256) for _ in range(n))
        t0 = time.perf_counter()
        a = c.cmd(b"SET", b"size:%d" % n, v)
        t1 = time.perf_counter()
        b = c.cmd(b"GET", b"size:%d" % n)
        t2 = time.perf_counter()
        ok = a == ("+", b"OK") and b == ("$", v)
        allok &= ok
        rows.append({"bytes": n, "ok": ok, "set_ms": round((t1 - t0) * 1000, 1), "get_ms": round((t2 - t1) * 1000, 1),
                     "get_kB_per_s": round(n / 1024 / (t2 - t1), 1)})
        c.cmd(b"DEL", b"size:%d" % n)
    c.close()
    return {"part": "sizes", "rows": rows, "pass": allok}


def overload(host, port):
    conns, refused = [], 0
    for i in range(6):
        try:
            c = Conn(host, port, timeout=3)
            c.s.sendall(resp(b"PING"))
            c.s.settimeout(3)
            r = c.reply()
            if r == ("+", b"PONG"):
                conns.append(c)
            else:
                refused += 1
        except (OSError, ConnectionError):
            refused += 1
    working = 0
    for c in conns:
        try:
            working += c.cmd(b"PING") == ("+", b"PONG")
        except (OSError, ConnectionError):
            pass
        c.close()
    time.sleep(1.0)
    try:
        c = Conn(host, port, timeout=5)
        after = c.cmd(b"PING") == ("+", b"PONG")
        c.close()
    except (OSError, ConnectionError):
        after = False
    return {"part": "overload", "attempted": 6, "served": len(conns), "refused": refused,
            "served_still_working": working, "new_connection_after": after,
            "pass": len(conns) == 4 and working == 4 and after}


def fill(host, port):
    c = Conn(host, port, timeout=20)
    c.cmd(b"FLUSHALL")
    val = b"f" * 100
    n = 0
    stop = None
    t0 = time.time()
    while n < 200000:
        batch = [b"fill:%08d" % (n + i) for i in range(16)]
        c.s.sendall(b"".join(resp(b"SET", k, val) for k in batch))
        for i in range(16):
            t, v = c.reply()
            if t == "+":
                n += 1
            elif stop is None:
                stop = v.decode(errors="replace")
        if stop:
            break
    dt = time.time() - t0
    t, v = c.cmd(b"GET", b"fill:%08d" % 0)
    first_ok = v == val
    _, info = c.cmd(b"INFO")
    c.cmd(b"FLUSHALL")
    c.close()
    return {"part": "fill", "value_bytes": 100, "keys_stored": n, "stopped_with": stop, "seconds": round(dt, 1),
            "first_key_still_correct": first_ok, "pass": n > 0 and first_ok}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--port", type=int, default=6379)
    ap.add_argument("--soak", type=int, default=60)
    ap.add_argument("--churn", type=int, default=200)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    results = []
    for name, fn in (("soak", lambda: soak(a.host, a.port, a.soak)), ("churn", lambda: churn(a.host, a.port, a.churn)),
                     ("sizes", lambda: sizes(a.host, a.port)), ("overload", lambda: overload(a.host, a.port)),
                     ("fill", lambda: fill(a.host, a.port))):
        try:
            r = fn()
        except Exception as e:  # report and continue with the next part
            r = {"part": name, "error": repr(e), "pass": False}
        print("RESULT " + json.dumps(r), flush=True)
        results.append(r)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            for r in results:
                f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
