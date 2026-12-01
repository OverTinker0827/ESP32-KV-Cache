#!/bin/bash
# Ethernet receive-path A/B on kvpi (Entry P11): A plain (done before), B RFS, C 3 workers on cpu1-3 (cpu0 = NIC)
B=/mnt/c/Users/preet/Desktop/pagp/rpi/bench/eth_bench.sh
CTL="ssh -n -o BatchMode=yes deadname@169.254.194.68 ~/kvpi/eth_ctl.sh"
$CTL os_on f rfs; WLF='get_P1|get_P16' REPS=2 bash $B rfs kvpi6; $CTL os_off
$CTL os_on 0;     WLF='get_P1|get_P16' REPS=2 NCORES=3 FIRST=1 bash $B cpu0nic kvpi6; $CTL os_off
$CTL os_on f rfs; WLF='get_P1|get_P16' REPS=2 NCORES=3 FIRST=1 bash $B cpu0nic_rfs kvpi6; $CTL os_off
