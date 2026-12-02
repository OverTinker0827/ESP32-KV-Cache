#!/bin/bash
# Entry P13: memcached 1.6.45 added as a baseline, on loopback (client on the Pi), same harnesses as P8 and P9.
#  A. core-split matrix (kvbench.sh): GET/SET, P=1/P=16, 1c (cpu3), 2+2 (cpu2-3), 3+1 (cpu1-3);
#     kvpi v6 and Redis 8.12 rerun in the same session as anchors.
#  B. the 14 P9 workloads on 2+2 for memcached and kvpi v6 (files p13wl_*).
cd ~/kvpi
echo ondemand | sudo tee /sys/devices/system/cpu/cpufreq/policy0/scaling_governor >/dev/null
old_defer=$(cat /proc/sys/net/core/skb_defer_max)
sudo iptables -t raw -I PREROUTING -i lo -j NOTRACK; sudo iptables -t raw -I OUTPUT -o lo -j NOTRACK
sudo /usr/sbin/sysctl -q -w net.core.skb_defer_max=0
echo "## os: notrack=$(sudo iptables -t raw -S | grep -c NOTRACK) skb_defer_max=$(cat /proc/sys/net/core/skb_defer_max)"
S=~/kvpi/src
declare -A CPUS=([1]=3 [2]=2-3 [3]=1-3) CLI=([1]=0,1 [2]=0,1 [3]=0) CT=([1]=2 [2]=2 [3]=1) LIST=([1]=3 [2]=2,3 [3]=1,2,3)
cmd() {
  case $1 in
    kvpi6)     echo "./kvpi/build/v6/kvpi-server-uring -p 7777 -c ${LIST[$2]}" ;;
    redis)     echo "$S/redis-8.12.0/src/redis-server --port 7777 --save '' --appendonly no --protected-mode no --io-threads $2" ;;
    memcached) echo "$S/memcached-1.6.45/memcached -p 7777 -U 0 -t $2 -m 4096 -c 10000" ;;
  esac
}
for s in ${SERVERS:-memcached kvpi6 redis}; do for n in 1 2 3; do
  c=$(cmd $s $n); kx=""; [ $s = memcached ] && kx="-m 1"
  echo "## ${s}_${n}c  $(date +%T)  $(vcgencmd measure_temp)  : $c"
  eval "KVL_EXTRA='$kx' SCPU=${CPUS[$n]} CCPU=${CLI[$n]} CT=${CT[$n]} ./kvbench.sh p13_${s}_${n}c $c" 2>&1 | tail -4
done; done
sudo iptables -t raw -D PREROUTING -i lo -j NOTRACK; sudo iptables -t raw -D OUTPUT -o lo -j NOTRACK
sudo /usr/sbin/sysctl -q -w net.core.skb_defer_max=$old_defer
echo "## matrix done $(date +%T) $(vcgencmd measure_temp) $(vcgencmd get_throttled)"
[ -n "$NO_WL" ] || WLTAG=p13wl ./run_workloads.sh memcached kvpi6
