"""Laptop load generator with a per-second timeline (Entry 8).

Every request is timestamped, so the output has requests/s for each second of the run and the
latency of every request. Every reply is checked (GET must return the stored value).
Scenarios (run in this order, results appended to --out as JSON lines):
  steady   : --steady seconds, 4 clients, 1 request in flight each, 90 % GET / 10 % SET
  ramp     : 1, 2, then 4 clients, --step seconds each (same mix), one timeline
  pipeline : --pipe seconds, 4 clients x 16 requests in flight (skipped with --no-pipeline)
Usage: python tools/loadgen.py --host 192.168.1.12 --label ours_single --out results/entry8_load_ours_single.jsonl
"""
import argparse
import json
import random
import socket
import threading
import time

VAL = b"v" * 32
NKEYS = 256


def resp(*args):
    return b"*%d\r\n" % len(args) + b"".join(b"$%d\r\n%s\r\n" % (len(a), a) for a in args)


def key(i):
    return b"key:%012d" % i


GET_REPLY = b"$32\r\n" + VAL + b"\r\n"


class Client(threading.Thread):
    def __init__(self, host, port, cid, P, t_start, t_end, sink):
        super().__init__(daemon=True)
        self.host, self.port, self.cid, self.P = host, port, cid, P
        self.t_start, self.t_end, self.sink = t_start, t_end, sink
        self.errors = 0
        self.kinds = []
        self.rnd = random.Random(cid)

    def run(self):
        try:
            s = socket.create_connection((self.host, self.port), timeout=10)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError as e:
            self.errors += 1
            self.kinds.append("connect: " + type(e).__name__)
            return
        while time.time() < self.t_start:
            time.sleep(0.001)
        buf = b""
        while time.time() < self.t_end:
            ops = []
            for _ in range(self.P):
                k = self.rnd.randrange(NKEYS)
                ops.append(b"S" if self.rnd.random() < 0.1 else b"G")
            req = b"".join(resp(b"SET", key(self.rnd.randrange(NKEYS)), VAL) if o == b"S" else resp(b"GET", key(self.rnd.randrange(NKEYS)))
                           for o in ops)
            want = b"".join(b"+OK\r\n" if o == b"S" else GET_REPLY for o in ops)
            t0 = time.perf_counter()
            try:
                s.sendall(req)
                while len(buf) < len(want):
                    d = s.recv(65536)
                    if not d:
                        raise ConnectionError("closed")
                    buf += d
            except (OSError, ConnectionError) as e:
                self.errors += 1
                self.kinds.append("io: " + type(e).__name__)
                break
            t1 = time.perf_counter()
            got, buf = buf[:len(want)], buf[len(want):]
            if got != want:
                self.errors += 1
                self.kinds.append("wrong reply")
            self.sink.append((time.time(), (t1 - t0) * 1e6, self.P))
        s.close()


def preload(host, port):
    s = socket.create_connection((host, port), timeout=30)
    for i in range(NKEYS):
        s.sendall(resp(b"SET", key(i), VAL))
        b = b""
        while len(b) < 5:
            b += s.recv(16)
    s.close()


def phase(host, port, nclients, P, secs, t0=None):
    sink = []
    start = (t0 or time.time()) + 1.0
    cl = [Client(host, port, i, P, start, start + secs, sink) for i in range(nclients)]
    for c in cl:
        c.start()
    for c in cl:
        c.join(secs + 30)
    time.sleep(2.0)  # let the bridge free this phase's connection slots
    kinds = [k for c in cl for k in c.kinds]
    if kinds:
        print("ERRORS", nclients, "clients:", kinds, flush=True)
    return start, sink, sum(c.errors for c in cl)


def summarize(label, scen, start, secs, sink, errors, extra=None):
    per_s = [0] * int(secs)
    lat = []
    for t, us, P in sink:
        b = int(t - start)
        if 0 <= b < len(per_s):
            per_s[b] += P
        lat.append(us / P if P > 1 else us)  # per request (batch time / depth for pipelined)
    lat.sort()
    n = sum(per_s)
    pct = lambda q: round(lat[min(len(lat) - 1, int(len(lat) * q))]) if lat else 0
    r = {"label": label, "scenario": scen, "seconds": secs, "requests": n, "rps": round(n / secs, 1),
         "timeline_rps": per_s, "lat_p50_us": pct(0.5), "lat_p90_us": pct(0.9), "lat_p99_us": pct(0.99),
         "lat_max_us": round(lat[-1]) if lat else 0, "errors": errors,
         "lat_cdf_us": [pct(q / 100) for q in range(1, 100)]}
    if extra:
        r.update(extra)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--port", type=int, default=6379)
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--steady", type=int, default=60)
    ap.add_argument("--step", type=int, default=20)
    ap.add_argument("--pipe", type=int, default=20)
    ap.add_argument("--no-pipeline", action="store_true")
    ap.add_argument("--keys", type=int, default=256, help="keyspace (microredis cannot hold 256 distinct values)")
    a = ap.parse_args()
    global NKEYS
    NKEYS = a.keys
    preload(a.host, a.port)
    out = open(a.out, "a", encoding="utf-8")

    def emit(r):
        print(json.dumps({k: v for k, v in r.items() if k not in ("timeline_rps", "lat_cdf_us")}), flush=True)
        out.write(json.dumps(r) + "\n")
        out.flush()

    start, sink, err = phase(a.host, a.port, 4, 1, a.steady)
    emit(summarize(a.label, "steady_4clients", start, a.steady, sink, err))
    # ramp: one continuous timeline, clients 1 -> 2 -> 4
    t_base = time.time()
    tl, allsink, errs, steps = [], [], 0, []
    for n in (1, 2, 4):
        st, sink, err = phase(a.host, a.port, n, 1, a.step)
        r = summarize(a.label, f"clients_{n}", st, a.step, sink, err)
        steps.append({"clients": n, "rps": r["rps"], "lat_p50_us": r["lat_p50_us"], "lat_p99_us": r["lat_p99_us"],
                      "errors": err})
        tl += r["timeline_rps"]
        errs += err
    emit({"label": a.label, "scenario": "ramp", "step_seconds": a.step, "steps": steps, "timeline_rps": tl,
          "errors": errs})
    if not a.no_pipeline:
        start, sink, err = phase(a.host, a.port, 4, 16, a.pipe)
        emit(summarize(a.label, "pipelined_4x16", start, a.pipe, sink, err))
    out.close()


if __name__ == "__main__":
    main()
