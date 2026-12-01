#!/bin/bash
# Entry P11 (clean): laptop on mains power. Two passes, forward and reverse server order, 3 runs each,
# so slow drift on the client side hits every server equally; the summary takes the median of all 6.
B=/mnt/c/Users/preet/Desktop/pagp/rpi/bench/eth_bench.sh
CTL="ssh -n -o BatchMode=yes deadname@169.254.194.68 ~/kvpi/eth_ctl.sh"
$CTL os_on 0
REPS=3 bash $B p11a kvpi6 redis valkey dragonfly keydb garnet
REPS=3 bash $B p11b garnet keydb dragonfly valkey redis kvpi6
$CTL os_off
python3 - <<'PY'
import csv, glob, os, statistics as st, collections
rows = collections.defaultdict(list)
for f in glob.glob(os.path.expanduser("~/kv/results/eth_p11[ab]_*.csv")):
    for r in csv.DictReader(open(f)):
        rows[(r["server"], r["workload"])].append(r)
servers = ["kvpi6", "redis", "valkey", "dragonfly", "keydb", "garnet"]
wls = ["get_P1", "set_P1", "mix90_P1", "get_P16", "set_P16", "mix90_P16", "zipf90_P16", "val1k_P1", "conn1000_P1"]
print("== median of 6 runs (two passes): ops/s [server us/req] spread")
for w in wls:
    line = f"{w:12s}"
    for s in servers:
        v = rows.get((s, w), [])
        if not v:
            line += f" {s}:-"
            continue
        ops = [float(x["ops"]) for x in v]
        us = st.median(float(x["server_us_per_req"]) for x in v)
        sp = max(ops) / max(min(ops), 1) - 1
        line += f" | {s} {st.median(ops):>9.0f} [{us:5.2f}] {sp*100:3.0f}%"
    print(line)
PY
