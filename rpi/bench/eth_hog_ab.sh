#!/bin/bash
# Entry P12 follow-up: why does throughput collapse when the other cores are busy?
# kvpi on 1 core (cpu3); background load on different cores and of different kinds.
B=/mnt/c/Users/preet/Desktop/pagp/rpi/bench
CTL="ssh -n -o BatchMode=yes deadname@169.254.194.68 ~/kvpi/eth_ctl.sh"
export WLF="^(get_P1|get_P16) " REPS=2
$CTL hog_off >/dev/null; $CTL os_on 0
for cfg in "none:" "mem012:0,1,2" "mem12:1,2" "mem0:0" "cpu012:0,1,2 -c"; do
  name=${cfg%%:*}; spec=${cfg#*:}
  [ -n "$spec" ] && $CTL hog_on $spec
  echo "#### 1 core (cpu3), load=$name ($spec) $($CTL load)"
  NCORES=1 FIRST=3 bash $B/eth_bench.sh p12ab_$name kvpi6
  $CTL hog_off >/dev/null
done
$CTL os_off
