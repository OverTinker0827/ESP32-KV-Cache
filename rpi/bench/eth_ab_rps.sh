#!/bin/bash
# RPS A/B on kvpi over Ethernet: receive-packet steering off (all rx softirq on cpu0) vs spread over cpu0-3
B=/mnt/c/Users/preet/Desktop/pagp/rpi/bench/eth_bench.sh
CTL="ssh -n -o BatchMode=yes deadname@169.254.194.68 ~/kvpi/eth_ctl.sh"
for mask in 0 f; do
  $CTL os_on $mask
  WLF='get_P1|get_P16|mix90_P1' REPS=2 bash $B rps$mask kvpi6
  $CTL os_off
done
