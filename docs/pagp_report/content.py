# Report content as a list of blocks, shared by the DOCX and PDF builders.
# Block kinds:
#   ("chapter", n, title)        chapter divider page + chapter heading
#   ("h2", "1.1", title)         numbered section
#   ("h3", title)                unnumbered sub-heading
#   ("p", text)                  paragraph; **bold** allowed
#   ("ul", [items])              bullet list; **bold** allowed
#   ("ol", [items])              numbered list
#   ("table", "Table x.y", caption, header, rows, widths or None)
#   ("fig", file, "Fig x.y", caption, width_inches)
#   ("eq", text)                 centred formula line
#   ("pagebreak",)
# All numbers come from rpi/results.md (entries P1 to P11).

TITLE = "kvpi: A Multi-Core Key-Value Cache Optimised for the Raspberry Pi 5"
SHORT_TITLE = "Multi-Core Key-Value Cache on Raspberry Pi 5"
COURSE = "PARALLEL ARCHITECTURE AND GPU PROGRAMMING (CS372IA)"
COURSE_SHORT = "Parallel Architecture and GPU Programming (CS372IA)"
YEAR = "2026-2027"
STUDENTS = [("Preetham Chandra B Yadagere", "1RV23CS182"), ("Rutvik Hegde", "1RV23CS204"),
            ("Saathwika", "1RV23CS207")]
FACULTY = [("[Faculty Name 1]", "[Designation]"), ("[Faculty Name 2]", "[Designation]")]
HOD = "Dr. Shanta Rangaswamy"
PRINCIPAL = "Dr. K. N. Subramanya"
DATE = "01-12-2026"

ABSTRACT = [
    "In-memory key-value caches such as Redis sit on the critical path of most web services, yet the most widely used ones execute every command on a single thread. On a small multi-core ARM board this leaves most of the processor idle. This project designs, implements and measures kvpi, a Redis-protocol-compatible key-value cache written in C and optimised specifically for the Raspberry Pi 5 (Broadcom BCM2712, four Cortex-A76 cores, 2 MiB shared L3 cache, LPDDR4X memory).",
    "The work is driven by measurement. A hardware probe written for the project shows that moving one cache line between two cores costs about 145 ns, that a contended atomic counter collapses from 184 M to 36 M operations per second as soon as a second core joins, and that a DRAM access costs about 70 times an L1 hit. These numbers dictate the design: one pinned worker per core with its own SO_REUSEPORT listener and io_uring ring, so a connection never leaves its core; a shared store split into 64 stripes protected by sequence locks, so that reads never write a shared cache line; batched software prefetch that overlaps the DRAM misses of a whole pipelined batch (memory-level parallelism, the same latency-hiding principle a GPU uses); a hardware CRC32C hash; quiescent-state-based memory reclamation; and zero-copy replies for large values. Each optimisation was added on its own and measured before and after; options that did not help on this chip, such as busy-polling, SQPOLL kernel polling threads, receive packet steering and pinning a worker to the network interrupt core, were measured and rejected.",
    "Against the strongest open-source servers (Redis 8.12, Valkey 9.2.1, Dragonfly 2.1, KeyDB 6.3.4 and Microsoft Garnet 2.2.14), all given the same cores and the same operating-system settings, kvpi scales 2.10 times from one to two cores where Redis and Valkey scale about 1.08 times, uses 4.8 µs of CPU per request against 6.7 µs to 24 µs for the others, and leads in 13 of 14 workloads by 1.65 to 2.98 times. Over a real gigabit Ethernet link with all four cores available, kvpi on three cores delivers 1.98 M pipelined GETs per second against 1.02 M for Redis and 1.09 M for Valkey on four, and matches them at the network's packet-rate ceiling while using about half the CPU per request.",
]

ACK = [
    "We are indebted to our faculty, [Faculty Name 1], [Designation], Dept. of CSE, and [Faculty Name 2], [Designation], Dept. of CSE, for their wholehearted support, suggestions and invaluable advice throughout our project work and for helping in the preparation of this report.",
    f"Our sincere thanks to {HOD}, Professor and Head, Department of Computer Science and Engineering, RVCE, for her support and encouragement.",
    f"We express sincere gratitude to our beloved Principal, {PRINCIPAL}, for his appreciation towards this project work.",
    "We thank all the teaching staff and technical staff of the Computer Science and Engineering department, RVCE, for their help.",
    "Lastly, we take this opportunity to thank our family members and friends who provided all the backup support throughout the project work.",
]

B = []
add = B.append

# ---------------------------------------------------------------- Chapter 1
add(("chapter", 1, "Introduction"))
add(("p", "An in-memory key-value cache stores small pieces of data (session tokens, rendered page fragments, counters, rate-limit buckets) in RAM so that applications can read them in microseconds instead of querying a database. Redis is the best-known example and its text protocol, RESP, has become a de facto standard: Valkey, Dragonfly, KeyDB and Microsoft Garnet all speak it, and every major language has a client for it."))
add(("p", "Redis was designed around a single thread that runs every command. This keeps the implementation simple and avoids locks, but it means that on a machine with several cores only one of them does the actual work. Newer servers try to use more cores in different ways: Redis and Valkey hand socket reading and writing to helper I/O threads while one main thread still runs the commands; Dragonfly partitions the data so that each thread owns a shard and forwards requests for keys it does not own; KeyDB runs several threads over one dataset behind a global lock; Garnet uses a latch-free shared hash index. Each choice is a different answer to the central question of parallel architecture: who is allowed to touch which data, and what does it cost when two cores touch the same data?"))
add(("p", "The answer depends on the hardware. This project targets the Raspberry Pi 5, a low-cost single-board computer built around the Broadcom BCM2712: four out-of-order ARM Cortex-A76 cores at up to 2.4 GHz, a private 64 KiB L1 data cache and 512 KiB L2 cache per core, a 2 MiB L3 cache shared by all four, and 8 GB of LPDDR4X memory. It is a small shared-memory multiprocessor of exactly the kind studied in a parallel architecture course, and it is increasingly used for edge caching, home servers and embedded gateways where a key-value store is a natural component."))
add(("p", "The project builds kvpi, a Redis-compatible cache written from scratch in C, and optimises it step by step for this specific processor. Every design decision is justified by a measurement of the hardware, every optimisation is measured on its own, and the result is compared fairly against the five strongest existing servers on the same board."))

add(("h2", "1.1", "State of Art Developments"))
add(("p", "**Single-threaded event loops.** Redis [1] serves all clients from one thread using an epoll event loop. Since version 6 it can offload socket I/O and protocol parsing to io-threads, but commands still execute on the main thread, so throughput is limited by one core. Valkey [2], the community fork of Redis, reworked the io-threads in version 8 to run asynchronously and added batched dictionary lookups with memory prefetching, which improves pipelined throughput."))
add(("p", "**Shared-nothing designs.** Dragonfly [3] gives each thread its own shard and uses fibers and io_uring. A request for a key owned by another thread is forwarded to that thread with message passing, and multi-key operations use a transactional framework (VLL). Seastar-based systems such as ScyllaDB follow the same thread-per-core philosophy. The design avoids locks entirely but pays for a cross-thread hop on most requests."))
add(("p", "**Shared-data designs.** KeyDB [4] lets several threads serve one dataset behind a global spinlock. Microsoft Garnet [5] is built on Tsavorite, a descendant of FASTER [6], with a latch-free shared hash index protected by epoch-based reclamation. MICA [7] and CPHash [8] showed in research that partitioning plus batching, and careful attention to cache-line ownership, are what make key-value stores scale on multi-core CPUs."))
add(("p", "**Synchronisation and reclamation.** Sequence locks (seqlocks), used in the Linux kernel for timekeeping, let readers proceed without writing any shared memory and retry if a writer interfered [9]. Read-copy-update and quiescent-state-based reclamation (QSBR) [10] let readers access memory that writers may free, by delaying the free until every reader has passed a quiescent point."))
add(("p", "**Kernel I/O interfaces.** io_uring [11], added to Linux in 5.1, replaces one system call per socket operation with two shared ring buffers between user space and the kernel. Features such as multishot receive and provided buffer rings let a single submission produce many completions, which reduces the per-request kernel cost that dominates small-request servers."))
add(("p", "**Memory-level parallelism.** Out-of-order cores can keep several cache misses outstanding at once. Batching independent lookups and issuing software prefetches for all of them before using any, an approach popularised by MICA and adopted by Valkey 8, turns a chain of dependent DRAM misses into overlapping ones. This is the CPU counterpart of how a GPU hides memory latency by switching between many warps."))

add(("h2", "1.2", "Motivation"))
add(("p", "The first measurements on the Pi 5 (Entry P1 of the project log) showed Redis 8 serving about 150,000 unpipelined GET requests per second on one core and about 800,000 pipelined. Giving Valkey two io-threads used two cores but gained only 8 to 22 percent. Most of the board was idle while the server was saturated, which is precisely the problem that parallel architecture addresses."))
add(("p", "At the same time, the measured characteristics of this chip are very different from those of a large server, for which most existing designs were tuned. On the Cortex-A76, a cache line that bounces between two cores costs about 145 ns, and shared atomic counters stop scaling at two threads. A design that is right for one machine can be wrong for another; the motivation was to derive the right design for this chip from measurements rather than to copy an existing server."))
add(("p", "Finally, the Raspberry Pi 5 is a realistic deployment target. It is used as an edge cache, as a home-lab server and in classrooms. A server that gets two to three times more work out of the same four cores, or the same work with half the CPU and power, is directly useful."))

add(("h2", "1.3", "Problem Statement"))
add(("p", "Design and implement a Redis-compatible in-memory key-value cache for the Raspberry Pi 5 that uses all four Cortex-A76 cores efficiently, and demonstrate, under identical hardware and operating-system conditions, that it outperforms the strongest existing servers in throughput and CPU efficiency."))
add(("p", "The problem has three parts that map onto the levels of parallelism in a modern processor:"))
add(("ul", [
    "**Thread-level parallelism:** several cores must serve requests at the same time without paying the high cost of cache-line transfers, contended atomics and cross-thread handoffs on every request.",
    "**Memory-level and instruction-level parallelism inside a core:** when the dataset is larger than the 2 MiB L3 cache, each lookup costs two dependent DRAM misses of about 115 ns; the server must overlap these misses and keep its own code short.",
    "**Parallelism between user code and the kernel:** about three quarters of the CPU time of an unpipelined request is spent in the Linux network stack, so the number of kernel crossings per request and the placement of interrupt work across cores matter as much as the data structure.",
]))
add(("p", "The server must also remain correct: every reply must match what Redis would return for the same command stream, and concurrent readers and writers must never observe a torn value."))

add(("h2", "1.4", "Objectives"))
add(("ul", [
    "**Characterisation objective:** measure the parallel-architecture properties of the BCM2712 that determine the design: cache latencies, core-to-core transfer cost, atomic scalability, hash cost and memory bandwidth.",
    "**Baseline objective:** build and benchmark the newest versions of Redis, Valkey, Dragonfly, KeyDB and Garnet on the Pi 5 at 1, 2, 3 and 4 server cores, each at its best thread setting.",
    "**Architecture objective:** design a multi-core server in which a request never moves between cores and a read never writes shared memory, and show near-linear scaling from one to two cores.",
    "**Optimisation objective:** add optimisations one at a time at the thread, memory, instruction and kernel levels, measure each in isolation, keep the ones that help and document the ones that do not.",
    "**Feature objective:** support enough of Redis (51 command kinds, expiry, LRU eviction, lists, hashes, sets and sorted sets) that the comparison is fair, and verify every reply against Redis with a differential test.",
    "**Evaluation objective:** compare against all baselines on 14 workloads (mixed, skewed, large values, TTL, 1000 connections, 10 M keys) and over real gigabit Ethernet with all four cores, reporting throughput, CPU per request, latency and memory.",
]))

