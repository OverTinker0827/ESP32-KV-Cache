# How the two-core ESP32 KV cache works, in plain language

This is the companion to [`HOW_IT_WORKS.md`](HOW_IT_WORKS.md). That document explains the single-core
engine and why, with WiFi running on the ESP32 itself, one loop on core 1 was the best choice. This one
explains the **two-core design**. Here the network is handled **outside** the ESP32, by an ESP8266 that
owns the radio, TCP and the clients. That leaves **both ESP32 cores free to serve the cache.**

Numbers come from measurements on the board. Entries 1–7 are written up in [`results.md`](../results.md).
The bridge measurements (Entry 8) are in `results/entry8_*.jsonl` and are not yet written up in `results.md`.

---

## 1. The one-paragraph version

The data is split into **8 shards** (buckets), and **each core owns 4 of them**: core 0 has the even shards
and core 1 the odd ones. A core only ever reads or writes its own shards, so **there are no locks at all**.
When a request arrives for a key that belongs to the other core, it is handed over through a small
**lock-free ring**. The other core runs it and hands the answer back. On the chip, with no network in the
way, this is the fastest design we found: **1.78–1.81× one core**. That is close to the limit set by the
single memory bus both cores share. Everything else we tried was slower because of the cost of coordinating:
locks, readers-writer locks, seqlocks, a shared worker pool, FreeRTOS queues.

---

## 2. The setup

```
  laptop / clients
        |  WiFi
        v
  +------------------+    SPI, 16 MHz, 32-byte frames      +---------------------------------------+
  |     ESP8266      | <---------------------------------> |                 ESP32                 |
  | radio, TCP/IP,   |   seq number + CRC32, re-send on     |  radio OFF, no lwIP on this chip      |
  | up to 4 clients  |   error, per-connection flow control |  core 0: owner of shards 0,2,4,6      |
  +------------------+                                      |  core 1: SPI loop + owner of 1,3,5,7  |
                                                            +---------------------------------------+
```

- **Wiring:** ESP32 VSPI (MOSI 23, MISO 19, SCK 18, CS 5) to ESP8266 HSPI (D7, D6, D5, D8). The ESP32 is
  the SPI master. Code: [`server_spi.c`](../kvcache/main/server_spi.c) on the ESP32,
  [`esp8266_bridge.ino`](../spilink/esp8266_bridge/esp8266_bridge.ino) on the ESP8266.
- **Build:** [`variants/spibridge.cfg`](../kvcache/variants/spibridge.cfg) turns WiFi off on the ESP32
  (`CONFIG_KV_NO_WIFI`), selects the SPI server, and turns on owner mode (`CONFIG_KV_CORES_OWNER`).
- **Why this matters:** in the WiFi-on-chip build, about 93 % of every request was spent in the TCP/IP stack,
  and that stack runs on core 0. A second cache loop on core 0 just competed with it, which made two loops
  30 % *slower* than one (Entry 5). With networking moved off the chip, core 0 is free, and the two-core
  results measured on the engine alone (Entries 3, 4 and 7) become the ones that matter.

---

## 3. Why two cores do not give 2×

Four facts about the ESP32 decide which two-core tricks pay off:

1. **One operation is tiny.** An optimized GET or SET takes about **2.5 µs, roughly 600 clock cycles**. Any
   coordination between cores has to cost much less than that, or it eats the gain.
2. **Coordination is expensive by comparison.**
   - A lock adds **0.84 µs** per operation (−27 % SET/s).
   - A FreeRTOS queue handoff costs about **6.5 µs**, more than twice the work it carries.
3. **There is no data cache.** On a PC, each core keeps its own copy of recently used memory, and "false
   sharing" (two cores writing neighbouring data) is a big cost. On the ESP32, both cores read and write
   the same SRAM directly, so that problem does not exist. Splitting a shared counter into per-core
   counters gained only 1.9 %.
4. **Both cores share one memory bus.** When both cores work at once, a single operation slows from 3.29 to
   3.66 µs (+11 %) just from waiting for the bus. That is why even a design with no sharing at all reaches
   1.78×, not 2×: **89 % parallel efficiency**.

So the winning design is the one that **coordinates least**: give each core its own data and avoid locks.

---

## 4. The life of a request

Say a client sends `GET sensor:temp:07`:

```
 1. client --WiFi--> ESP8266: the bytes arrive on TCP connection 2
 2. ESP8266 queues them for the ESP32; the ESP32 polls the link continuously
 3. core 1, SPI loop: one exchange = write a 32-byte frame, wait for the status to echo
    its sequence number, read the ESP8266's 32-byte reply frame (up to 24 payload bytes)
       - bad CRC or no answer   -> write the same frame again (the ESP8266 ignores a repeat)
       - bad reply CRC          -> read it again
    payload bytes are appended to connection 2's 4 KB receive buffer
 4. core 1: the RESP parser finds a complete command in the buffer, without copying it
 5. core 1: the command layer sees GET and asks the router
 6. ROUTER: shard = hash(key) mod 8;  owner = shard & 1   (0 = core 0, 1 = core 1)
       owner is core 1 -> run it right here, no lock
       owner is core 0 -> put a request in core 0's ring, wake core 0 (eventfd),
                          and while waiting, serve anything core 0 has forwarded to us
 7. core 0, owner task: wakes, takes the request from its ring, runs the GET on its shard,
    writes the reply straight into connection 2's transmit buffer, marks the request done
 8. core 1 sees "done", moves on to the next command in the buffer
 9. core 1, SPI loop: sends the replies back in 24-byte pieces; the ESP8266 sends them to the client
```

