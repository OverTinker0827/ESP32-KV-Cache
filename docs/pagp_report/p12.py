# Loads Entry P12 (cores x idle/busy over Ethernet) medians from rpi/results/eth_p12/*.csv.
import csv
import glob
import os
import statistics as st
from collections import defaultdict

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "rpi", "results", "eth_p12")
SERVERS = ["kvpi6", "redis", "valkey"]
NAMES = {"kvpi6": "kvpi v6", "redis": "Redis 8.12", "valkey": "Valkey 9.2.1"}
WLS = ["get_P1", "set_P1", "mix90_P1", "get_P16", "mix90_P16", "zipf90_P16"]
CFGS = [(1, "idle"), (1, "busy"), (2, "idle"), (2, "busy"), (3, "idle"), (3, "busy"), (4, "idle")]


def load():
    """-> {(cores, mode, server, workload): dict(ops, p99, cpu, us)} using medians over the repetitions."""
    rows = defaultdict(list)
    for f in glob.glob(os.path.join(DIR, "eth_p12_*.csv")):
        for r in csv.DictReader(open(f)):
            tag = r["tag"]                      # p12_2c_busy
            _, c, mode = tag.split("_")
            rows[(int(c[:-1]), mode, r["server"], r["workload"])].append(r)
    out = {}
    for k, v in rows.items():
        out[k] = dict(ops=st.median(float(x["ops"]) for x in v),
                      lo=min(float(x["ops"]) for x in v), hi=max(float(x["ops"]) for x in v),
                      p99=st.median(float(x["p99_us"]) for x in v),
                      cpu=st.median(float(x["server_cpu_pct"]) for x in v),
                      us=st.median(float(x["server_us_per_req"]) for x in v),
                      n=len(v))
    return out


if __name__ == "__main__":
    d = load()
    for w in WLS:
        print(f"== {w}")
        for c, m in CFGS:
            line = f"  {c}c {m:4s}"
            for s in SERVERS:
                v = d.get((c, m, s, w))
                line += f" | {s:7s} {v['ops']:>10,.0f} [{v['us']:5.2f} us, {v['cpu']:4.0f}%]" if v else f" | {s:7s} -"
            print(line)
