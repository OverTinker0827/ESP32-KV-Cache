#!/bin/bash
# Ethernet client smoke test (runs in WSL2 on the laptop): builds kvload natively and probes the
# server on the Pi over the direct gigabit cable.  usage: eth_client_smoke.sh [pi_ip] [port]
PI=${1:-169.254.194.68}; PORT=${2:-7777}
SRC=/mnt/c/Users/preet/Desktop/pagp/rpi/bench/kvload.c
mkdir -p ~/kv && gcc -O2 -march=native -pthread -Wall "$SRC" -o ~/kv/kvload -lm || exit 1
cd ~/kv
echo "c=1 P=1 (round trip):  $(./kvload -h $PI -p $PORT -t 1 -c 1 -D 4 -W 1 -L 100000 -r 100000)"
for t in 4 8 12; do
  echo "t=$t x 50 conns, P=1:   $(./kvload -h $PI -p $PORT -t $t -c 50 -P 1 -g 0.9 -r 100000 -D 4 -W 1)"
done
echo "t=8 x 25 conns, P=16:  $(./kvload -h $PI -p $PORT -t 8 -c 25 -P 16 -g 0.9 -r 100000 -D 4 -W 1)"
echo "(columns: ops/s, p50 us, p99 us, p99.9 us, client cpu %, errors)"
