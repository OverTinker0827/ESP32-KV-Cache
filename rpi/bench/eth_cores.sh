#!/bin/bash
# Entry P12: how each server runs with 1, 2, 3 and 4 server cores, with the remaining cores idle or busy.
# Runs in WSL on the laptop (client over the direct Ethernet cable). Server cores are taken from the top
# (1 core = cpu3, 2 = cpu2-3, 3 = cpu1-3, 4 = cpu0-3), so cpu0, which takes all NIC interrupts, is used last.
# "busy" = one bench/hog.c process pinned to every core the server does not use (CPU + L3/DRAM pressure).
B=/mnt/c/Users/preet/Desktop/pagp/rpi/bench
PI=169.254.194.68
CTL="ssh -n -o BatchMode=yes deadname@$PI ~/kvpi/eth_ctl.sh"
SERVERS=${SERVERS:-"kvpi6 redis valkey"}
export WLF=${WLF:-"^(get_P1|set_P1|mix90_P1|get_P16|mix90_P16|zipf90_P16) "}
export REPS=${REPS:-3}
$CTL hog_off >/dev/null
$CTL os_on 0
CFGS=${CFGS:-"1 idle,1 busy,2 idle,2 busy,3 idle,3 busy,4 idle"}   # comma-separated, to resume a run
IFS=, read -ra CFGL <<< "$CFGS"
for cfg in "${CFGL[@]}"; do
  set -- $cfg; n=$1; mode=$2; first=$((4 - n))
  others=$(seq -s, 0 $((first - 1)) 2>/dev/null)
  [ "$mode" = busy ] && $CTL hog_on $others
  echo "#### cores=$n (cpu$first-3) others=$mode ($others) $($CTL load)"
  NCORES=$n FIRST=$first bash $B/eth_bench.sh p12_${n}c_${mode} $SERVERS
  $CTL hog_off >/dev/null
done
$CTL os_off
