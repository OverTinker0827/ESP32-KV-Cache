# Black-and-white versions of the report figures, for grayscale printing. Same data, sizes and file names as
# make_figs.py, written to fig_bw/. Series are told apart by fill (black / white / grey), hatching, line style
# and marker shape instead of colour. Numbers come from rpi/results.md (entries P1-P12).
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fig_bw")
os.makedirs(OUT, exist_ok=True)
K, DK, MID, LT, WHITE = "#000000", "#404040", "#8a8a8a", "#d0d0d0", "#ffffff"
plt.rcParams.update({
    "font.family": "Times New Roman", "font.size": 11, "axes.edgecolor": K,
    "axes.labelcolor": K, "xtick.color": K, "ytick.color": K, "text.color": K,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": "#cccccc", "grid.linewidth": 0.6, "grid.linestyle": ":", "axes.axisbelow": True,
    "hatch.linewidth": 0.8, "savefig.dpi": 220, "savefig.bbox": "tight"})
# the three servers on every chart: kvpi solid black, Redis white with diagonal hatching, Valkey grey with dots
SRV = {"kvpi": dict(color=K, hatch=""), "redis": dict(color=WHITE, hatch="///"), "valkey": dict(color=LT, hatch="...")}
LINE = {"kvpi": dict(marker="o"), "redis": dict(marker="s"), "valkey": dict(marker="^")}


def save(fig, name):
    fig.savefig(os.path.join(OUT, name))
    plt.close(fig)


def hbar(name, labels, vals, fmt, xlabel, hi=("kvpi",), h=None):
    """Highlighted bars (ours) solid black; the others light grey with hatching."""
    h = h or 0.42 * len(labels) + 0.8
    fig, ax = plt.subplots(figsize=(6.4, h))
    y = list(range(len(labels)))[::-1]
    for yi, l, v in zip(y, labels, vals):
        mine = any(k in l for k in hi)
        ax.barh(yi, v, color=K if mine else WHITE, hatch="" if mine else "///", height=0.62, edgecolor=K, linewidth=0.8)
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.grid(axis="y", visible=False)
    m = max(vals)
    for yi, v in zip(y, vals):
        ax.text(v + m * 0.01, yi, fmt(v), va="center", fontsize=10)
    ax.set_xlim(0, m * 1.18)
    ax.set_xlabel(xlabel)
    save(fig, name)


# Fig 2.1 memory hierarchy latency
fig, ax = plt.subplots(figsize=(6.4, 2.8))
lv = ["L1 (64 KiB)", "L2 (512 KiB)", "L3 (2 MiB)", "DRAM"]
ns = [1.67, 4.8, 17.5, 113]
for i, v in enumerate(ns):
    ax.bar(i, v, width=0.55, color=WHITE if i == 3 else MID, hatch="xx" if i == 3 else "", edgecolor=K, linewidth=0.8)
    ax.text(i, v * 1.12, f"{v:g} ns", ha="center", fontsize=10)
ax.set_xticks(range(4))
ax.set_xticklabels(lv)
ax.set_yscale("log")
ax.set_ylabel("Load latency (ns, log scale)")
ax.set_ylim(1, 300)
ax.grid(axis="x", visible=False)
save(fig, "f_memlat.png")

# Fig 2.2 shared atomic counter
fig, ax = plt.subplots(figsize=(6.4, 2.8))
th, mops = [1, 2, 3, 4], [184.5, 35.7, 35.7, 35.3]
ax.plot(th, mops, color=K, lw=2, marker="o", ms=8, markerfacecolor=WHITE, markeredgewidth=1.5)
for t, v in zip(th, mops):
    off = (12, 4) if t == 1 else (14, 8) if t == 2 else (0, 9)
    ax.annotate(f"{v} M/s", (t, v), textcoords="offset points", xytext=off, ha="left" if t <= 2 else "center", fontsize=10)
ax.set_xticks(th)
ax.set_xlabel("Threads incrementing one shared cache line")
ax.set_ylabel("Total fetch_add (M ops/s)")
ax.set_ylim(0, 225)
save(fig, "f_atomics.png")