add(("h2", "1.5", "Scope"))
add(("p", "The project covers a single-node, in-memory cache on one Raspberry Pi 5 running Linux. The scope includes the server, its storage engine, a purpose-built load generator, a hardware probe, the benchmark harness, correctness tests and a full comparison with five existing servers. Measurements are taken over the loopback interface (with the client on the same board, using a fixed split of cores) and over a direct gigabit Ethernet link to an x86 laptop acting as the client."))
add(("p", "The scope excludes persistence to disk, replication, Lua scripting and clustering across several boards; these are listed as future work. The VideoCore VII GPU on the board was considered as a possible accelerator and deliberately not used, for reasons given in Chapter 2."))

add(("h2", "1.6", "Methodology"))
add(("p", "The work followed a measure, change one thing, measure again cycle, with every result recorded in a dated, append-only log (rpi/results.md, entries P1 to P12)."))
add(("ol", [
    "**Probe the hardware.** A C microbenchmark (hw_probe.c) measured pointer-chasing latency at every cache level, core-to-core cache-line round trips, atomic throughput with 1 to 4 threads, hash cost and memcpy bandwidth.",
    "**Measure the baselines** under stock settings, then build the newest versions of each server from source.",
    "**Build a first version and profile it.** The first storage engine (kvpi v0) was written with a single-threaded epoll server, and profiled with perf to find where a request's time goes.",
    "**Add parallelism and optimisations one at a time** (versions v1 to v6), each frozen in the repository so that earlier numbers remain reproducible. Each change was compared with its predecessor in the same benchmark run.",
    "**Apply operating-system settings to everyone.** Any kernel or network setting found to help kvpi was also applied to every baseline and the baselines were re-measured, so that only design changes are credited to kvpi.",
    "**Report fairly.** Each number is the median of 3 runs (6 over Ethernet). Server CPU per request is reported alongside throughput, because it stays fair when the client, not the server, is the limit. Every run checked the board's throttling flag; no run throttled.",
    "**Verify correctness** after every change with a model-based engine test, a multi-process stress test that checksums every value, and a differential test that sends the same random command stream to Redis and kvpi and compares every reply.",
]))

# ---------------------------------------------------------------- Chapter 2
add(("chapter", 2, "Overview of Parallel Architecture and GPU Programming Components in the Problem Domain"))
add(("h2", "2.1", "Introduction"))
add(("p", "A key-value server is a throughput machine: it processes millions of small, independent requests. Independent requests are an ideal source of parallelism, yet most servers fail to exploit it because the requests share one dataset and one network stack. This chapter describes the parallel-architecture concepts that determine how well a server can use the Raspberry Pi 5: the organisation of the processor, its memory hierarchy, cache coherence, synchronisation primitives and their cost, the laws that bound speedup, data-level parallelism, and the role of the GPU."))

add(("h2", "2.2", "Relevant Technical and Mathematical Details"))
add(("h3", "2.2.1 The BCM2712 as a shared-memory multiprocessor"))
add(("p", "In Flynn's taxonomy the BCM2712 is a MIMD machine: four independent cores each run their own instruction stream on their own data. It is a uniform-memory-access (UMA) shared-memory multiprocessor: all four cores see one physical address space and reach DRAM through the same controller. (The Raspberry Pi kernel boots with numa=fake=8 to interleave memory across SDRAM banks, but every fake node maps to the same four CPUs, so there is no real NUMA.) Each core is an out-of-order superscalar ARMv8.2 design without simultaneous multithreading, so the four cores are four hardware threads. Table 2.1 lists the properties that matter for this project, measured on the board."))
add(("table", "Table 2.1", "Measured properties of the Raspberry Pi 5 (hw_probe.c, performance governor)",
     ["Property", "Measured value", "Consequence for a key-value server"],
     [["Cores", "4x Cortex-A76 r4p1, 1.5 to 2.4 GHz, out-of-order, no SMT", "4 real threads of execution"],
      ["L1 data cache", "64 KiB per core, 1.67 ns", "Hot code and the request batch fit here"],
      ["L2 cache", "512 KiB private per core, 4.8 ns", "A core's working set of index slots"],
      ["L3 cache", "2 MiB shared, 12.8 to 22.3 ns", "Holds only about 20,000 entries of 100 B"],
      ["DRAM", "8 GB LPDDR4X, 107 to 119 ns", "About 70 times an L1 hit; larger sets are latency-bound"],
      ["Core-to-core line transfer", "143 to 149 ns round trip, same for all pairs", "Every shared write or handoff pays this"],
      ["fetch_add on one shared line", "184.5 M/s (1 thread), 35.7 M/s total (2 to 4 threads)", "Shared atomics do not scale"],
      ["Uncontended CAS", "5.84 ns (LSE atomics)", "A private lock is cheap; a contended one is not"],
      ["Hash of a 16 B key", "FNV-1a 15.0 ns, hardware CRC32C 2.27 ns", "6.6 times cheaper hash available in hardware"],
      ["memcpy bandwidth", "10.24 GB/s (1 core), 8.40 GB/s (4 cores)", "One core can saturate memory"],
      ["Page size", "16 KiB kernel pages", "4 times the TLB reach of 4 KiB pages"]],
     [1.5, 2.5, 2.4]))

add(("h3", "2.2.2 Memory hierarchy and average access time"))
add(("p", "The time of a memory access depends on the level of the hierarchy that holds the data. With hit rates h1, h2 and h3 for the three cache levels, the average memory access time is:"))
add(("eq", "AMAT = t(L1) + m(L1) x [ t(L2) + m(L2) x ( t(L3) + m(L3) x t(DRAM) ) ]"))
add(("p", "where m = 1 - h is the miss rate of each level. With 100,000 keys the entries occupy about 8 MB and the index about 1.6 MB, far larger than the 2 MiB L3 cache, so most lookups go to DRAM. A GET then costs two dependent DRAM accesses (the index slot, then the entry), about 230 ns, regardless of how fast the code is. Figure 2.1 shows the measured latencies on a logarithmic scale."))
add(("fig", "f_memlat.png", "Fig 2.1", "Measured load latency at each level of the memory hierarchy (log scale)", 5.6))

add(("h3", "2.2.3 Cache coherence and the cost of sharing"))
add(("p", "The Cortex-A76 cluster keeps its caches coherent with a MESI-style protocol: a line may be held in many caches while it is only read, but a core that writes it must first obtain exclusive ownership, invalidating every other copy. If another core then reads or writes the line, the line must be transferred back. On the BCM2712 this transfer costs about 145 ns, roughly 350 cycles at 2.4 GHz, and it is the same for every pair of cores."))
add(("p", "Two consequences follow. First, true sharing of a written location (a global counter, a single lock, a shared queue head) serialises all cores on that line: Figure 2.2 shows a shared atomic counter falling from 184.5 M increments per second on one core to 35.7 M in total on two, three or four. Adding cores makes the program slower. Second, false sharing, where two cores write different variables that happen to share one 64-byte line, has the same cost even though the program shares nothing logically. A scalable design therefore keeps written data private to one core and lets cores share only data that is read."))
add(("fig", "f_atomics.png", "Fig 2.2", "Total throughput of fetch_add on one shared cache line as threads are added", 5.6))

add(("h3", "2.2.4 Amdahl's law and where the time goes"))
add(("p", "Amdahl's law bounds the speedup obtainable by improving a fraction f of the work by a factor s:"))
add(("eq", "Speedup = 1 / [ (1 - f) + f / s ]"))
add(("p", "A perf profile of the first single-threaded version showed that 74 percent of the server's CPU time for an unpipelined GET was in the Linux kernel (TCP, system call entry, socket wake-ups, packet buffer management) and only 4.4 percent in the hash-table lookup. If only user code is optimised, f is at most 0.26, so even an infinitely fast engine gives at most 1 / 0.74 = 1.35 times. This is why the project attacks the problem at three levels at once: more cores (thread-level parallelism), fewer kernel crossings per request (io_uring), and a faster engine for pipelined traffic, where many requests share one kernel crossing and f becomes large."))
add(("p", "When the work is spread over N cores, the speedup is bounded by the fraction that cannot be parallelised, here anything that serialises cores, such as a shared lock, a single accept thread, a single command thread or a single network interrupt queue. Redis and Valkey keep a single command thread and are therefore limited to about one core's worth of command execution no matter how many io-threads are added."))

add(("h3", "2.2.5 Little's law and memory-level parallelism"))
add(("p", "Little's law relates the number of requests in flight (L), the throughput (X) and the latency (W):"))
add(("eq", "L = X x W"))
add(("p", "It applies at two scales in this project. At the network scale, 1000 connections each with one outstanding request at 233,000 requests per second give an average latency of 1000 / 233,000 = 4.3 ms; the measured p99 latency was 4.4 ms, so requests were not queueing beyond what the throughput implies. At the memory scale, the throughput of a memory-bound loop is the number of outstanding misses divided by the miss latency. A loop that waits for each lookup's two dependent misses before starting the next has one miss in flight; batching 16 independent lookups and prefetching all of them keeps many misses in flight, so the 115 ns latency is paid roughly once per batch instead of 32 times. This is memory-level parallelism (MLP), and it is the main reason pipelined throughput rises when the engine prefetches."))

add(("h3", "2.2.6 Synchronisation primitives and the ARMv8 memory model"))
add(("p", "ARMv8 has a weakly ordered memory model: loads and stores to different addresses may be observed out of program order by other cores unless ordering instructions are used. C11 atomics map acquire loads to LDAR, release stores to STLR, and read-modify-write operations to the ARMv8.1 Large System Extension (LSE) instructions such as CAS and LDADD, which execute in the cache or interconnect instead of in a load-exclusive/store-exclusive retry loop."))
add(("ul", [
    "**Spinlock with CAS.** A writer acquires a lock word with one CAS (5.8 ns when the line is already local). Its cost grows sharply when the line is contended, as Figure 2.2 showed.",
    "**Sequence lock (seqlock).** The writer makes a sequence number odd before modifying data and even after. A reader reads the sequence number, reads the data, and reads the sequence number again; if it changed or was odd, the reader retries. Readers never write, so any number of cores can read the same line in the shared state with no coherence traffic. Readers must be prepared to see inconsistent data during a retry and must never follow a pointer they have not validated.",
    "**Quiescent-state-based reclamation (QSBR).** Memory that a writer removes may still be read by an optimistic reader on another core. Under QSBR each thread announces a quiescent state at a point where it holds no references (here, once per event-loop pass). Retired memory is freed only after every thread has announced a newer quiescent state, so no reader can still be using it.",
]))

add(("h3", "2.2.7 Data-level parallelism: NEON SIMD"))
add(("p", "Each Cortex-A76 core has the 128-bit Advanced SIMD (NEON) unit, which can compare sixteen bytes or eight 16-bit values in one instruction. The ARMv8 instruction set also includes scalar extensions that act as fixed-function data-parallel units: CRC32C instructions that hash eight bytes per instruction, and AES, SHA and polynomial-multiply instructions. The project uses the CRC32C instructions for hashing, with two independent lanes to use the core's multiple execution pipelines. NEON is not used yet; comparing several index tags at once with NEON is listed as future work."))

