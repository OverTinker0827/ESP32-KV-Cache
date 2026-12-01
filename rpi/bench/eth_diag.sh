#!/bin/bash
# Where is the unpipelined Ethernet limit? Run a 10 s GET P=1 load from WSL and sample, on the Pi,
# per-CPU busy/softirq (mpstat) and eth0 packet rates. usage: eth_diag.sh [server] [threads] [conns/thread]
PI=169.254.194.68; S=${1:-kvpi6}; T=${2:-12}; C=${3:-25}
CTL="ssh -n -o BatchMode=yes deadname@$PI ~/kvpi/eth_ctl.sh"
$CTL os_on 0 >/dev/null
$CTL stop >/dev/null; $CTL start $S 4
~/kv/kvload -h $PI -p 7777 -t 1 -c 1 -D 1 -W 0 -r 100000 -L 100000 >/dev/null
~/kv/kvload -h $PI -p 7777 -t $T -c $C -P 1 -g 1 -r 100000 -D 10 -W 1 > /tmp/diag_load.txt &
sleep 3
ssh -n deadname@$PI 'r0=$(cat /sys/class/net/eth0/statistics/rx_packets); t0=$(cat /sys/class/net/eth0/statistics/tx_packets);
  mpstat -P ALL 4 1 2>/dev/null | grep -E "Average|CPU" | head -7;
  r1=$(cat /sys/class/net/eth0/statistics/rx_packets); t1=$(cat /sys/class/net/eth0/statistics/tx_packets);
  echo "eth0 rx $(( (r1-r0)/4 )) pkt/s  tx $(( (t1-t0)/4 )) pkt/s"'
wait
echo "load: $(cat /tmp/diag_load.txt)"
$CTL stop >/dev/null; $CTL os_off >/dev/null