# Fig 6.1 optimisation ladder (single series: all black)
steps = ["v2 io_uring", "v3a -O3 -mcpu=cortex-a76", "v3b + CRC32C hash", "v3c + fast RESP parser",
         "v3d + batched prefetch", "+ conntrack bypass (OS)", "+ skb_defer_max=0 (OS)", "+ multishot recv (v4)"]
vals = [1229154, 1230527, 1263682, 1528614, 1761018, 1838545, 1902103, 1968763]
hbar("f_ladder.png", steps, [v / 1e6 for v in vals], lambda v: f"{v:.2f} M",
     "GET ops/s on 1 server core, pipeline depth 16 (millions)", hi=("",), h=3.9)

# Fig 6.2 scaling 1 -> 2 cores
fig, ax = plt.subplots(figsize=(6.4, 3.0))
srv = ["Redis 8.12", "Valkey 9.2.1", "Dragonfly 2.1", "kvpi v2"]
one = [149463, 149465, 124453, 169630]
two = [161862, 163162, 209012, 356495]
x = list(range(len(srv)))
w = 0.36
ax.bar([i - w / 2 for i in x], [v / 1e3 for v in one], w, color=WHITE, hatch="///", label="1 server core", edgecolor=K, linewidth=0.8)
ax.bar([i + w / 2 for i in x], [v / 1e3 for v in two], w, color=K, label="2 server cores", edgecolor=K, linewidth=0.8)
for i in x:
    ax.text(i + w / 2, two[i] / 1e3 + 6, f"{two[i] / one[i]:.2f}x", ha="center", fontsize=10)
ax.set_xticks(x)
ax.set_xticklabels(srv)
ax.set_ylabel("GET ops/s (thousands), P=1")
ax.grid(axis="x", visible=False)
ax.legend(frameon=False, loc="upper left")
ax.set_ylim(0, 400)
save(fig, "f_scaling.png")

# Fig 6.3 CPU per request
hbar("f_cpureq.png", ["kvpi v5", "Redis 8.12", "Dragonfly 2.1", "Valkey 9.2.1", "KeyDB 6.3.4", "Garnet 2.2.14"],
     [4.81, 6.69, 8.78, 11.19, 11.4, 24.0], lambda v: f"{v:.2f} µs",
     "Server CPU time per request (µs), lower is better")

# Fig 6.4 workloads vs best baseline (single series)
wl = ["mix 90/10, P=16", "Zipf 0.99 90/10, P=16", "10 M keys, P=16", "mix 90/10, P=1",
      "1 KiB values, P=1", "1000 connections, P=1", "16 KiB values, P=1 (v6)"]
k = [3495275, 3962794, 3071764, 412829, 359668, 232891, 74600]
b = [1426751, 1460175, 1557108, 208200, 172226, 140742, 56322]
hbar("f_workloads.png", wl, [a / c for a, c in zip(k, b)], lambda v: f"{v:.2f}x",
     "kvpi throughput / best baseline in that workload (2+2 split)", hi=("",), h=3.5)

# Fig 6.5 Ethernet, two panels
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.0, 3.3), gridspec_kw={"width_ratios": [4, 3]})
panels = [
    (a1, ["GET", "SET", "1 KiB", "1000 conn"], [218258, 160586, 120208, 153092], [203108, 158682, 122489, 153822],
     [204654, 159518, 122312, 155662], 1e3, "Unpipelined (P=1): thousands ops/s", 260),
    (a2, ["GET", "SET", "Zipf 90/10"], [1976814, 1549836, 1998560], [1023614, 1032532, 1588077],
     [1089684, 830562, 1339434], 1e6, "Pipelined (P=16): millions ops/s", 2.4)]