add(("h3", "2.2.8 The GPU and why its principles, not its hardware, were used"))
add(("p", "The Raspberry Pi 5 contains a VideoCore VII GPU. It has no CUDA or OpenCL support; general-purpose work can only reach it through Vulkan compute shaders in the Mesa v3dv driver. The project considered it as an accelerator for request processing and decided against it for three reasons:"))
add(("ul", [
    "**The work is latency-bound and tiny.** A request is a 16-byte key and a 32-byte value; the whole lookup takes about 230 ns of DRAM latency. Submitting a batch to a GPU through a driver and waiting for it to finish would take far longer than the request itself.",
    "**The bottleneck is not computation.** 74 percent of the time is in the kernel network stack, which runs on the CPU. A GPU cannot accelerate TCP processing on this board.",
    "**There is no extra memory bandwidth.** The GPU shares the same LPDDR4X memory, and one CPU core already reaches 10.2 GB/s of the board's roughly 10 GB/s. Moving data to the GPU would only add passes over memory.",
]))
add(("p", "Instead the project applies the central GPU programming principles on the CPU. A GPU hides memory latency by keeping many independent threads (warps) in flight and switching between them while their loads are outstanding; kvpi's batched prefetch does the same with the independent requests of a pipelined batch. A GPU amortises the fixed cost of a kernel launch over thousands of threads; kvpi amortises the fixed cost of a kernel crossing over every request that arrived in one io_uring completion. A GPU processes a batch stage by stage (all threads load, then all compute); kvpi parses all commands, then hashes all keys, then prefetches all slots, then executes. And a GPU kernel avoids synchronisation between thread blocks; kvpi avoids any communication between cores on the read path. Table 2.2 summarises the correspondence."))
add(("table", "Table 2.2", "GPU programming principles and their CPU counterparts in kvpi",
     ["GPU principle", "kvpi counterpart"],
     [["Latency hiding with many warps in flight", "Batched software prefetch: up to 64 lookups' DRAM misses overlap"],
      ["Amortise kernel-launch overhead over a large grid", "One io_uring submit-and-wait per loop pass serves every ready connection"],
      ["Stage-wise processing of a batch (SIMT)", "Parse all, hash all, prefetch slots, prefetch entries, then execute"],
      ["No synchronisation between thread blocks", "Readers write no shared line; connections never move between cores"],
      ["Coalesced memory access", "Key and value stored inline in one slab chunk, read in one or two lines"],
      ["Occupancy versus resources trade-off", "Core budget: how many cores for workers, client and network interrupts"]],
     [3.0, 3.4]))

add(("h3", "2.2.9 Parallelism between user space and the kernel: io_uring"))
add(("p", "A traditional server calls epoll_wait, then read and write once per socket per event, each a system call with its own entry and exit cost. io_uring replaces these with two ring buffers shared by the process and the kernel: the submission queue (SQ), into which the program writes requests, and the completion queue (CQ), from which it reads results. These are single-producer, single-consumer queues, the same structure used for message passing between cores. One io_uring_enter call can submit hundreds of operations and wait for completions. Multishot receive lets one submitted receive produce a completion for every packet that arrives, using buffers taken from a ring that the program refills, so a busy connection needs no new submission per request."))

add(("h2", "2.3", "Summary"))
add(("p", "The Raspberry Pi 5 is a four-core UMA shared-memory multiprocessor on which sharing written data is very expensive (145 ns per line transfer, atomics that stop scaling at two threads), DRAM is 70 times slower than L1, and the kernel network stack accounts for three quarters of an unpipelined request. These measurements lead directly to the design principles used in the rest of the report: keep each request on one core, never write shared memory on the read path, overlap memory misses through batching and prefetch, use hardware instructions for hashing, cut kernel crossings with io_uring, and place interrupt work deliberately. The GPU was rejected as hardware but its latency-hiding and batching principles were applied on the CPU."))

# ---------------------------------------------------------------- Chapter 3
add(("chapter", 3, "Requirement Specifications of the Work"))
add(("p", "This chapter lists what the system must do (functional requirements), how well it must do it (non-functional requirements), and the hardware and software it requires."))
add(("h2", "3.1", "Functional Requirements"))
add(("ul", [
    "**FR1, protocol:** accept TCP connections and speak RESP2, the Redis serialization protocol, including pipelined requests (many commands in one read) and inline commands, so that redis-cli, redis-benchmark, memtier_benchmark and standard client libraries work unchanged.",
    "**FR2, string commands:** GET, SET with NX, XX, EX, PX, EXAT, PXAT, KEEPTTL and GET options, SETNX, SETEX, PSETEX, GETSET, GETDEL, MGET, MSET, INCR, DECR, INCRBY, DECRBY, APPEND, STRLEN, DEL, UNLINK, EXISTS and TYPE.",
    "**FR3, expiry:** EXPIRE, PEXPIRE, EXPIREAT, PEXPIREAT, TTL, PTTL and PERSIST, with expired keys invisible immediately (lazy expiry) and reclaimed in the background (active sweep).",
    "**FR4, memory limit:** an optional maximum memory with either noeviction (refuse writes, the Redis default) or approximate allkeys-LRU eviction.",
    "**FR5, data types:** lists (LPUSH, RPUSH, LPOP, RPOP, LLEN, LINDEX, LRANGE), hashes (HSET, HMSET, HGET, HMGET, HDEL, HLEN, HEXISTS, HGETALL), sets (SADD, SREM, SISMEMBER, SCARD, SMEMBERS, SPOP) and sorted sets (ZADD, ZINCRBY, ZSCORE, ZREM, ZCARD, ZRANGE with WITHSCORES, ZPOPMIN).",
    "**FR6, administration:** PING, ECHO, DBSIZE, FLUSHALL, FLUSHDB, INFO, SELECT and QUIT.",
    "**FR7, Redis-identical replies:** for any sequence of the above commands, every reply, including error replies such as WRONGTYPE, must be byte-identical to Redis 8.12.",
    "**FR8, concurrency:** any number of clients on any number of worker cores may read and write the same keys at the same time; a reader must always see a complete value that some writer stored.",
    "**FR9, configuration:** command-line options for the list of CPUs (one pinned worker per CPU), the port, the number of stripes, the memory limit and the eviction policy.",
]))
add(("h2", "3.2", "Non-Functional Requirements"))
add(("ul", [
    "**NFR1, throughput:** exceed the best existing server in requests per second at every core budget (1, 2, 3 and 4 cores) wherever the server, not the client or the network, is the limit.",
    "**NFR2, CPU efficiency:** use less server CPU time per request than every baseline, so that the advantage holds even when the client or the network is the limit.",
    "**NFR3, scalability:** throughput must grow close to linearly with the number of server cores while the server, not the client, is the limit.",
    "**NFR4, latency:** p99 latency no worse than the baselines at the same load; latency at high connection counts should follow Little's law rather than queueing behind a single thread.",
    "**NFR5, memory:** bytes per key comparable to or better than Redis and Valkey for small values; memory freed by deletes and index growth must eventually be reused or returned.",
    "**NFR6, robustness:** no crash, deadlock or torn value under a multi-process stress test with hot keys, mixed value sizes and every pipeline depth.",
    "**NFR7, reproducibility:** every reported number must be reproducible from a script in the repository; earlier versions remain buildable; all OS changes are temporary and restored after each run.",
    "**NFR8, fairness:** the same cores, OS settings, client, key set and value sizes for every server; thermal throttling must be absent (vcgencmd get_throttled = 0x0).",
]))
add(("h2", "3.3", "Hardware and Software Requirements"))
add(("table", "Table 3.1", "Hardware and software used",
     ["Item", "Specification"],
     [["Server board", "Raspberry Pi 5 Model B Rev 1.0, BCM2712, 4x Cortex-A76, 8 GB LPDDR4X, active cooler"],
      ["Operating system", "Debian 13, Linux 6.18.60-rpt-rpi-2712 (PREEMPT, 16 KiB pages)"],
      ["Compiler and libraries", "gcc 14.2 (-O3 -mcpu=cortex-a76), liburing 2.9, C11 atomics, ACLE intrinsics"],
      ["Client machine (Ethernet tests)", "Laptop, Intel i7-12650H (16 threads), WSL2 Ubuntu, Realtek gigabit NIC"],
      ["Network", "Direct gigabit Ethernet cable between the Pi and the client laptop, link-local IPv4"],
      ["Baselines", "Redis 8.12.0, Valkey 9.2.1 (both jemalloc 5.3), Dragonfly 2.1, KeyDB 6.3.4, Garnet 2.2.14 on .NET 10"],
      ["Tools", "perf, mpstat, ethtool, iptables, taskset, Python 3 (tests, plots), bash (harness)"]],
     [1.9, 4.5]))

# ---------------------------------------------------------------- Chapter 4
add(("chapter", 4, "Design of the System"))
add(("h2", "4.1", "System Architecture"))
add(("p", "Figure 4.1 shows the architecture of kvpi. The kernel's SO_REUSEPORT mechanism gives each worker thread its own listening socket on the same port and distributes incoming connections among them. Each worker is pinned to one core and runs its own io_uring event loop. A connection is accepted by one worker and stays on that worker, and therefore on that core, for its whole life: there is no accept thread, no hand-off between threads and no shared queue."))
add(("p", "All workers share one store. The store is split into 64 stripes; a key's hash selects its stripe. Each stripe is an independent engine instance (index, slab arena, free lists) with one 64-byte-aligned sequence word that is both the writer's lock and the readers' seqlock. Any worker can serve any key: reads are optimistic and write nothing shared, while a write takes the stripe's lock with one compare-and-swap. Two background duties run inside each worker's own loop rather than in separate threads: the expiry sweep, and QSBR reclamation of memory retired by writers."))
add(("fig", "f_arch.png", "Fig 4.1", "System architecture of kvpi", 6.0))
add(("p", "The key design decision is shared data with optimistic reads rather than shared-nothing partitioning. Table 4.1 compares the three threading models that were considered, using the costs measured in Chapter 2."))
add(("table", "Table 4.1", "Threading models considered and their cost per request on the BCM2712",
     ["Model", "How a request is served", "Cost on this chip", "Decision"],
     [["Single command thread (Redis, Valkey io-threads)", "I/O threads parse; one main thread executes every command", "All commands serialised on one core; hand-off between threads on every request", "Rejected: does not scale"],
      ["Shared-nothing with forwarding (Dragonfly)", "A key's owner core executes it; other cores forward through a ring and wake the owner", "(N-1)/N of requests need a hop: ring push, eventfd wake of 1 to 3 µs if the owner sleeps", "Rejected by analysis: the hop costs more than the request's own lookup"],
      ["Shared data, optimistic reads (kvpi)", "The connection's own core executes every command on the shared store", "GET writes nothing shared; SET pays one CAS and, if another core reads that stripe next, one 145 ns line transfer (about 2 percent of a 6 µs request)", "Chosen"]],
     [1.5, 1.8, 2.2, 0.9]))
add(("p", "On the Cortex-A76, a forwarded request must wake another core, which costs microseconds, whereas a shared read costs nothing extra and a shared write costs one 145 ns line transfer. The hardware therefore favours shared data, provided that reads are made write-free."))