Key points:
- **Only one task talks to the SPI link** (core 1). The owner task on core 0 does nothing but run requests
  for its own shards, plus the expiry sweep for them when idle.
- **The forwarded request lives on the sender's stack.** The ring holds only a pointer to it, so no memory
  is allocated per request.
- **A waiting core keeps working.** While core 1 waits for core 0's answer, it serves its own inbound ring.
  If both cores forward to each other at the same moment, neither gets stuck.
- **Flow control on both sides.** Each frame carries a bit per connection saying "my receive buffer is
  nearly full", and the ESP8266's status says the same in the other direction. Neither side overruns the
  other's buffers.

---

## 5. The pieces

| Piece | What it does | Where |
|---|---|---|
| **8 shards** | The engine's index and memory pages split 8 ways by key hash. Each shard is a complete small store: index, 4 KiB pages, CLOCK eviction. | [`kv_opt.c`](../kvcache/main/kv_opt.c) (`kv_shard_index`) |
| **Owner rule** | `owner = shard & 1`. Fixed, so no shard ever changes hands while the server runs. | [`route.c`](../kvcache/main/route.c) (`owner_of`) |
| **Lock-free ring** (one per core) | 64 slots. Head and tail are 32 bytes apart. One producer (the other core), one consumer (the owner). A memory barrier before publishing, and a `done` flag the sender spins on. This is Lamport's single-producer, single-consumer queue. | `route.c` (`forward`, `drain`) |
| **Wake-up** | An `eventfd` per core, so the owner task can sleep in `select()` instead of spinning when idle. | `route.c`, `owner0_task` in `server_spi.c` |
| **Expiry (TTL) sweep** | Each core sweeps only its own shards: core 1 uses mask `0xAA` (odd shards), core 0 uses `0x55` (even). The sweeps run in parallel and never touch the other core's data. | `server_spi.c` |
| **Statistics** | Per-loop counter blocks, added up only when `INFO` is read. Nothing shared is written per request. | `common.h` |

### Why fixed ownership needs no lock
A shard's data is only ever touched by the task pinned to its owner core. FreeRTOS never runs one task on
two cores at once, so two cores can never modify the same shard at the same moment. The only shared
structure is the ring between the cores, and it is safe without a lock because each ring has exactly one
writer and one reader.

---

## 6. What we tried before choosing this (Phase 1)

Speed-up over one core with no lock, engine only, 1,024 random keys (Entry 3):

| Technique | 90 % GET | 50 % GET | Decision |
|---|---:|---:|---|
| Shared table + FreeRTOS mutex | 0.96× | 1.00× | Rejected: 98.5 % of lock attempts collide |
| Shared table + CAS spinlock | 1.13× | 1.19× | Rejected: one lock, the cores take turns |
| Shared table + readers-writer lock | 1.63× | 1.35× | Rejected: falls off under writes |
| Shared table + seqlock | 1.65× | 1.24× | Rejected: readers retry, p99 doubles to 21.8 µs |
| 2 shards + CAS spinlock | 1.45× | 1.47× | Rejected: a lock per request |
| 2 shards + seqlock | 1.69× | 1.47× | Rejected: weak under writes |
| 2 shards + readers-writer lock | 1.68× | 1.55× | Kept as a fallback |
| **Owner-based, no lock** | **1.78×** | **1.76×** | **Chosen**: fastest, p99 4.1 µs |
| Pipeline, FreeRTOS queue, 1 worker | 0.35× | – | Rejected: 6.5 µs per handoff |
| Pipeline, FreeRTOS queue, 16 per item | 1.41× | – | Rejected |
| **Pipeline, lock-free ring** | **1.53×** | – | **Chosen** as the handoff between cores |

The final re-measurement (Entry 7, 5 runs × 3 s each, 8 shards) gives **owner 1.81× on both mixes**
(543,553 and 536,184 ops/s), with the tightest tail (p99 4.0 µs). That is the same bus ceiling; nothing went
past it.

---

## 7. Uneven load (Phase 2)

Fixed ownership has one weakness. If most requests hit keys on one core, that core does all the work
while the other waits. We measured fixes in the test harness (Entry 4, [`mc_bench.c`](../kvcache/main/mc_bench.c)),
as speed-up over fixed ownership on the same keys:

