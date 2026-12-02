#!/usr/bin/env bash
# Entry 8: all three systems behind the same ESP8266 WiFi bridge, load placed from the laptop.
# Flashes each ESP32 build in turn, waits for it, runs tools/loadgen.py. Needs the ESP8266 bridge
# running (spilink/esp8266_bridge) and the builds build/cc_spibridge, build/cc_spibridge_owner.
set -u
cd "$(dirname "$0")/.."
PY=./.venv/Scripts/python.exe
HOST=${HOST:-192.168.1.12}

flash_c() {  # $1 = build dir
  ./.venv/Scripts/esptool.exe --port COM5 erase-flash > /dev/null 2>&1
  (cd "$1" && ../../.venv/Scripts/python.exe -m esptool --chip esp32 -p COM5 -b 230400 --before default_reset \
     --after hard_reset write_flash "@flash_args" > /dev/null 2>&1)
  $PY tools/serial_wait.py COM5 "READY spi-bridge|Guru|panic" 20 | grep -a "READY\|Guru\|panic"
}

for v in "spibridge ours_single" "spibridge_owner ours_owner"; do
  set -- $v
  echo "=== $2"
  flash_c "build/cc_$1"
  sleep 2
  rm -f "results/entry8_load_$2.jsonl"
  $PY tools/loadgen.py --host "$HOST" --label "$2" --out "results/entry8_load_$2.jsonl" 2>&1 | grep -v '^\s*$'
done

echo "=== microredis"
./.venv/Scripts/esptool.exe --port COM5 erase-flash > /dev/null 2>&1
./.venv/Scripts/esptool.exe --port COM5 --baud 230400 write-flash 0x1000 firmware/ESP32_GENERIC-v1.29.0.bin > /dev/null 2>&1
sleep 3
(cd build/microredis_mpy && ../../.venv/Scripts/mpremote.exe connect COM5 cp -r microredis : > /dev/null 2>&1)
./.venv/Scripts/mpremote.exe connect COM5 mip install bisect + cp micropython/mr_spi_bridge.py :main.py > /dev/null 2>&1
$PY -c "
import serial,time
e=serial.Serial(); e.port='COM5'; e.baudrate=115200; e.timeout=0.3; e.dtr=False; e.rts=True; e.open(); time.sleep(0.2); e.rts=False
t=time.time(); b=b''
while time.time()-t<25 and b'MRSPI READY' not in b: b+=e.read(512)
print([l for l in b.decode('ascii','replace').splitlines() if 'MRSPI' in l]); e.close()"
rm -f results/entry8_load_microredis.jsonl
$PY tools/loadgen.py --host "$HOST" --label microredis --no-pipeline --keys 32 --out results/entry8_load_microredis.jsonl 2>&1 | grep -v '^\s*$'
echo "ENTRY8 RUNS DONE"