add(("h2", "4.2", "Functional Description of the Modules"))
add(("h3", "4.2.1 Storage engine (engine.c)"))
add(("ul", [
    "**Slab arena.** All values live in one large region obtained from mmap once, divided into slab pages and size classes with per-class free lists. There is no malloc on the request path, no fragmentation from mixing sizes in one page, and no system call to grow memory during a request. Pages are 64 KiB for classes up to 64 KiB, and above 4 KiB each page holds a whole number of chunks so no tail is wasted.",
    "**Entry layout.** An entry stores a small header, the key and the value contiguously, so a small entry occupies one or two cache lines and a lookup costs at most one DRAM miss for the slot and one for the entry. An optional 8-byte absolute deadline follows the header when the key has a TTL.",
    "**Index.** Open addressing with linear probing. Each slot is one 64-bit word: [ttl:1 | tag:11 | lru:12 | ref:40]. The 11-bit tag, taken from the hash, rejects almost every non-matching slot without touching the entry; the ttl bit lets the expiry sweep skip keys that have no deadline; the lru field holds the last access time in seconds; ref locates the entry in the arena. Deletes use backward-shift deletion, so there are no tombstones.",
    "**Hash.** Hardware CRC32C over the key, eight bytes per instruction in two independent lanes, followed by a 64-bit finaliser (fmix).",
]))
add(("h3", "4.2.2 Stripes and the seqlock protocol (store.h)"))
add(("p", "The 64 stripes each own one sequence word on its own cache line. Figure 4.2 shows the protocol. A writer acquires the stripe by changing the sequence from even to odd with a compare-and-swap, modifies the index and entry, and releases it by storing the next even value with release ordering. A reader loads the sequence with acquire ordering, performs the lookup, copies the value directly into the connection's reply buffer, and re-reads the sequence. If the sequence is unchanged and even, the copy is valid; otherwise the reply buffer is rolled back to where it was and the read is retried. All reads of shared memory inside the read section are bounds-checked against the arena, so a reader that races with a writer may read stale bytes but can never fault."))
add(("fig", "f_seqlock.png", "Fig 4.2", "Seqlock protocol of a stripe: writers use CAS, readers only read", 6.0))
add(("h3", "4.2.3 Worker event loop (server_uring.c)"))
add(("p", "Each worker owns an io_uring instance created with IORING_SETUP_SINGLE_ISSUER, DEFER_TASKRUN and COOP_TASKRUN, which tell the kernel that only this thread submits and that completion work may be deferred until the thread asks for it, avoiding inter-processor interrupts. A multishot accept serves the listening socket. Each connection has one multishot receive that draws buffers from a per-worker provided buffer ring of 512 buffers of 16 KiB. Replies are written into a per-connection buffer and sent with one send (or sendmsg with an iovec array for large values) per connection per loop pass. Every pass ends with a single io_uring_submit_and_wait, so all the sends of all ready connections and the wait for new completions cost one system call."))
add(("h3", "4.2.4 Protocol parser and batch executor (proto.h, store.h)"))
add(("p", "The parser reads RESP arrays with plain digit loops and skips bulk payloads by their declared length without scanning them. The command name is recognised by loading up to eight bytes as one 64-bit word, lower-casing it with a bitwise OR and comparing it as an integer, so command dispatch is a switch on a number instead of a chain of string comparisons. For pipelined input, the batch executor (Figure 4.3) parses up to 64 complete commands, hashes all their keys, prefetches each key's stripe word and home index slot, then prefetches every entry those slots point to, and only then executes the commands in order, writing replies in order. Any command that is not a simple GET or SET flushes the batch first, so the reply order is always preserved."))
add(("fig", "f_pipeline.png", "Fig 4.3", "Processing of one received buffer inside a worker", 6.0))
add(("h3", "4.2.5 Expiry, eviction and objects"))
add(("ul", [
    "**Expiry:** readers treat an expired entry as absent; writers delete it on access; each worker also sweeps one stripe of 4096 index slots per millisecond while busy and whole stripes after an idle wake-up.",
    "**Approximate LRU:** optimistic readers refresh a key's lru field with a CAS on the index slot only when the current second differs from the stored one, so a hot key causes at most one shared-line write per second. At the memory limit a writer samples index slots of the needed size class and evicts the oldest of five, preferring an expired entry.",
    "**Objects:** lists are power-of-two ring buffers, hashes and sets are open-addressing dictionaries with stored hashes, sorted sets are skiplists with spans plus a member-to-node dictionary. Object commands take the stripe's writer lock; optimistic readers never follow object pointers.",
]))
add(("h3", "4.2.6 Memory reclamation and large values"))
add(("p", "When an index table grows, the old table may still be in use by an optimistic reader on another core. Version 6 retires such memory through QSBR: each worker records a quiescent state once per loop pass and marks itself offline while it sleeps in the kernel; retired memory is freed by its retirer once every online worker has passed a newer epoch. Values of 8 KiB or more are stored out of line in exactly sized, reference-counted blobs. A reader that validated its seqlock takes a reference with an increment-if-not-zero; the reply then points at the blob with a sendmsg iovec instead of copying it, and the reference is dropped once the kernel has accepted every byte."))
add(("h3", "4.2.7 Measurement tools"))
add(("ul", [
    "**hw_probe.c:** pointer-chasing latency per cache level, core-to-core ping-pong, atomic scaling, hash cost and memcpy bandwidth.",
    "**kvload.c:** a load generator written for the project, because redis-benchmark rounds its run time to 250 ms steps (an error of up to 10 percent) and needs twice the CPU. kvload runs pinned threads, each with its own epoll, for a fixed duration after a warm-up, with pre-formatted requests and a minimal reply scanner, and reports throughput, p50/p99/p99.9 latency and its own CPU use. It supports GET/SET mixes, Zipf-distributed keys, TTLs and value sizes.",
    "**Harness scripts:** start each server with its best thread setting on the chosen cores, apply and restore OS settings, preload keys, run three or six repetitions, read the server's CPU time from /proc and its memory use, and record the board temperature and throttle flag.",
]))

# ---------------------------------------------------------------- Chapter 5
add(("chapter", 5, "Implementation of the Proposed System"))
add(("h2", "5.1", "Programming Language Selection"))
add(("p", "**C (C11)** was chosen for the server, engine, load generator and hardware probe. The optimisations in this project are about where individual bytes live and which cache lines are written by which core, so the language must give exact control over memory layout, alignment and atomics without a runtime or garbage collector. C11 <stdatomic.h> provides acquire and release orderings that compile to the ARMv8 LDAR, STLR and LSE CAS instructions. GCC exposes ARM-specific features through ACLE intrinsics: __crc32cd for the hardware CRC32C hash and __builtin_prefetch for software prefetch. The io_uring interface is used through liburing 2.9. No C++ or third-party data structures are used, so every instruction on the request path is under the project's control."))
add(("p", "**Python 3** was used for the correctness tools, where clarity matters more than speed: the differential tester that drives Redis and kvpi with the same random stream, the multi-process stress tester, and the plotting scripts. **Bash** scripts form the benchmark harness, because they mostly start processes, pin them with taskset and collect files. Keeping benchmark logic in scripts in the repository makes every number reproducible."))

add(("h2", "5.2", "Platform Selection"))
add(("p", "**Hardware.** The Raspberry Pi 5 was chosen as a small but genuine shared-memory multiprocessor with modern out-of-order cores, an inexpensive and widely available board on which parallel-architecture effects such as coherence traffic, memory-level parallelism and interrupt placement are large and measurable."))
add(("p", "**Operating system.** Linux 6.18 provides io_uring with multishot receive, provided buffer rings, DEFER_TASKRUN and SINGLE_ISSUER, as well as SO_REUSEPORT and perf with the ARM performance monitoring unit. The Raspberry Pi kernel uses 16 KiB pages, which gives four times the TLB reach of 4 KiB pages; one baseline (KeyDB) needed a one-line patch because it assumes 4 KiB pages."))
add(("p", "**Baselines.** The newest releases were built from their official sources (Redis 8.12.0, Valkey 9.2.1 with jemalloc 5.3) or taken from official arm64 releases (Dragonfly 2.1, Garnet 2.2.14 on .NET 10, KeyDB 6.3.4)."))

add(("h2", "5.3", "Version History"))
add(("p", "Each version was frozen in the repository before the next was started, so that every earlier result can be rebuilt with make v3, make v4 and so on. Table 5.1 summarises what each version added."))
add(("table", "Table 5.1", "kvpi versions",
     ["Version", "What it added", "Level of parallelism"],
     [["v0", "First engine: slab arena and open-addressing index; single thread, epoll", "Baseline (sequential)"],
      ["v1", "One pinned worker per core with SO_REUSEPORT; 64 seqlock stripes", "Thread-level"],
      ["v2", "io_uring event loop replacing epoll, read and write", "User and kernel overlap"],
      ["v3", "-O3 -mcpu=cortex-a76; CRC32C hash; fast RESP parser; batched prefetch", "Instruction and memory level"],
      ["v4", "Multishot receive with provided buffer ring", "User and kernel overlap"],
      ["v5", "Expiry, approximate LRU, object types, 51 commands", "Features for a fair comparison"],
      ["v6", "QSBR reclamation, reference-counted blobs with zero-copy send, per-class slab pages", "Memory and reclamation"]],
     [0.7, 3.9, 1.8]))

add(("h2", "5.4", "Optimisations Implemented"))
add(("p", "This section describes every optimisation that was kept, grouped by the level of parallelism it exploits. For each one it states what was done, why it suits the Cortex-A76 and what it changed. Unless noted, \"1c\" means one server core with the client on two other cores, and \"2+2\" means two server cores and two client cores on the same board; P=1 is one request per round trip and P=16 is a pipeline of sixteen."))

add(("h3", "5.4.1 Thread-level parallelism"))
add(("p", "**O1. One pinned worker per core with SO_REUSEPORT (v1).** Each worker has its own listening socket, event loop and connections, and is pinned with sched_setaffinity. The kernel hashes incoming connections across the sockets. A request is parsed, executed and answered on the core that received it, so there is no hand-off and no cross-core wake-up. This is the parallel counterpart of a GPU's independent thread blocks."))
add(("p", "*Effect:* from one to two cores, unpipelined GET throughput rose 2.10 times (169,630 to 356,495 requests/s, Entry P4), against 1.08 times for Redis, 1.09 times for Valkey and 1.68 times for Dragonfly. Pipelined, two workers reached 2.43 M against 1.45 M for the best baseline."))
add(("p", "**O2. Striped store with seqlock reads (v1).** Instead of one lock for the whole dataset (KeyDB) or one owner per shard (Dragonfly), the store is split into 64 stripes, each with its own sequence word on its own 64-byte line. Reads are optimistic and write nothing shared, so many cores can read the same hot key with no coherence traffic; a write costs one CAS on its stripe's line."))
add(("p", "*Effect:* on one core the concurrency machinery cost 4 percent (GET c=50) to 7 percent (GET P=16) against the single-threaded v0, the price of the sequence checks and bounds checks. It is repaid many times over from the second core. Under Zipf 0.99 skew, where a few keys receive most requests, kvpi became faster rather than slower (3.96 M against 3.50 M uniform, pipelined), because readers of a hot key share its line in the shared state. A stress test with 64 hot keys, 8 client processes and every pipeline depth performed 2,827,655 operations with zero corrupted values, while exercising 2,753 read retries."))
add(("p", "**O3. No false sharing and no shared counters on the request path.** Per-thread statistics are padded to 128 bytes; each stripe's sequence word has its own line; the engine's per-lookup probe counter that existed in v0 was removed, because every reader would have written it; connections and their buffers are only touched by their own worker."))
add(("p", "**O4. LRU timestamps written at most once per second.** A naive LRU writes the access time on every read, which would turn every GET into a shared write. kvpi stores the time in seconds and refreshes it with a CAS only when the second has changed, so a hot key costs at most one line transfer per second. The CAS also ensures that a stamp cannot overwrite a slot that a writer changed in the meantime."))
add(("p", "*Effect:* the complete v5 feature set (expiry checks, LRU stamping, the TTL bit and object dispatch) cost only 2 percent unpipelined and 4 to 8 percent pipelined (Entry P8). In an eviction test under an 8 MiB limit, 4,996 of 5,000 hot keys were kept while only 56 of 5,000 cold keys survived."))
add(("p", "**O5. Quiescent-state-based reclamation (v6).** Before v6, old index tables were never unmapped, so that a racing reader could never fault; this leaked about one final index size (roughly 128 MB at 10 M keys). With QSBR, each worker announces a quiescent state once per loop pass, and retired tables are freed once all workers have moved on. The read path is unchanged: still no shared writes."))
add(("p", "*Effect:* memory at 10 M keys fell from 804 MB to 699 MB, now 12 percent below Valkey (796 MB) and 33 percent below Redis (1,046 MB), the smallest of all six servers, with no change in throughput."))