w = 0.27
for ax, wls, kv, rd, vk, sc, title, top in panels:
    x = list(range(len(wls)))
    for off, data, s, lab in [(-w, kv, "kvpi", "kvpi v6, 3 workers (cpu1-3)"), (0, rd, "redis", "Redis 8.12, 4 cores"),
                              (w, vk, "valkey", "Valkey 9.2.1, 4 cores")]:
        ax.bar([i + off for i in x], [v / sc for v in data], w, label=lab, edgecolor=K, linewidth=0.8, **SRV[s])
    ax.set_xticks(x)
    ax.set_xticklabels(wls, fontsize=10)
    ax.set_title(title, fontsize=10.5)
    ax.grid(axis="x", visible=False)
    ax.set_ylim(0, top)
h, l = a1.get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=9.5, bbox_to_anchor=(0.5, -0.06))
fig.tight_layout(rect=(0, 0.06, 1, 1))
save(fig, "f_ethernet.png")

# Fig 6.6 CPU per request over Ethernet
hbar("f_eth_cpu.png", ["kvpi v6 (3 cores)", "Redis 8.12 (4 cores)", "Valkey 9.2.1 (4 cores)"],
     [7.66, 13.09, 18.85], lambda v: f"{v:.2f} µs", "Server CPU per request over Ethernet, GET P=1 (µs)")

# Fig 6.7 cores, idle (solid) vs busy (dashed): servers by marker shape and grey level
sys.path.insert(0, HERE)
import p12
d12 = p12.load()
shade = {"kvpi6": K, "redis": DK, "valkey": MID}
mk = {"kvpi6": "o", "redis": "s", "valkey": "^"}
fig, axs = plt.subplots(1, 2, figsize=(7.0, 3.4))
for ax, wkey, sc, title in ((axs[0], "mix90_P1", 1e3, "mix 90/10, P=1 (thousands ops/s)"),
                            (axs[1], "mix90_P16", 1e6, "mix 90/10, P=16 (millions ops/s)")):
    for s in p12.SERVERS:
        for mode, ls in (("idle", "-"), ("busy", "--")):
            xs = [c for c in (1, 2, 3, 4) if (c, mode, s, wkey) in d12]
            if not xs:
                continue
            ys = [d12[(c, mode, s, wkey)]["ops"] / sc for c in xs]
            ax.plot(xs, ys, ls=ls, marker=mk[s], ms=6.5, lw=1.8 if mode == "idle" else 1.4, color=shade[s],
                    markerfacecolor=shade[s] if mode == "idle" else WHITE, markeredgecolor=shade[s], markeredgewidth=1.3,
                    label=f"{p12.NAMES[s]}, other cores {mode}")
    ax.set_xticks([1, 2, 3, 4])
    ax.set_xlabel("server cores")
    ax.set_title(title, fontsize=10.5)
    ax.set_ylim(bottom=0)
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=8.8, bbox_to_anchor=(0.5, -0.1))
fig.tight_layout(rect=(0, 0.08, 1, 1))
save(fig, "f_cores_busy.png")

# Fig 6.8 background-load A/B
hbar("f_hog_ab.png",
     ["no background load", "CPU-only load on cpu0,1,2", "memory load on cpu0", "memory load on cpu1,2",
      "memory load on cpu0,1,2"],
     [154812 / 1e3, 154593 / 1e3, 118196 / 1e3, 51855 / 1e3, 42306 / 1e3], lambda v: f"{v:.0f} k",
     "kvpi on 1 core (cpu3), unpipelined GET (thousands ops/s)", hi=("no ", "CPU-only"), h=2.6)


# ---------- diagrams: black outlines, white or light-grey fills ----------
def box(ax, x, y, w, h, text, fc=WHITE, ls="-", fs=10, bold=False, lw=1.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=K, lw=lw, ls=ls))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, weight="bold" if bold else "normal")


def arrow(ax, a, b):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=11, color=K, lw=1.1))