| Technique | Strong skew (Zipf 1.2) | One hot shard, 90 % GET | Decision |
|---|---:|---:|---|
| **Spill-over**: send to the owner unless its ring is 32 requests longer than the other's; uses readers-writer locks | 1.10× | **1.59×** | Chosen for one hot shard |
| Shard migration every 2,048 requests | 1.18× | 1.06× | Rejected alone: moved shards 28–61 times in 0.4 s |
| **Migration + hysteresis**: two busy epochs in a row, then a cool-down | **1.18×** | 1.05× | Chosen for spread-out skew: 0–2 moves |
| Hot-key replication | 1.17× | 1.53× | Rejected: helps reads only |

**Not in the server yet.** The bridge server uses fixed ownership (`shard & 1`). Spill-over and migration
exist only in the harness. Wiring them into the server is Phase 3 work.

---

## 8. Results over the real link (Entry 8)

All three systems sat behind the same ESP8266 bridge, with load generated from the laptop over WiFi
(4 clients, 60 s, `tools/loadgen.py`):

| | requests/s | p50 latency | p99 latency | errors |
|---|---:|---:|---:|---:|
| microredis (MicroPython) | 23 | 86.5 ms | 133 ms | 2 |
| ours, one loop on core 1 | **214** | 17.6 ms | 42.6 ms | 0 |
| ours, owner-based on two cores | 198 | 19.2 ms | 44.1 ms | 0 |

**What this says:**
- **The link is the bottleneck now, not the cores.** Each exchange moves at most 24 bytes of payload, plus
  polling and the 20 µs gaps between transactions. The cache needs about 3 µs per request, while a request
  takes milliseconds end to end. Both of our builds therefore reach about the same rate, and the second core
  cannot show its 1.8× here. Forwarding adds a small cost (−7 %) that the engine-only tests hide.
- **About 9× microredis end to end, with zero errors.** The engine-only gap (43–127×, Entry 7) is larger
  because microredis is then not waiting on the network.
- **Stress run over the bridge:**
  - 60 s soak with every value checked: 33,507 GETs, 0 wrong, 0 missing.
  - 200 connect/disconnect cycles, all fine.
  - Values from 1 B to 60 KB stored and read back exactly.
  - A 5th and 6th client are refused cleanly while the 4 existing ones keep working.
  - Filling memory stops with Redis's normal out-of-memory error, and the first key is still correct.

**So for two cores to pay off end to end, the link has to get faster first** (bigger frames, DMA, a higher
clock). Until then, the two-core design matters once the link can deliver more than one core can serve.

---

## 9. Costs and limits of this design

- **The largest value is about 1/8 of the memory.** Each shard has its own slice of the memory pages, so a
  value has to fit inside one shard.
- **No streaming for big values in owner mode.** Streaming writes into the engine directly, bypassing the
  router, so it is switched off when routed. Big values use grown buffers instead (up to `RESP_MAX_BULK`).
- **Global commands are not synchronised.** `FLUSHALL` and `INFO` run on the core that receives them and do
  not pause the other core. That's fine for statistics, but a `FLUSHALL` racing with writes on the other
  core may leave those writes in place.
- **Fixed ownership is unbalanced under skew** until the Phase 2 balancer is wired in (section 7).
- **Only one core talks to the link.** Core 1 does all the parsing and SPI work, so its share of the load is
  larger than core 0's even with perfectly even keys.

---

## 10. Where to look in the code

| File | Role in the two-core build |
|---|---|
| [`server_spi.c`](../kvcache/main/server_spi.c) | SPI link protocol, connections, parser loop on core 1; owner task on core 0 |
| [`route.c`](../kvcache/main/route.c) / [`route.h`](../kvcache/main/route.h) | owner rule, lock-free rings, eventfd wake, forwarding |
| [`cmd.c`](../kvcache/main/cmd.c) | GET, SET, DEL, TTL...; calls the router's `r_*` functions in routed builds |
| [`kv_opt.c`](../kvcache/main/kv_opt.c) | the engine: shards, index, slab pages, eviction, expiry |
| [`mc_bench.c`](../kvcache/main/mc_bench.c) | Phase 1 and 2 harness: every design and balancing policy |
| [`spilink/esp8266_bridge/`](../spilink/esp8266_bridge/) | the ESP8266 side: WiFi, TCP, the other half of the link |
| [`tools/run_entry8.sh`](../tools/run_entry8.sh), [`tools/loadgen.py`](../tools/loadgen.py), [`tools/stress.py`](../tools/stress.py) | Entry 8 load and stress runs |

---

## 11. Glossary

- **Shard:** one of 8 slices of the store, chosen by the key's hash.
- **Owner:** the only core allowed to touch a shard.
- **Shared-nothing:** each core works only on its own data and talks to the other by messages, not by
  sharing memory under a lock.
- **Lock-free ring (SPSC):** a fixed-size circular queue with one writer and one reader that needs no lock.
- **eventfd:** a counter that one task can write to wake another that is sleeping in `select()`.
- **Parallel efficiency:** speed-up divided by the number of cores. 1.78× on 2 cores = 89 %.
- **Spill-over / migration / hysteresis:** ways to rebalance when one core gets more than its share (section 7).
- **CRC32:** a checksum on every SPI frame. The ESP32 re-sends or re-reads a frame when the checksum is wrong.