add(("h3", "5.4.2 Memory-level and instruction-level parallelism inside a core"))
add(("p", "**O6. Batched software prefetch (v3d).** For a pipelined read, the executor parses up to 64 commands, hashes every key, issues prefetches for every stripe word and home index slot, then for every entry behind those slots, and only then executes. The A76 can keep many misses outstanding, so the misses of a whole batch overlap instead of following one another (Little's law at the memory level, Section 2.2.5)."))
add(("p", "*Effect:* +15 percent for pipelined GET and +19 percent for pipelined SET on one core, +14.5 percent and +19 percent on two cores. SET gains the most because it touches three lines (stripe word, slot and entry). With 10 M keys, where nearly every access misses to DRAM, kvpi still reached 3.07 M requests/s pipelined on two cores, 1.97 times the best baseline."))
add(("p", "**O7. Hardware CRC32C hash (v3b).** The first version used FNV-1a with a finaliser, a byte-at-a-time loop with a multiply on every byte (15.0 ns for 16 bytes). The A76 has CRC32C instructions that consume eight bytes each (2.27 ns). kvpi runs two independent CRC lanes so that they use separate execution pipelines, then mixes them with a 64-bit finaliser so that the index tag and slot bits are well distributed."))
add(("p", "*Effect:* engine GET time fell 20 percent when the set fits in L2 (43.7 to 34.8 ns) and 27 percent when it fits in L3, but only 3 to 6 percent at DRAM sizes, where the two misses dominate. In the server it gave +2.7 percent pipelined. The small server-level gain is itself an Amdahl's law result: hashing was a small fraction of the request."))
add(("p", "**O8. Fast RESP parser and integer command dispatch (v3c).** The generic parser called strtol and memchr for every argument and compared the command name with a chain of strncasecmp calls; replies were formatted with snprintf. The new parser uses digit loops, skips payloads by length, recognises the command as one 64-bit word, and formats integers and bulk headers directly."))
add(("p", "*Effect:* the largest single user-space gain: +21 percent for pipelined GET on one core and +19 percent on two (1.23 M to 1.53 M and 2.49 M to 2.96 M). With sixteen requests per read, parsing had become a larger share of the time than hashing."))
add(("p", "**O9. Slab arena with size classes (v0, refined in v5 and v6).** All memory comes from one mmap'd arena, divided into pages per size class, with free lists and no malloc on the request path. v5 reduced pages from 1 MiB to 64 KiB, so a 32 MiB memory limit no longer reserved 64 MiB and a 100-key stress test used 7 MB of slabs instead of 116 MB. v6 sized pages above 4 KiB to a whole number of chunks."))
add(("p", "**O10. Out-of-line blobs with zero-copy replies (v6).** A profile of 16 KiB values showed that the server was limited by memory bandwidth: the value was copied from the arena to the reply buffer, then by the kernel into the socket, about six passes over the data in total, roughly 5 GB/s on a board that measured 8 to 10 GB/s. Large values are now stored in exactly sized, reference-counted blobs and sent with sendmsg straight from the blob, removing one full copy. The receive buffers were also enlarged from 4 KiB to 16 KiB so that a 16 KiB SET arrives in fewer pieces."))
add(("p", "*Effect:* 16 KiB values rose 35 percent (55,194 to 74,600 requests/s) and the CPU per request fell from 36.1 to 26.8 µs, now below Redis's 28.4 µs; kvpi moved from a 2 percent loss to a 1.32 times lead over the best baseline (Valkey). Memory for 20,000 values of 16 KiB fell from 454 MB to 349 MB."))

add(("h3", "5.4.3 Parallelism between user space and the kernel"))
add(("p", "**O11. io_uring event loop (v2).** epoll plus one read and one write system call per request were replaced by one io_uring_submit_and_wait per loop pass, with SINGLE_ISSUER, DEFER_TASKRUN and COOP_TASKRUN set so that completion work runs only when the worker asks for it."))
add(("p", "*Effect:* +4.6 percent on one core and +7.3 percent on two unpipelined, p99 latency on two cores fell from 322 µs to 189 µs, and CPU per request fell from 6.17 to 5.89 µs. The gain is smaller than expected because the remaining kernel cost is TCP processing itself, not system call entry."))
add(("p", "**O12. Multishot receive with a provided buffer ring (v4).** Instead of re-arming a receive after every completion, each connection keeps one multishot receive that produces a completion for every arriving packet, taking a buffer from a ring that the worker refills. This removes the kernel's poll re-arm and one submission per request."))
add(("p", "*Effect:* +12.5 percent unpipelined on one core (195,424 to 219,800) and +5 percent pipelined; on two cores the client became the limit, but server CPU per request still fell from 4.97 to 4.80 µs."))
add(("p", "**O13. Operating-system settings, applied to every server.** The board's firewall rules, installed by its VPN software, caused every loopback packet to be tracked by netfilter connection tracking, about 5 percent of server CPU. A raw-table NOTRACK rule for the loopback (and later Ethernet) interface removed it: +8.4 percent on one core. Setting net.core.skb_defer_max=0 makes the kernel free packet buffers on the current core instead of deferring them to the core that allocated them, avoiding a cross-core interaction: +3.8 percent. These settings were applied to every baseline as well; Redis gained 10 percent from them. They are credited to the environment, not to kvpi."))

add(("h3", "5.4.4 Core budget and interrupt placement"))
add(("p", "**O14. Leave the network interrupt core to the network (Ethernet, Entry P11).** The Pi 5's Ethernet controller (on the RP1 I/O chip) has a single receive queue, and all of its interrupt and softirq work runs on cpu0: during an unpipelined GET run, mpstat showed cpu0 63.5 percent busy in softirq. With a kvpi worker pinned to cpu0, that worker competed with the network stack for its core; the quarter of the connections it served stalled and the 1000-connection test fell to 120,000 requests/s against Redis's 156,000. Running three workers on cpu1 to cpu3 and leaving cpu0 to the NIC gave the same peak throughput with less CPU, and the 1000-connection result rose to 153,000, a tie with Redis and Valkey, while kvpi used one core fewer than they did."))

add(("h3", "5.4.5 Summary: what is specific to the Raspberry Pi 5 and the Cortex-A76"))
add(("p", "Table 5.2 collects the optimisations that exist because of a particular feature of this board's hardware. Each one starts from a measured property of the BCM2712 (Table 2.1) and uses an instruction, a cache property or a platform detail of the Pi 5 directly."))
add(("table", "Table 5.2", "Hardware-specific optimisations: the Pi 5 / Cortex-A76 feature each one uses and its measured effect",
     ["Hardware feature (measured)", "What kvpi does with it (where in the code)", "Measured effect"],
     [["ARMv8 CRC32 extension: 2.27 ns per 16 B key vs 15.0 ns for FNV-1a", "Hash computed with __crc32cd, eight bytes per instruction, in two independent lanes so both run in parallel in the A76's integer pipelines (engine.c)", "Engine GET -20 % (L2-resident) and -27 % (L3-resident); +2.7 % pipelined in the server"],
      ["ARMv8.1 LSE atomics: uncontended CAS 5.8 ns", "Stripe lock is one CAS instruction (compiled with -mcpu=cortex-a76, so the compiler emits CAS rather than a load-exclusive/store-exclusive retry loop) (store.h)", "SET costs one atomic; no lock line is touched by readers"],
      ["Weakly ordered ARMv8 memory model with LDAR/STLR", "Seqlock uses only acquire loads and release stores; the read path has no full memory barrier and no atomic read-modify-write (store.h)", "v1's whole concurrency machinery cost 4-7 % on one core and then scaled 2.10x"],
      ["64 B cache lines; 145 ns per line moved between cores; shared atomics collapse to 35.7 M/s", "Each stripe's sequence word on its own 64 B line (_Alignas(64)); per-worker counters 128 B apart (_Alignas(128)); each QSBR slot on its own line; no global counters; LRU stamp written at most once per second per key", "No false sharing; v5 features (expiry, LRU, types) cost only 2-8 %"],
      ["2 MiB L3, 107-119 ns DRAM, out-of-order core with several misses in flight", "Batch of up to 64 commands: hash all, prefetch stripe words and index slots, then prefetch entries, then execute (__builtin_prefetch, store.h, engine.c)", "+15 % GET and +19 % SET pipelined; 3.07 M req/s at 10 M keys (1.97x best baseline)"],
      ["One core already uses the board's memory bandwidth (10.2 of ~10 GB/s)", "Values of 8 KiB or more sent from the stored blob with sendmsg instead of being copied into the reply buffer", "16 KiB values +35 %, CPU per request 36.1 to 26.8 µs"],
      ["16 KiB kernel pages on the Pi 5 kernel", "Slab pages of 64 KiB (four kernel pages), receive buffers page-aligned, flushed slab pages returned with madvise (engine.c, server_uring.c)", "A 32 MiB limit no longer reserves 64 MiB; KeyDB, which assumes 4 KiB pages, needed a patch to start at all"],
      ["Four symmetric cores, no SMT", "Exactly one pinned worker per core; no helper or polling threads", "SQPOLL (a kernel polling thread) measured and rejected: it costs one of only four cores (209 k vs 414 k)"],
      ["RP1 Ethernet: one receive queue, all interrupts and softirq on cpu0", "Server cores taken from cpu3 downwards; cpu0 left to the NIC on the four-core Ethernet setup", "1000 connections 120 k to 153 k; same peak throughput with less CPU. RPS and RFS measured and rejected"],
      ["Cortex-A76 instruction scheduling (-O3 -mcpu=cortex-a76)", "Compiler tuned for the exact core", "No measurable gain (+0.1 %): the hot path is limited by memory latency and kernel time"],
      ["VideoCore VII GPU (Vulkan compute only)", "Not used; its latency-hiding and batching principles applied on the CPU instead (Section 2.2.8)", "Not measured; a driver round trip would cost far more than a 0.23 µs lookup"]],
     [1.8, 2.7, 1.9]))
add(("p", "Two hardware-specific ideas remain unimplemented and are listed as future work: comparing eight index tags at once with NEON in 64-byte buckets, and backing the arena with huge pages to cut TLB misses at 10 M keys."))

