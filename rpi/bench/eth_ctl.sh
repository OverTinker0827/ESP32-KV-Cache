#!/bin/bash
# Pi-side control for the Ethernet benchmarks (Entry P11). The client (kvload) runs on the laptop.
#   eth_ctl.sh os_on [rps_mask] [rfs]   loopback+eth0 conntrack bypass, skb_defer_max=0, RPS mask (+RFS)
#   eth_ctl.sh os_off             undo all of it
#   eth_ctl.sh start <server> [ncores] [first_cpu]   start on n cpus from first_cpu, matching thread count
#   eth_ctl.sh cpu                server user+sys ticks (listening process on :7777)
#   eth_ctl.sh rss                server RSS KiB
#   eth_ctl.sh stop               stop whatever listens on :7777
#   eth_ctl.sh temp               temperature + throttling
cd ~/kvpi
S=~/kvpi/src
srv_pid() { ss -ltnpH "sport = :7777" | grep -o "pid=[0-9]*" | head -1 | cut -d= -f2; }
case $1 in
os_on)
  echo ondemand | sudo tee /sys/devices/system/cpu/cpufreq/policy0/scaling_governor >/dev/null
  cat /proc/sys/net/core/skb_defer_max > /tmp/eth_old_defer
  cat /sys/class/net/eth0/queues/rx-0/rps_cpus > /tmp/eth_old_rps
  for i in lo eth0; do
    sudo iptables -t raw -I PREROUTING -i $i -j NOTRACK
    sudo iptables -t raw -I OUTPUT -o $i -j NOTRACK
  done
  sudo /usr/sbin/sysctl -q -w net.core.skb_defer_max=0
  echo ${2:-0} | sudo tee /sys/class/net/eth0/queues/rx-0/rps_cpus >/dev/null
  cat /proc/sys/net/core/rps_sock_flow_entries > /tmp/eth_old_rfs
  if [ "$3" = rfs ]; then   # receive flow steering: process a flow's packets on the CPU of its consumer
    sudo /usr/sbin/sysctl -q -w net.core.rps_sock_flow_entries=32768
    echo 32768 | sudo tee /sys/class/net/eth0/queues/rx-0/rps_flow_cnt >/dev/null
  fi
  sudo ethtool --set-eee eth0 eee off 2>/dev/null
  echo "os_on: notrack=$(sudo iptables -t raw -S | grep -c NOTRACK) skb_defer_max=$(cat /proc/sys/net/core/skb_defer_max) rps=$(cat /sys/class/net/eth0/queues/rx-0/rps_cpus) eee=$(sudo ethtool --show-eee eth0 | grep -o 'disabled\|enabled' | head -1)"
  ;;
os_off)
  for i in lo eth0; do
    sudo iptables -t raw -D PREROUTING -i $i -j NOTRACK 2>/dev/null
    sudo iptables -t raw -D OUTPUT -o $i -j NOTRACK 2>/dev/null
  done
  sudo /usr/sbin/sysctl -q -w net.core.skb_defer_max=$(cat /tmp/eth_old_defer 2>/dev/null || echo 64)
  cat /tmp/eth_old_rps 2>/dev/null | sudo tee /sys/class/net/eth0/queues/rx-0/rps_cpus >/dev/null
  sudo /usr/sbin/sysctl -q -w net.core.rps_sock_flow_entries=$(cat /tmp/eth_old_rfs 2>/dev/null || echo 0)
  echo 0 | sudo tee /sys/class/net/eth0/queues/rx-0/rps_flow_cnt >/dev/null
  echo "os_off: notrack=$(sudo iptables -t raw -S | grep -c NOTRACK) skb_defer_max=$(cat /proc/sys/net/core/skb_defer_max) rps=$(cat /sys/class/net/eth0/queues/rx-0/rps_cpus)"
  ;;
start)
  n=${3:-4}; first=${4:-0}  # n cores starting at cpu <first> (first=1: leave cpu0 to the NIC)
  cpus=$(seq -s, $first $((first+n-1))); range="$first-$((first+n-1))"
  case $2 in
    kvpi6)     cmd="./kvpi/build/v6/kvpi-server-uring -p 7777 -c $cpus" ;;
    kvpi6nic)  cmd="./kvpi/build/v6/kvpi-server-uring -p 7777 -c 1,2,3"; range="1-3" ;;   # cpu0 left to the NIC (single rx queue, all softirq on cpu0)
    kvpi7)     cmd="./kvpi/build/v7/kvpi-server-uring -p 7777 -c $cpus" ;;
    redis)     cmd="$S/redis-8.12.0/src/redis-server --port 7777 --save '' --appendonly no --protected-mode no --io-threads $n --maxclients 10000" ;;
    valkey)    cmd="$S/valkey-9.2.1/src/valkey-server --port 7777 --save '' --appendonly no --protected-mode no --io-threads $n --maxclients 10000" ;;
    dragonfly) cmd="$S/df/dragonfly-aarch64 --port 7777 --proactor_threads=$n --dbfilename= --logtostderr --maxclients=10000" ;;
    keydb)     cmd="$S/keydb/src/keydb-server --port 7777 --save '' --appendonly no --protected-mode no --server-threads $n --maxclients 10000" ;;
    garnet)    cmd="env DOTNET_ROOT=$HOME/.dotnet $S/garnet/net10.0/GarnetServer --port 7777 --bind 0.0.0.0" ;;
    *) echo "unknown server $2"; exit 1 ;;
  esac
  ulimit -n 65536
  eval "setsid taskset -c $range $cmd" >/tmp/eth_srv.log 2>&1 < /dev/null &
  for i in $(seq 150); do redis-cli -p 7777 ping 2>/dev/null | grep -q PONG && break; sleep 0.2; done
  sleep 1
  echo "started $2 on cpus $range pid $(srv_pid)"
  ;;
cpu) awk '{print $14+$15}' /proc/$(srv_pid)/stat ;;
rss) ps -o rss= -p $(srv_pid) | tr -d ' ' ;;
stop)
  p=$(srv_pid); [ -n "$p" ] && kill $p; sleep 1; p=$(srv_pid); [ -n "$p" ] && kill -9 $p
  while redis-cli -p 7777 ping >/dev/null 2>&1; do sleep 0.2; done
  echo stopped
  ;;
temp) echo "$(vcgencmd measure_temp) $(vcgencmd get_throttled)" ;;
hog_on)   # hog_on <cpu list, e.g. 0,1> [-c]: one background-load process (bench/hog.c) pinned to each cpu; -c = CPU only
  [ -x ~/kvpi/hog ] && [ ~/kvpi/hog -nt ~/kvpi/bench/hog.c ] || gcc -O2 -o ~/kvpi/hog ~/kvpi/bench/hog.c
  for c in $(echo "$2" | tr , ' '); do setsid taskset -c $c ~/kvpi/hog $3 >/dev/null 2>&1 < /dev/null & done
  sleep 0.5
  echo "hogs on cpus $2: $(pgrep -xc hog)"
  ;;
hog_off)
  pkill -x hog; sleep 0.3
  echo "hogs left: $(pgrep -xc hog)"
  ;;
load) top -bn1 | head -3 | tail -1 ;;
esac