# Fig 4.1 architecture
fig, ax = plt.subplots(figsize=(7.2, 5.6))
ax.set_xlim(0, 10); ax.set_ylim(0, 8.2); ax.axis("off")
box(ax, 0.3, 7.2, 9.4, 0.7, "Clients (kvload, redis-cli) over TCP, RESP protocol", fc="#eeeeee")
box(ax, 0.3, 6.1, 9.4, 0.7, "Linux kernel: NIC or loopback, TCP; SO_REUSEPORT spreads connections over the workers", fc="#eeeeee", fs=9.5)
for i in range(4):
    x0 = 0.3 + i * 2.43
    box(ax, x0, 3.9, 2.1, 1.8, f"Worker {i}\npinned to cpu{i}\n\nio_uring ring\nmultishot recv\nbatch parse + prefetch", fs=9, lw=1.6)
    arrow(ax, (x0 + 1.05, 6.1), (x0 + 1.05, 5.72))
    arrow(ax, (x0 + 1.05, 3.9), (x0 + 1.05, 3.32))
box(ax, 0.3, 1.6, 9.4, 1.7, "", fc="#e2e2e2", lw=1.6)
ax.text(5, 3.05, "Shared store (one address space, every worker can serve every key)", ha="center", fontsize=10, weight="bold")
for j in range(8):
    box(ax, 0.55 + j * 1.13, 2.05, 0.95, 0.75, f"stripes\n{j * 8}-{j * 8 + 7}", fs=8)
ax.text(5, 1.78, "64 stripes: seqlock word (own cache line) + open-addressing index + slab arena", ha="center", fontsize=9)
box(ax, 0.3, 0.3, 4.5, 0.95, "QSBR reclamation\n(old index tables, large-value blobs)", ls="--", fs=9)
box(ax, 5.2, 0.3, 4.5, 0.95, "Expiry sweep + approximate LRU\n(run by each worker in its loop)", ls="--", fs=9)
save(fig, "f_arch.png")

# Fig 4.3 request pipeline
fig, ax = plt.subplots(figsize=(7.2, 2.2))
ax.set_xlim(0, 10.4); ax.set_ylim(0, 2.4); ax.axis("off")
st = ["multishot\nrecv", "parse up to\n64 cmds", "hash keys\n(CRC32C)", "prefetch\nstripe+slot",
      "prefetch\nentries", "execute\nin order", "one submit,\nall replies"]
for i, s in enumerate(st):
    box(ax, 0.1 + i * 1.47, 0.9, 1.3, 1.1, s, fc="#e2e2e2" if i in (3, 4) else WHITE, fs=8.5)
    if i:
        arrow(ax, (0.1 + i * 1.47 - 0.17, 1.45), (0.1 + i * 1.47 - 0.01, 1.45))
ax.text(5.2, 0.4, "One loop pass = one io_uring_submit_and_wait; the DRAM misses of the whole batch overlap", ha="center", fontsize=9)
save(fig, "f_pipeline.png")

# Fig 4.2 seqlock
fig, ax = plt.subplots(figsize=(7.2, 2.6))
ax.set_xlim(0, 10); ax.set_ylim(0, 3); ax.axis("off")
ax.text(0.1, 2.38, "Writer (SET)", fontsize=10, weight="bold")
ax.text(0.1, 0.98, "Reader (GET)", fontsize=10, weight="bold")
for x0, w, t in [(1.8, 1.7, "CAS seq\neven -> odd"), (3.6, 2.2, "modify index\nand entry"), (5.9, 1.7, "seq = even + 2\n(release)")]:
    box(ax, x0, 2.05, w, 0.8, t, fc="#e2e2e2", fs=9)
for x0, w, t in [(1.8, 1.7, "load seq\n(acquire)"), (3.6, 2.2, "lookup, copy value\ninto reply buffer"),
                 (5.9, 1.7, "re-check seq:\nsame -> done"), (7.7, 2.1, "changed -> undo\nreply, retry")]:
    box(ax, x0, 0.65, w, 0.8, t, fs=9)
ax.text(5, 0.15, "Readers never write a shared cache line; only a writer moves the stripe's line between cores (~145 ns)", ha="center", fontsize=9)
save(fig, "f_seqlock.png")
print("ok")