add(("h2", "5.5", "Optimisations Tried and Discarded"))
add(("p", "An optimisation that does not help on this chip is as informative as one that does. Table 5.3 lists every option that was implemented and measured but not kept, with the measured reason."))
add(("table", "Table 5.3", "Optimisations measured and rejected",
     ["Option", "Measured effect", "Why it did not help on the Pi 5"],
     [["-O3 -mcpu=cortex-a76 instead of -O2 -march=armv8.2-a+crc", "Engine: no change; server: +0.1 percent", "The hot path is dominated by memory latency and kernel time, not by instruction scheduling. Kept as harmless, credited with nothing."],
      ["net.ipv4.tcp_timestamps = 0", "0 percent", "Timestamp option processing is not a measurable cost here"],
      ["Busy-polling (SO_BUSY_POLL 20 and 50 µs)", "No gain at saturation; at 3+1, 1.4 to 1.9 times the CPU per request for +1 percent", "When the server is busy there is no idle time to save; when it is idle, spinning burns a core that the client or NIC needs"],
      ["io_uring SQPOLL (kernel submission polling thread)", "One worker + its SQ thread on 2 cores: 209,245 vs 413,717 for two normal workers", "On a 4-core board a core is worth more as a worker than as a polling thread"],
      ["Receive Packet Steering over cpu0 to cpu3 (Ethernet)", "Pipelined GET 2.24 M to 1.69 M", "Moving packets to other cores adds a cross-core wake-up per packet (145 ns line transfers and an IPI)"],
      ["Receive Flow Steering (Ethernet)", "No change (186.6 k / 2.26 M)", "The single-queue NIC still runs the hard interrupt on cpu0"],
      ["Worker pinned on cpu0 next to the NIC softirq", "1000 connections: 120 k vs 153 k without", "The worker and the network stack compete for one core"],
      ["4 KiB multishot receive buffers (v4, v5)", "Replaced by 16 KiB in v6", "A 16 KiB SET arrived in four or more completions, each copied"],
      ["1 MiB slab pages (v0 to v4)", "Replaced by 64 KiB in v5", "A 32 MiB limit reserved 64 MiB; small sets wasted memory"],
      ["Never unmapping old index tables (v1 to v5)", "Replaced by QSBR in v6", "Leaked about one index size (about 128 MB at 10 M keys)"],
      ["CLOCK_MONOTONIC_COARSE for expiry", "Correctness bug", "Ticks every 4 ms (HZ=250), so 1 ms TTLs lived too long; replaced by CLOCK_MONOTONIC read once per loop pass"],
      ["redis-benchmark as the load generator", "Up to 10 percent rounding error; client-limited at 200 k", "Replaced by kvload: 358 k unpipelined and 2.49 M pipelined per client core budget"]],
     [1.9, 1.9, 2.6]))
add(("p", "Several further ideas were considered but not implemented; they are listed here so that the record is complete:"))
add(("ul", [
    "**Owner forwarding (shared-nothing):** rejected by the cost analysis in Table 4.1; building it on the Pi to confirm the prediction is future work.",
    "**NEON comparison of 8 or 16 tags at once:** not implemented. With one 64-bit index slot per probe there is only one tag to compare, so NEON would first need the index reorganised into 64-byte buckets.",
    "**Link-time and profile-guided optimisation, huge pages, isolcpus and SCHED_FIFO workers:** not tried. Profiles showed kernel time, not user code, dominating unpipelined requests, so these were given lower priority than the network-path work.",
    "**Flat combining for write-hot stripes:** the Zipf 50/50 write-heavy test still reached 3.84 M requests/s, so stripe contention was not a measured problem.",
    "**GPU offload through Vulkan compute:** rejected for the reasons in Section 2.2.8.",
]))

add(("h2", "5.6", "Correctness and Testing"))
add(("ul", [
    "**test_engine:** 3 M random SET, GET and DEL operations against a reference model, including index growth, size-class changes, deletes and values up to 65 KB (covering blobs). Passes for every version.",
    "**test_features:** lazy and swept expiry, NX/XX/KEEPTTL, LRU under an 8 MiB limit (300,000 inserts, 230,000 evictions, no failed writes) and noeviction refusals.",
    "**stress_mt.py:** 8 processes hammer 64 hot keys spread over 4 stripes with values of 0 to 9 KB, each containing its own CRC, at pipeline depths 1, 4 and 16. Any torn or mixed value fails the CRC. Every version passed with zero bad values (2.83 M operations for v1, 1.81 M for v6).",
    "**difftest.py:** sends the same random stream of 51 command kinds to Redis 8.12 and kvpi and compares every reply byte for byte. Seeds 1 to 41 (20,000 to 30,000 operations each) and 51 to 54 (with 20,000-byte values) gave zero mismatches. The test found four real bugs that were fixed: a sizeof applied to a conditional expression that truncated the WRONGTYPE error, MGET returning an error instead of nil for non-string keys, the coarse clock above, and integer parsing that accepted \"07\" and \"+5\".",
]))

# ---------------------------------------------------------------- Chapter 6
add(("chapter", 6, "Experimental Results and Analysis of the Project"))
add(("h2", "6.1", "Evaluation Metrics"))
add(("ul", [
    "**Throughput (ops/s):** completed requests per second during a 4-second measured window that follows a 1-second warm-up.",
    "**Server CPU per request (µs):** server CPU time from /proc/<pid>/stat divided by the number of requests served. It measures efficiency and stays fair when the client or the network, rather than the server, limits throughput. 100 percent CPU means one full core.",
    "**Latency (p50, p99, p99.9):** time from sending a batch to receiving its last reply, measured by the client.",
    "**Scaling factor:** throughput on N cores divided by throughput on one core. Ideal linear scaling gives N.",
    "**Speedup over the best baseline:** kvpi's throughput divided by the highest throughput any baseline achieved in the same setting.",
    "**Memory (RSS):** resident set size of the server process after loading the data set.",
]))
add(("eq", "CPU per request = (server CPU seconds / requests served) x 10^6 µs"))
add(("eq", "Scaling factor S(N) = X(N) / X(1);   parallel efficiency E(N) = S(N) / N"))

add(("h2", "6.2", "Experimental Setup and Testing Scenarios"))
add(("p", "**Loopback scenarios.** With the client on the same board, the four cores are split between server and client. Three splits were used: 1 server core (cpu3) with a 2-core client; 2+2 (server on cpu2 and cpu3, client on cpu0 and cpu1); and 3+1. The 2+2 split is the only one in which every server could be driven to saturation. All servers ran at their best thread setting for the given cores: Redis and Valkey with --io-threads N, Dragonfly with --proactor_threads N, KeyDB with --server-threads N, Garnet's thread pool restricted by taskset, and kvpi with one worker per core."))
add(("p", "**Workloads.** 100,000 keys of 16 bytes with 32-byte values unless stated, preloaded; GET-only, SET-only, 90/10 and 50/50 GET/SET mixes; Zipf 0.99 skew; 1 KiB and 16 KiB values; SET with EX on every write; 1000 connections; 10 M keys. Each was run unpipelined (P=1) and pipelined (P=16) with 50 connections."))
add(("p", "**Ethernet scenarios.** The client ran on an x86 laptop connected to the Pi by a direct gigabit cable, so the server had the Pi's cores to itself. The laptop's Energy-Efficient Ethernet and interrupt moderation were disabled, reducing the round-trip time from 971 µs to 223 µs. Entry P11 gave every server all four cores; each result is the median of six runs in interleaved, rotating server order, so that drift on the client side affects every server equally. Entry P12 gave kvpi, Redis and Valkey 1, 2, 3 and 4 cores, with the remaining cores idle or busy; each result is the median of three runs."))
add(("p", "**Rules applied to every run.** The same OS settings for every server, restored afterwards; median of three runs (six in Entry P11); temperature 44 to 66 °C and throttle flag 0x0 throughout; no compilation or other work on the Pi during a run."))

add(("h2", "6.3", "Performance Analysis"))
add(("h3", "6.3.1 Contribution of each optimisation"))
add(("p", "Figure 6.1 shows how pipelined GET throughput on one core grew as each optimisation was added on top of the previous one. Table 6.1 gives the per-step gains for one and two cores. Pipelined traffic is used because many requests share one kernel crossing, so the user-space and memory optimisations become visible."))
add(("fig", "f_ladder.png", "Fig 6.1", "Pipelined GET throughput on one server core as optimisations were added (Entries P5 and P6)", 6.0))
add(("table", "Table 6.1", "Gain of each step over the previous one (pipelined, P=16)",
     ["Step", "1c GET", "2+2 GET", "2+2 SET"],
     [["v3a: -O3 -mcpu=cortex-a76", "+0.1 %", "-0.1 %", "+0.5 %"],
      ["v3b: CRC32C hash", "+2.7 %", "+2.7 %", "+2.7 %"],
      ["v3c: fast RESP parser", "+21.0 %", "+19.0 %", "+9.3 %"],
      ["v3d: batched prefetch", "+15.2 %", "+14.5 %", "+19.2 %"],
      ["v2 to v3d combined", "+43.3 %", "+39.8 %", "+34.4 %"]],
     [2.8, 1.2, 1.2, 1.2]))
add(("p", "Unpipelined, the same v2 to v3d changes gained only 2.3 percent on one core and 1.5 percent on two. This is Amdahl's law in action: with about 74 percent of an unpipelined request in the kernel, user-space changes cannot move the total much. The unpipelined gains came instead from the kernel-facing optimisations: conntrack bypass (+8.4 percent), skb_defer_max (+3.8 percent) and multishot receive (+12.5 percent)."))

add(("h3", "6.3.2 Multi-core scaling"))
add(("p", "Figure 6.2 compares how the strongest servers scale from one to two cores on unpipelined GET. kvpi's 2.10 times is a parallel efficiency of 1.05, linear within measurement noise; Redis and Valkey gain under 10 percent because one thread still executes every command, and Dragonfly gains 1.68 times but pays a hop for keys owned by the other thread."))
add(("fig", "f_scaling.png", "Fig 6.2", "Unpipelined GET throughput on one and two server cores (Entry P4)", 5.6))
add(("table", "Table 6.2", "GET throughput at each core budget, after OS settings applied to all (Entry P8)",
     ["Server", "1c P=1", "2+2 P=1", "1c P=16", "2+2 P=16"],
     [["Redis 8.12", "164,147", "177,617", "954,068", "1,543,584"],
      ["Valkey 9.2.1", "160,057", "178,897", "903,334", "1,488,905"],
      ["Dragonfly 2.1", "134,213", "227,555", "464,893", "815,879"],
      ["KeyDB 6.3.4", "49,773", "164,846", "366,766", "666,913"],
      ["Garnet 2.2.14", "44,159", "83,494", "566,975", "841,395"],
      ["kvpi v5", "215,548", "414,995", "1,893,723", "3,553,940"],
      ["kvpi vs best", "1.31x", "1.82x", "1.98x", "2.30x"]],
     [1.6, 1.15, 1.15, 1.25, 1.25]))
add(("p", "Pipelined on two cores, SET reached 3.47 M against Redis's 1.13 M, 3.06 times. At the 3+1 split every server was limited by the single client core at about 204,000 requests/s unpipelined, which is why the four-core comparison required an external client (Section 6.3.6)."))

