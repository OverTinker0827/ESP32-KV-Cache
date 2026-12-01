#!/bin/bash
# Entry P11: every server on all 4 Pi cores, client on the laptop (WSL2) over the direct gigabit cable.
# OS settings (conntrack bypass on lo+eth0, skb_defer_max=0, EEE off, RPS off) for every server.
B=/mnt/c/Users/preet/Desktop/pagp/rpi/bench/eth_bench.sh
CTL="ssh -n -o BatchMode=yes deadname@169.254.194.68 ~/kvpi/eth_ctl.sh"
$CTL os_on 0
REPS=3 bash $B p11 kvpi6 redis valkey dragonfly keydb garnet
$CTL os_off
