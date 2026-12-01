#!/bin/bash
# per-run values of chosen Ethernet cells: rep, ops, p50, p99, p999, client cpu, errors, server cpu, us/req
mkdir -p /mnt/c/Users/preet/Desktop/pagp/rpi/results/eth_p11
cp ~/kv/results/eth_p11*.csv /mnt/c/Users/preet/Desktop/pagp/rpi/results/eth_p11/
cd ~/kv/results
for cell in "$@"; do
  for p in a b; do
    f=eth_p11${p}_${cell}.csv
    [ -f $f ] && tail -n +2 $f | cut -d, -f4,5,6,7,9,11,12 | sed "s/^/  p11$p $cell rep=/"
  done
done