add(("h3", "6.3.3 CPU efficiency"))
add(("p", "Figure 6.3 shows server CPU time per unpipelined GET on two cores. The multi-threaded baselines use more CPU per request than single-threaded Redis, because their cross-thread hand-offs pay the coherence and wake-up costs measured in Chapter 2: Valkey's io-threads rise from 6.7 µs on one core to 12.3 µs on two and 15.5 µs on three, Dragonfly from 8.0 to 9.6 to 14.8 µs. kvpi stays between 4.6 and 7.2 µs at every core count, because it adds cores without adding communication."))
add(("fig", "f_cpureq.png", "Fig 6.3", "Server CPU time per unpipelined GET request on two cores (Entry P8)", 5.6))

add(("h3", "6.3.4 Workloads beyond GET"))
add(("p", "Figure 6.4 shows kvpi's lead over the best baseline in each of the main workloads of Entry P9 (2+2 split). Table 6.3 lists the absolute numbers for a selection."))
add(("fig", "f_workloads.png", "Fig 6.4", "kvpi throughput divided by the best baseline in each workload (2+2 split, Entries P9 and P10)", 6.0))
add(("table", "Table 6.3", "Selected workloads, ops/s (2+2 split, Entry P9; 16 KiB from Entry P10)",
     ["Workload", "kvpi", "Redis", "Valkey", "Dragonfly"],
     [["mix 90/10, P=1", "412,829", "175,900", "179,580", "208,200"],
      ["mix 90/10, P=16", "3,495,275", "1,413,087", "1,426,751", "776,824"],
      ["Zipf 0.99 90/10, P=16", "3,962,794", "1,430,773", "1,460,175", "815,680"],
      ["Zipf 0.99 50/50, P=16", "3,837,851", "1,234,582", "1,287,585", "747,709"],
      ["SET with EX on every write, 50/50, P=1", "396,571", "166,660", "175,507", "193,903"],
      ["1000 connections, P=1 (p99)", "232,891 (4.4 ms)", "96,856 (20.2 ms)", "102,361 (10.0 ms)", "94,549 (31.2 ms)"],
      ["10 M keys GET, P=16", "3,071,764", "1,557,108", "1,419,854", "759,433"],
      ["16 KiB values, P=1 (v6)", "74,600", "50,336", "56,322", "42,618"]],
     [2.2, 1.15, 1.05, 1.05, 1.0]))
add(("p", "Three observations stand out. First, skewed traffic helps kvpi: hot keys stay in cache and readers share their lines without invalidations, so Zipf traffic is faster than uniform. Second, at 1000 connections Redis and Valkey queue behind their single command thread (p99 10 to 20 ms), while kvpi's p99 of 4.4 ms equals Little's law for 1000 outstanding requests at its throughput, meaning no extra queueing. Third, TTLs on every write cost kvpi only 2 percent."))

add(("h3", "6.3.5 Memory"))
add(("table", "Table 6.4", "Resident memory after loading (Entries P9 and P10)",
     ["Data set", "kvpi v5", "kvpi v6", "Redis", "Valkey", "Dragonfly"],
     [["10 M keys x (16 B key + 32 B value)", "804 MB", "699 MB", "1,046 MB", "796 MB", "858 MB"],
      ["20 k x 16 KiB values (328 MB of data)", "454 MB", "349 MB", "415 MB", "413 MB", "309 MB"]],
     [2.3, 0.85, 0.85, 0.85, 0.85, 0.85]))
add(("p", "With small values kvpi v6 uses the least memory of all six servers, thanks to the compact 8-byte index slot, inline keys and QSBR freeing old index tables. With 16 KiB values it is second to Dragonfly; the remaining gap is mostly the 8 MiB per worker of receive buffers and per-connection reply buffers."))

add(("h3", "6.3.6 Four cores over gigabit Ethernet"))
add(("p", "The final comparison gave every server all four cores and moved the client to a separate machine. Two hardware ceilings appeared that apply to every server equally. Unpipelined, the RP1 Ethernet controller's single receive queue sends all interrupt work to cpu0, which caps every server at about 160,000 to 220,000 requests/s (183,698 packets/s each way were measured with cpu0 63.5 percent in softirq). Pipelined, the link itself caps everyone at about 2.0 to 2.2 M requests/s, because each GET request and reply take about 75 bytes; with 1 KiB values everyone reaches the gigabit line rate at about 122,000 requests/s."))
add(("fig", "f_ethernet.png", "Fig 6.5", "kvpi on three cores against Redis and Valkey on four, over gigabit Ethernet (Entry P11, median of 6)", 6.2))
add(("table", "Table 6.5", "Ethernet results, ops/s [server CPU-µs per request] (Entry P11, round 3)",
     ["Workload", "kvpi v6, 3 workers (cpu1-3)", "Redis 8.12, 4 cores", "Valkey 9.2.1, 4 cores"],
     [["GET P=1", "218,258 [7.66]", "203,108 [13.09]", "204,654 [18.85]"],
      ["SET P=1", "160,586 [8.59]", "158,682 [15.09]", "159,518 [24.55]"],
      ["mix 90/10 P=1", "162,397 [8.52]", "159,962 [14.14]", "161,254 [24.50]"],
      ["GET P=16", "1,976,814 [0.85]", "1,023,614 [1.79]", "1,089,684 [3.75]"],
      ["SET P=16", "1,549,836 [0.90]", "1,032,532 [2.33]", "830,562 [4.88]"],
      ["mix 90/10 P=16", "1,982,872 [0.86]", "1,436,166 [1.85]", "1,551,772 [2.63]"],
      ["Zipf 90/10 P=16", "1,998,560 [0.80]", "1,588,077 [1.79]", "1,339,434 [3.12]"],
      ["1 KiB values P=1", "120,208 [7.18]", "122,489 [17.45]", "122,312 [31.20]"],
      ["1000 connections P=1", "153,092 [8.74]", "153,822 [14.66]", "155,662 [25.11]"]],
     [1.6, 1.75, 1.55, 1.55]))
add(("fig", "f_eth_cpu.png", "Fig 6.6", "Server CPU per unpipelined GET over Ethernet", 5.4))
add(("p", "Pipelined, kvpi on three cores leads Redis and Valkey on four by 1.25 to 1.9 times, a smaller margin than on loopback (2.3 to 3.1 times) because the link caps everyone near 2.2 M. Unpipelined, the fast servers tie at the interrupt-core ceiling, but kvpi needs only 7.7 to 8.7 µs of CPU per request against 13 to 15 µs for Redis and 19 to 25 µs for Valkey, so it delivers the same service with roughly half the processor, leaving the remaining capacity free for other work or power savings. A six-server pass with kvpi on four workers was also run (Entry P11): Dragonfly, KeyDB and Garnet were behind Redis, Valkey and kvpi on every workload."))

add(("h3", "6.3.7 Core budget: 1 to 4 server cores, with the other cores idle or busy"))
add(("p", "A server on a small board rarely has the machine to itself. This experiment (Entry P12) gave each of kvpi, Redis and Valkey 1, 2, 3 and 4 cores over the Ethernet link, taken from cpu3 downwards so that cpu0, the network interrupt core, is used last. For 1 to 3 cores it was run twice: with the remaining cores idle, and with every remaining core running a background job that does integer work and copies 16 MiB buffers, loading both the core and the shared memory system. Figure 6.7 shows the mixed 90/10 workload; Table 6.6 gives GET and the pipelined mix."))
add(("fig", "f_cores_busy.png", "Fig 6.7", "Throughput against server cores, other cores idle (solid) or busy (dashed), over Ethernet (Entry P12)", 6.2))
add(("table", "Table 6.6", "Throughput with 1 to 4 server cores, other cores idle or busy, ops/s [server CPU-µs per request] (Entry P12)",
     ["Cores, other cores", "GET P=1: kvpi", "Redis", "Valkey", "mix 90/10 P=16: kvpi", "Redis", "Valkey"],
     [["1, idle", "154,831 [6.30]", "122,843 [7.97]", "126,081 [7.77]", "1,527,710", "812,634", "806,025"],
      ["1, busy", "42,388 [23.25]", "34,521 [28.54]", "35,178 [28.07]", "400,562", "245,986", "281,372"],
      ["2, idle", "216,698 [6.85]", "134,092 [8.38]", "137,432 [14.59]", "1,949,248", "1,248,122", "1,292,539"],
      ["2, busy", "57,208 [10.65]", "46,552 [25.44]", "50,351 [40.39]", "1,089,953", "345,680", "532,205"],
      ["3, idle", "216,365 [7.71]", "209,630 [9.70]", "215,309 [13.40]", "1,954,099", "1,458,951", "1,523,580"],
      ["3, busy", "218,218 [7.65]", "189,044 [11.47]", "200,373 [12.65]", "1,918,684", "890,946", "1,244,037"],
      ["4, idle", "206,663 [10.47]", "202,786 [13.57]", "189,476 [21.16]", "1,955,465", "1,440,385", "1,541,858"]],
     [0.95, 1.05, 1.05, 1.05, 0.9, 0.75, 0.75]))
add(("p", "**Idle cores.** On one core kvpi is 1.23 to 1.26 times Redis and Valkey unpipelined and 1.9 times pipelined. With two cores kvpi already reaches the ceiling of this link and of the single network interrupt core (about 217,000 unpipelined, 1.95 M pipelined); Redis and Valkey need three cores to approach it unpipelined and never reach it pipelined. Going from three to four cores helps no server, for the reason found in Section 6.3.6."))
add(("p", "**Busy cores.** With one or two server cores and the rest busy, every server lost 60 to 75 percent of its throughput. To find out why, the background job was varied with kvpi on one core (Figure 6.8):"))
add(("fig", "f_hog_ab.png", "Fig 6.8", "What kind of background load slows the server: CPU-only work versus memory copying (kvpi on cpu3, Entry P12)", 5.8))
add(("p", "Background jobs that only compute cost nothing (154,593 against 154,812 requests/s): the server has its own core, and the private L1 and L2 caches isolate it. Background jobs that copy memory cost up to 73 percent, growing with the number of copying cores, and the server's CPU time per request rose from 6.3 to 23.3 µs. The copies flush the shared 2 MiB L3 cache and consume most of the DRAM bandwidth, which the hardware probe showed a single core can already saturate, so every cache miss of the server waits longer. This is the shared-resource interference that a multi-core memory hierarchy cannot hide: separate cores do not mean separate memory."))
add(("p", "Under this interference kvpi degrades the least when it has more than one core: with two cores it keeps 56 percent of its idle pipelined throughput against 28 percent for Redis and 41 percent for Valkey, and with three cores 98 percent against 61 and 82 percent. A likely reason, not yet profiled, is that kvpi touches fewer cache lines per request (no hand-off between threads, batched prefetch), so it suffers less when each miss becomes more expensive. One weak spot appeared: unpipelined SET on three idle cores gave kvpi 148,781 requests/s against Redis's 205,858, with kvpi's workers only 128 percent busy, so the limit is not CPU; it has not yet been diagnosed."))

