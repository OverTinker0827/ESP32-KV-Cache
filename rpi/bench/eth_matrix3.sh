#!/bin/bash
# Entry P11 (round 3): kvpi with cpu0 left to the NIC (3 workers on cpu1-3) vs Redis and Valkey on all 4
# cores, three interleaved passes (orders rotate), 2 runs each -> median of 6 per server and workload.
B=/mnt/c/Users/preet/Desktop/pagp/rpi/bench/eth_bench.sh
CTL="ssh -n -o BatchMode=yes deadname@169.254.194.68 ~/kvpi/eth_ctl.sh"
$CTL os_on 0
REPS=2 bash $B p11c kvpi6nic redis valkey
REPS=2 bash $B p11d redis valkey kvpi6nic
REPS=2 bash $B p11e valkey kvpi6nic redis
$CTL os_off
python3 - <<'PY'
import csv, glob, os, statistics as st, collections
rows = collections.defaultdict(list)
for f in glob.glob(os.path.expanduser("~/kv/results/eth_p11[cde]_*.csv")):
    for r in csv.DictReader(open(f)):
        rows[(r["server"], r["workload"])].append(r)
servers = ["kvpi6nic", "redis", "valkey"]
wls = ["get_P1", "set_P1", "mix90_P1", "get_P16", "set_P16", "mix90_P16", "zipf90_P16", "val1k_P1", "conn1000_P1"]
print("== median of 6 runs (three interleaved passes): ops/s [server us/req] spread  p99 us")
for w in wls:
    line = f"{w:12s}"
    for s in servers:
        v = rows.get((s, w), [])
        ops = [float(x["ops"]) for x in v]
        if not ops:
            continue
        us = st.median(float(x["server_us_per_req"]) for x in v)
        p99 = st.median(float(x["p99_us"]) for x in v)
        sp = max(ops) / max(min(ops), 1) - 1
        line += f" | {s} {st.median(ops):>9.0f} [{us:5.2f}] {sp*100:3.0f}% p99 {p99:7.0f}"
    print(line)
PY
