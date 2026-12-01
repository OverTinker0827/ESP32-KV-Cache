#!/bin/bash
# Ethernet benchmark driver (Entry P11). Runs in WSL2 on the laptop; the server runs on the Pi on all
# 4 cores (or $NCORES), the client (kvload) here, over the direct gigabit cable.
# usage: [WLF=regex] [NCORES=4] [FIRST=0] [REPS=3] eth_bench.sh <tag> <server> [<server> ...]
# servers: kvpi6 kvpi7 redis valkey dragonfly keydb garnet   (eth_ctl.sh on the Pi starts them)
PI=${PI:-169.254.194.68}; TAG=$1; shift
NC=${NCORES:-4}; REPS=${REPS:-3}; DUR=${DUR:-4}; T=${T:-12}
CTL="ssh -n -o BatchMode=yes deadname@$PI ~/kvpi/eth_ctl.sh"
KV=~/kv/kvload
mkdir -p ~/kv/results
gcc -O2 -march=native -pthread -Wall /mnt/c/Users/preet/Desktop/pagp/rpi/bench/kvload.c -o $KV -lm || exit 1
# name keyspace value_bytes get_fraction zipf pipeline conns_per_thread threads
WL="get_P1 100000 32 1.0 0 1 25 $T
set_P1 100000 32 0.0 0 1 25 $T
mix90_P1 100000 32 0.9 0 1 25 $T
get_P16 100000 32 1.0 0 16 8 $T
set_P16 100000 32 0.0 0 16 8 $T
mix90_P16 100000 32 0.9 0 16 8 $T
zipf90_P16 100000 32 0.9 0.99 16 8 $T
val1k_P1 100000 1024 0.9 0 1 25 $T
conn1000_P1 100000 32 0.9 0 1 100 10"
for s in "$@"; do
  $CTL stop >/dev/null
  echo "## $TAG $s $($CTL start $s $NC ${FIRST:-0}) $(date +%T) $($CTL temp)"
  $KV -h $PI -p 7777 -t 1 -c 1 -D 1 -W 0 -r 100000 -L 100000 -d 32 >/dev/null
  loaded_vs=32
  echo "$WL" | grep -E "${WLF:-.}" | while read name ks vs gf zf P cpt th; do
    if [ $vs != $loaded_vs ]; then $KV -h $PI -p 7777 -t 1 -c 1 -D 1 -W 0 -r $ks -L $ks -d $vs >/dev/null; loaded_vs=$vs; fi
    OUT=~/kv/results/eth_${TAG}_${s}_${name}.csv
    echo "tag,server,workload,rep,ops,p50_us,p99_us,p999_us,client_cpu_pct,errors,server_cpu_pct,server_us_per_req" > $OUT
    for R in $(seq $REPS); do
      c0=$($CTL cpu); t0=$(date +%s.%N)
      line=$($KV -h $PI -p 7777 -t $th -c $cpt -P $P -g $gf -z $zf -r $ks -d $vs -D $DUR -W 1)
      t1=$(date +%s.%N); c1=$($CTL cpu)
      echo "$line" | awk -F, -v tg=$TAG -v s=$s -v w=$name -v r=$R -v c0=$c0 -v c1=$c1 -v t0=$t0 -v t1=$t1 \
        '{u=(c1-c0)/100/(t1-t0)*100; printf "%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%.0f,%.2f\n",tg,s,w,r,$1,$2,$3,$4,$5,$6,u,(u/100)/($1>0?$1:1)*1e6}' >> $OUT
    done
    python3 - "$OUT" <<'PY'
import csv,sys,statistics as st
v=list(csv.DictReader(open(sys.argv[1])))
m=lambda f: st.median(float(x[f]) for x in v)
sp=max(float(x['ops']) for x in v)/max(min(float(x['ops']) for x in v),1)-1
print(f"   {v[0]['server']:10s} {v[0]['workload']:12s} {m('ops'):>10.0f} ops/s (spread {sp*100:4.1f}%)  p50 {m('p50_us'):7.1f} p99 {m('p99_us'):8.1f} us  srv {m('server_cpu_pct'):3.0f}% {m('server_us_per_req'):5.2f} us/req  cli {m('client_cpu_pct'):4.0f}%  err {int(m('errors'))}")
PY
  done
  echo "   $s rss $($CTL rss) KiB"
  $CTL stop >/dev/null
done
echo "## done $(date +%T) $($CTL temp)"