add(("h2", "6.4", "Summary of Results"))
add(("table", "Table 6.7", "Summary: kvpi against the best baseline in each setting",
     ["Setting", "Best baseline", "kvpi", "Ratio"],
     [["1 core, GET P=1 (P8)", "Redis 164,147", "215,548", "1.31x"],
      ["2 cores, GET P=1 (P8)", "Dragonfly 227,555", "414,995", "1.82x"],
      ["2 cores, GET P=16 (P8)", "Redis 1,543,584", "3,553,940", "2.30x"],
      ["2 cores, SET P=16 (P8)", "Redis 1,134,699", "3,471,042", "3.06x"],
      ["2 cores, 13 of 14 workloads (P9)", "varies", "varies", "1.65x to 2.98x"],
      ["2 cores, 16 KiB values (P10)", "Valkey 56,322", "74,600", "1.32x"],
      ["Ethernet, GET P=16, 3 vs 4 cores (P11)", "Valkey 1,089,684", "1,976,814", "1.81x"],
      ["Ethernet, GET P=1, CPU per request (P11)", "Redis 13.09 µs", "7.66 µs", "0.59x the CPU"],
      ["Ethernet, 2 cores, others busy, mix P=16 (P12)", "Valkey 532,205", "1,089,953", "2.05x"]],
     [2.6, 1.5, 1.2, 1.1]))

# ---------------------------------------------------------------- Chapter 7
add(("chapter", 7, "Conclusion and Future Enhancement"))
add(("p", "This project showed that the right parallel architecture for a key-value cache depends on measured properties of the target processor, and that deriving the design from those measurements produces large gains on a small four-core ARM board. On the BCM2712, writing shared data is expensive (145 ns per cache-line transfer, atomics that stop scaling at two threads), DRAM is 70 times slower than L1, and the kernel dominates unpipelined requests. kvpi answers each of these: requests never leave their core, reads never write shared memory, DRAM misses are overlapped by batching and prefetch in the manner of GPU latency hiding, hashing uses the CRC32C instructions, kernel crossings are batched with io_uring multishot receive, and the network interrupt core is left to the network."))
add(("p", "The result scales 2.10 times from one to two cores where Redis and Valkey scale under 1.1 times, uses 4.8 µs of CPU per request against 6.7 to 24 µs, leads the strongest existing servers in 13 of 14 workloads by 1.65 to 2.98 times, uses the least memory for small values, and over gigabit Ethernet delivers 1.25 to 1.9 times their pipelined throughput on one core fewer while matching them at the network's packet-rate ceiling with about half the CPU. When the other cores run memory-heavy background work, all servers slow down because they share the L3 cache and DRAM, but kvpi keeps the largest share of its throughput. Equally important, the project recorded which well-known techniques did not help on this chip (busy-polling, SQPOLL, packet steering, compiler tuning) and why."))
add(("h2", "7.1", "Limitations of the Project"))
add(("ul", [
    "**No persistence, replication, scripting or clustering.** The compared baselines were run without persistence, so the comparison is fair, but kvpi cannot yet survive a restart.",
    "**Slab pages are not returned after values shrink.** After a 1 KiB workload is replaced by 32-byte values, kvpi keeps about 200 MB resident where Redis returns to about 50 MB, because emptied slab pages of the larger class are kept for reuse.",
    "**Fixed receive-buffer pool.** Each worker reserves 512 buffers of 16 KiB (8 MiB) regardless of load.",
    "**Single-queue NIC.** On the Pi 5, unpipelined network throughput is capped for every server by the single receive queue on cpu0; kvpi's advantage there appears only as CPU efficiency.",
    "**Unpipelined SET on three workers over Ethernet** reached only 149,000 requests/s against Redis's 206,000 with kvpi's workers not saturated; the cause is not yet known.",
    "**Shared memory interference.** When other programs stream memory on the remaining cores, every server, kvpi included, loses up to three quarters of its throughput; kvpi cannot reserve L3 capacity or DRAM bandwidth for itself on this chip.",
    "**Owner-forwarding not built on the Pi.** It was rejected by analysis of measured costs, not by a direct measurement on this board.",
    "**Single board.** Results are specific to the BCM2712; the method transfers, the exact numbers do not.",
]))
add(("h2", "7.2", "Future Enhancements"))
add(("ul", [
    "**Persistence and the remaining Redis features:** an append-only log and snapshots, primary-replica replication, Lua scripting and Redis-Cluster-compatible slot routing, each then benchmarked on and off against Redis and Valkey with the same settings, to measure what these features cost every server.",
    "**Return emptied slab pages** to the operating system with madvise, and size the receive-buffer pool by load.",
    "**NEON-based 64-byte buckets** that compare eight tags in one instruction, and NEON scanning of the RESP protocol.",
    "**Huge pages for the arena and index** (hugetlbfs, if the Pi kernel provides them) to reduce TLB misses at 10 M keys.",
    "**Measure owner forwarding with batched SPSC rings** on the Pi to confirm the analytical rejection, and try connection steering with an SO_REUSEPORT eBPF program so that clients with partitioned keys land on the core that owns them.",
    "**Multi-queue networking:** repeat the four-core comparison with a PCIe network card that offers several receive queues, so that interrupt work can be spread one queue per core.",
    "**Tail latency:** isolate server cores with isolcpus and nohz_full, and run workers with SCHED_FIFO, to reduce p99 and p99.9 latency.",
]))

REFERENCES = [
    "S. Sanfilippo and Redis Ltd., \"Redis,\" https://redis.io, version 8.12.0, 2026.",
    "Linux Foundation, \"Valkey: an open source, in-memory data store,\" https://valkey.io, version 9.2.1, 2026.",
    "DragonflyDB Ltd., \"Dragonfly: a modern replacement for Redis and Memcached,\" https://github.com/dragonflydb/dragonfly, version 2.1, 2026.",
    "Snap Inc., \"KeyDB: a multithreaded fork of Redis,\" https://github.com/Snapchat/KeyDB, version 6.3.4.",
    "B. Chandramouli et al., \"Garnet: a remote cache-store from Microsoft Research,\" https://github.com/microsoft/garnet, version 2.2.14, 2026.",
    "B. Chandramouli, G. Prasaad, D. Kossmann, J. Levandoski, J. Hunter and M. Barnett, \"FASTER: A concurrent key-value store with in-place updates,\" in Proc. ACM SIGMOD, 2018, pp. 275-290.",
    "H. Lim, D. Han, D. G. Andersen and M. Kaminsky, \"MICA: A holistic approach to fast in-memory key-value storage,\" in Proc. USENIX NSDI, 2014, pp. 429-444.",
    "Z. Metreveli, N. Zeldovich and M. F. Kaashoek, \"CPHASH: A cache-partitioned hash table,\" in Proc. ACM PPoPP, 2012, pp. 319-320.",
    "C. Lameter, \"Effective synchronization on Linux/NUMA systems,\" in Proc. Gelato Federation Meeting, 2005.",
    "P. E. McKenney and J. D. Slingwine, \"Read-copy update: Using execution history to solve concurrency problems,\" in Proc. PDCS, 1998, pp. 509-518.",
    "J. Axboe, \"Efficient IO with io_uring,\" kernel.dk, 2019. https://kernel.dk/io_uring.pdf",
    "J. L. Hennessy and D. A. Patterson, Computer Architecture: A Quantitative Approach, 6th ed. Morgan Kaufmann, 2017.",
    "D. J. Sorin, M. D. Hill and D. A. Wood, A Primer on Memory Consistency and Cache Coherence, 2nd ed. Morgan & Claypool, 2020.",
    "G. M. Amdahl, \"Validity of the single processor approach to achieving large scale computing capabilities,\" in Proc. AFIPS Spring Joint Computer Conference, 1967, pp. 483-485.",
    "J. D. C. Little, \"A proof for the queuing formula L = lambda W,\" Operations Research, vol. 9, no. 3, pp. 383-387, 1961.",
    "D. B. Kirk and W. W. Hwu, Programming Massively Parallel Processors: A Hands-on Approach, 4th ed. Morgan Kaufmann, 2022.",
    "Arm Ltd., Arm Cortex-A76 Core Technical Reference Manual, revision r4p1.",
    "Arm Ltd., Arm Architecture Reference Manual for A-profile Architecture (ARMv8.1 LSE, CRC32 and Advanced SIMD extensions).",
    "Raspberry Pi Ltd., \"Raspberry Pi 5 product brief\" and \"RP1 peripherals\" documentation, 2023-2024.",
    "B. F. Cooper, A. Silberstein, E. Tam, R. Ramakrishnan and R. Sears, \"Benchmarking cloud serving systems with YCSB,\" in Proc. ACM SoCC, 2010, pp. 143-154.",
    "Redis Ltd., \"RESP protocol specification,\" https://redis.io/docs/latest/develop/reference/protocol-spec/",
    "J. M. Mellor-Crummey and M. L. Scott, \"Algorithms for scalable synchronization on shared-memory multiprocessors,\" ACM Transactions on Computer Systems, vol. 9, no. 1, pp. 21-65, 1991.",
]

APPENDIX = [
    ("h3", "A.1 Repository layout"),
    ("table", "Table A.1", "Where the code and data of this project live (branch rpi5-kvpi)",
     ["Path", "Contents"],
     [["rpi/kvpi/engine.c, engine.h", "Storage engine: slab arena, index, expiry, LRU"],
      ["rpi/kvpi/store.h, proto.h", "Stripes, seqlocks, QSBR, command execution, batch executor, RESP parser"],
      ["rpi/kvpi/server_uring.c", "io_uring worker event loop (v2 onwards)"],
      ["rpi/kvpi/server.c, server_mt.c", "v0 single-threaded epoll server; v1 multi-core epoll server"],
      ["rpi/kvpi/objects.c", "Lists, hashes, sets, sorted sets"],
      ["rpi/kvpi/frozen_v4, frozen_v6", "Frozen sources of earlier versions"],
      ["rpi/kvpi/test_engine.c, test_features.c, difftest.py, stress_mt.py", "Correctness tests"],
      ["rpi/bench/hw_probe.c", "Hardware probe"],
      ["rpi/bench/kvload.c", "Load generator"],
      ["rpi/bench/*.sh", "Benchmark harness scripts"],
      ["rpi/results.md, rpi/results/", "Append-only results log (Entries P1 to P12) and raw CSV data"]],
     [2.8, 3.6]),
    ("h3", "A.2 Building and running"),
    ("p", "On the Raspberry Pi: make -C rpi/kvpi v6 builds the server; rpi/kvpi/build/v6/kvpi-server-uring -p 7777 -c 0,1,2,3 starts four workers pinned to cpu0 to cpu3, and -c 1,2,3 leaves cpu0 to the network card. Options -x <MiB> -e lru set a memory limit with LRU eviction. kvload -h <host> -p 7777 -t <threads> -c <connections per thread> -P 16 -r 100000 -d 32 runs a pipelined GET benchmark. The scripts in rpi/bench reproduce every table in Chapter 6."),
    ("h3", "A.3 Direct Ethernet link and the live client"),
    ("p", "The Pi keeps a dedicated NetworkManager profile, pc-direct, for the cable to the laptop: eth0 gets the fixed address 169.254.194.68/16 on every boot, with no default route and no DNS, so it never takes over from WiFi. The laptop's Ethernet adapter uses its automatic link-local address in the same 169.254.0.0/16 range, so no router or DHCP server is needed."),
    ("p", "rpi/client/kv_live.py is a demonstration client for the laptop. It can start any of the six servers on the Pi over SSH on a chosen number of cores (taken from cpu3 downwards so that cpu0 stays with the network interrupts), optionally load the remaining cores with background work, then send GET/SET traffic from several processes with a chosen mix, pipeline depth, key skew and value size, and draw requests per second, p50 and p99 latency and the server's CPU use in real time. Example: python kv_live.py --server kvpi --cores 2 --busy --pipeline 16."),
]
