#!/bin/bash
# Check that a 100k x 1 KiB load over Ethernet really lands in the server (RSS and server-side memory).
PI=169.254.194.68; S=${1:-redis}
CTL="ssh -n -o BatchMode=yes deadname@$PI ~/kvpi/eth_ctl.sh"
$CTL stop >/dev/null; $CTL start $S 4
echo "rss after start:   $($CTL rss) KiB"
~/kv/kvload -h $PI -p 7777 -t 1 -c 1 -D 1 -W 0 -r 100000 -L 100000 -d 32 >/dev/null
echo "rss after 32 B:    $($CTL rss) KiB"
~/kv/kvload -h $PI -p 7777 -t 1 -c 1 -D 1 -W 0 -r 100000 -L 100000 -d 1024 >/dev/null
echo "rss after 1 KiB:   $($CTL rss) KiB"
ssh -n deadname@$PI 'redis-cli -p 7777 dbsize; redis-cli -p 7777 strlen key:000000000123; redis-cli -p 7777 info memory | grep -E "used_memory:|used_memory_rss:"'
$CTL stop >/dev/null
