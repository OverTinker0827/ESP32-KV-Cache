# Figures for the PAGP report. All numbers come from rpi/results.md (entries P1-P11).
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fig")
os.makedirs(OUT, exist_ok=True)
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
GRAY, GRAY2, INK, INK2 = "#b9b8b3", "#8d8c87", "#0b0b0b", "#52514e"
plt.rcParams.update({
    "font.family": "Times New Roman", "font.size": 11, "axes.edgecolor": INK2,
    "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": "#e6e5e0", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "savefig.dpi": 220, "savefig.bbox": "tight"})


def save(fig, name):
    fig.savefig(os.path.join(OUT, name))
    plt.close(fig)


def hbar(name, labels, vals, fmt, xlabel, hi=("kvpi",), h=None):
    h = h or 0.42 * len(labels) + 0.8
    fig, ax = plt.subplots(figsize=(6.4, h))
    cols = [BLUE if any(k in l for k in hi) else GRAY for l in labels]
    y = list(range(len(labels)))[::-1]
    ax.barh(y, vals, color=cols, height=0.62, edgecolor="white", linewidth=1.5)
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.grid(axis="y", visible=False)
    m = max(vals)
    for yi, v in zip(y, vals):
        ax.text(v + m * 0.01, yi, fmt(v), va="center", fontsize=10, color=INK)
    ax.set_xlim(0, m * 1.18)
    ax.set_xlabel(xlabel)
    save(fig, name)


# memory hierarchy latency (P1 hardware probe)
fig, ax = plt.subplots(figsize=(6.4, 2.8))
lv = ["L1 (64 KiB)", "L2 (512 KiB)", "L3 (2 MiB)", "DRAM"]
ns = [1.67, 4.8, 17.5, 113]
ax.bar(lv, ns, color=[BLUE, BLUE, BLUE, ORANGE], width=0.55, edgecolor="white")
ax.set_yscale("log")
ax.set_ylabel("Load latency (ns, log scale)")
for i, v in enumerate(ns):
    ax.text(i, v * 1.12, f"{v:g} ns", ha="center", fontsize=10)
ax.set_ylim(1, 300)
ax.grid(axis="x", visible=False)
save(fig, "f_memlat.png")

# shared atomic counter scaling (P1)
fig, ax = plt.subplots(figsize=(6.4, 2.8))
th = [1, 2, 3, 4]
mops = [184.5, 35.7, 35.7, 35.3]
ax.plot(th, mops, color=BLUE, lw=2, marker="o", ms=8)
for t, v in zip(th, mops):
    ax.annotate(f"{v} M/s", (t, v), textcoords="offset points", xytext=(0, 9), ha="center", fontsize=10)
ax.set_xticks(th)
ax.set_xlabel("Threads incrementing one shared cache line")
ax.set_ylabel("Total fetch_add (M ops/s)")
ax.set_ylim(0, 215)
save(fig, "f_atomics.png")

# optimisation ladder, 1 core GET P=16 (P5 + P6, kvload harness)
steps = ["v2 io_uring", "v3a -O3 -mcpu=cortex-a76", "v3b + CRC32C hash", "v3c + fast RESP parser",
         "v3d + batched prefetch", "+ conntrack bypass (OS)", "+ skb_defer_max=0 (OS)", "+ multishot recv (v4)"]
vals = [1229154, 1230527, 1263682, 1528614, 1761018, 1838545, 1902103, 1968763]
hbar("f_ladder.png", steps, [v / 1e6 for v in vals], lambda v: f"{v:.2f} M",
     "GET ops/s on 1 server core, pipeline depth 16 (millions)", hi=("",), h=3.9)

# scaling 1 -> 2 cores, GET P=1 (P4)
fig, ax = plt.subplots(figsize=(6.4, 3.0))
srv = ["Redis 8.12", "Valkey 9.2.1", "Dragonfly 2.1", "kvpi v2"]
one = [149463, 149465, 124453, 169630]
two = [161862, 163162, 209012, 356495]
x = list(range(len(srv)))
w = 0.36
ax.bar([i - w / 2 for i in x], [v / 1e3 for v in one], w, color=GRAY2, label="1 server core", edgecolor="white", linewidth=1.5)
ax.bar([i + w / 2 for i in x], [v / 1e3 for v in two], w, color=BLUE, label="2 server cores", edgecolor="white", linewidth=1.5)
for i in x:
    ax.text(i + w / 2, two[i] / 1e3 + 6, f"{two[i] / one[i]:.2f}x", ha="center", fontsize=10)
ax.set_xticks(x)
ax.set_xticklabels(srv)
ax.set_ylabel("GET ops/s (thousands), P=1")
ax.grid(axis="x", visible=False)
ax.legend(frameon=False, loc="upper left")
ax.set_ylim(0, 400)
save(fig, "f_scaling.png")

# CPU per request, 2+2 GET P=1 (P8)
hbar("f_cpureq.png", ["kvpi v5", "Redis 8.12", "Dragonfly 2.1", "Valkey 9.2.1", "KeyDB 6.3.4", "Garnet 2.2.14"],
     [4.81, 6.69, 8.78, 11.19, 11.4, 24.0], lambda v: f"{v:.2f} µs",
     "Server CPU time per request (µs), lower is better")

# workloads vs best baseline (P9; 16 KiB from P10 v6)
wl = ["mix 90/10, P=16", "Zipf 0.99 90/10, P=16", "10 M keys, P=16", "mix 90/10, P=1",
      "1 KiB values, P=1", "1000 connections, P=1", "16 KiB values, P=1 (v6)"]
k = [3495275, 3962794, 3071764, 412829, 359668, 232891, 74600]
b = [1426751, 1460175, 1557108, 208200, 172226, 140742, 56322]
hbar("f_workloads.png", wl, [a / c for a, c in zip(k, b)], lambda v: f"{v:.2f}x",
     "kvpi throughput / best baseline in that workload (2+2 split)", hi=("",), h=3.5)

# Ethernet round 3 (P11)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.0, 3.3), gridspec_kw={"width_ratios": [4, 3]})
panels = [
    (a1, ["GET", "SET", "1 KiB", "1000 conn"], [218258, 160586, 120208, 153092], [203108, 158682, 122489, 153822],
     [204654, 159518, 122312, 155662], 1e3, "Unpipelined (P=1): thousands ops/s", 260),
    (a2, ["GET", "SET", "Zipf 90/10"], [1976814, 1549836, 1998560], [1023614, 1032532, 1588077],
     [1089684, 830562, 1339434], 1e6, "Pipelined (P=16): millions ops/s", 2.4)]
w = 0.27
for ax, wls, kv, rd, vk, sc, title, top in panels:
    x = list(range(len(wls)))
    for off, data, c, lab in [(-w, kv, BLUE, "kvpi v6, 3 workers (cpu1-3)"), (0, rd, ORANGE, "Redis 8.12, 4 cores"),
                              (w, vk, AQUA, "Valkey 9.2.1, 4 cores")]:
        ax.bar([i + off for i in x], [v / sc for v in data], w, color=c, label=lab, edgecolor="white", linewidth=1.2)
    ax.set_xticks(x)
    ax.set_xticklabels(wls, fontsize=10)
    ax.set_title(title, fontsize=10.5)
    ax.grid(axis="x", visible=False)
    ax.set_ylim(0, top)
h, l = a1.get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=9.5, bbox_to_anchor=(0.5, -0.06))
fig.tight_layout(rect=(0, 0.06, 1, 1))
save(fig, "f_ethernet.png")

# CPU per request over Ethernet, GET P=1 (P11)
hbar("f_eth_cpu.png", ["kvpi v6 (3 cores)", "Redis 8.12 (4 cores)", "Valkey 9.2.1 (4 cores)"],
     [7.66, 13.09, 18.85], lambda v: f"{v:.2f} µs", "Server CPU per request over Ethernet, GET P=1 (µs)")


# Entry P12: throughput vs server cores, other cores idle or busy (Ethernet)
try:
    import p12
    d12 = p12.load()
except Exception:
    d12 = {}
if d12:
    cols = {"kvpi6": BLUE, "redis": ORANGE, "valkey": AQUA}
    fig, axs = plt.subplots(1, 2, figsize=(7.0, 3.4))
    for ax, w, sc, title in ((axs[0], "mix90_P1", 1e3, "mix 90/10, P=1 (thousands ops/s)"),
                             (axs[1], "mix90_P16", 1e6, "mix 90/10, P=16 (millions ops/s)")):
        for s in p12.SERVERS:
            for mode, ls, mk in (("idle", "-", "o"), ("busy", "--", "s")):
                xs = [c for c in (1, 2, 3, 4) if (c, mode, s, w) in d12]
                if not xs:
                    continue
                ys = [d12[(c, mode, s, w)]["ops"] / sc for c in xs]
                ax.plot(xs, ys, ls=ls, marker=mk, ms=6, lw=2 if mode == "idle" else 1.5, color=cols[s],
                        label=f"{p12.NAMES[s]}, other cores {mode}")
        ax.set_xticks([1, 2, 3, 4])
        ax.set_xlabel("server cores")
        ax.set_title(title, fontsize=10.5)
        ax.set_ylim(bottom=0)
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=8.8, bbox_to_anchor=(0.5, -0.1))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    save(fig, "f_cores_busy.png")

# Entry P12 A/B: what kind of background load hurts (kvpi on cpu3, GET P=1)
hbar("f_hog_ab.png",
     ["no background load", "CPU-only load on cpu0,1,2", "memory load on cpu0", "memory load on cpu1,2",
      "memory load on cpu0,1,2"],
     [154812 / 1e3, 154593 / 1e3, 118196 / 1e3, 51855 / 1e3, 42306 / 1e3], lambda v: f"{v:.0f} k",
     "kvpi on 1 core (cpu3), unpipelined GET (thousands ops/s)", hi=("no ", "CPU-only"), h=2.6)


# ---------- diagrams ----------
def box(ax, x, y, w, h, text, fc="#eef4fc", ec=BLUE, fs=10, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=1.3))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=INK,
            weight="bold" if bold else "normal")


def arrow(ax, a, b, c=INK2):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=11, color=c, lw=1.2))


# system architecture
fig, ax = plt.subplots(figsize=(7.2, 5.6))
ax.set_xlim(0, 10)
ax.set_ylim(0, 8.2)
ax.axis("off")
box(ax, 0.3, 7.2, 9.4, 0.7, "Clients (kvload, redis-cli) over TCP, RESP protocol", fc="#f4f3ef", ec=GRAY2)
box(ax, 0.3, 6.1, 9.4, 0.7, "Linux kernel: NIC or loopback, TCP; SO_REUSEPORT spreads connections over the workers",
    fc="#f4f3ef", ec=GRAY2, fs=9.5)
for i in range(4):
    x0 = 0.3 + i * 2.43
    box(ax, x0, 3.9, 2.1, 1.8, f"Worker {i}\npinned to cpu{i}\n\nio_uring ring\nmultishot recv\nbatch parse + prefetch", fs=9)
    arrow(ax, (x0 + 1.05, 6.1), (x0 + 1.05, 5.72))
    arrow(ax, (x0 + 1.05, 3.9), (x0 + 1.05, 3.32))
box(ax, 0.3, 1.6, 9.4, 1.7, "", fc="#fdf0ea", ec=ORANGE)
ax.text(5, 3.05, "Shared store (one address space, every worker can serve every key)", ha="center", fontsize=10, weight="bold")
for j in range(8):
    box(ax, 0.55 + j * 1.13, 2.05, 0.95, 0.75, f"stripes\n{j * 8}-{j * 8 + 7}", fc="white", ec=ORANGE, fs=8)
ax.text(5, 1.78, "64 stripes: seqlock word (own cache line) + open-addressing index + slab arena", ha="center",
        fontsize=9, color=INK2)
box(ax, 0.3, 0.3, 4.5, 0.95, "QSBR reclamation\n(old index tables, large-value blobs)", fc="#eafaf3", ec=AQUA, fs=9)
box(ax, 5.2, 0.3, 4.5, 0.95, "Expiry sweep + approximate LRU\n(run by each worker in its loop)", fc="#eafaf3", ec=AQUA, fs=9)
save(fig, "f_arch.png")

# request pipeline inside a worker
fig, ax = plt.subplots(figsize=(7.2, 2.2))
ax.set_xlim(0, 10.4)
ax.set_ylim(0, 2.4)
ax.axis("off")
st = ["multishot\nrecv", "parse up to\n64 cmds", "hash keys\n(CRC32C)", "prefetch\nstripe+slot",
      "prefetch\nentries", "execute\nin order", "one submit,\nall replies"]
for i, s in enumerate(st):
    box(ax, 0.1 + i * 1.47, 0.9, 1.3, 1.1, s, fs=8.5)
    if i:
        arrow(ax, (0.1 + i * 1.47 - 0.17, 1.45), (0.1 + i * 1.47 - 0.01, 1.45))
ax.text(5.2, 0.4, "One loop pass = one io_uring_submit_and_wait; the DRAM misses of the whole batch overlap",
        ha="center", fontsize=9, color=INK2)
save(fig, "f_pipeline.png")

# seqlock read and write protocol
fig, ax = plt.subplots(figsize=(7.2, 2.6))
ax.set_xlim(0, 10)
ax.set_ylim(0, 3)
ax.axis("off")
ax.text(0.1, 2.38, "Writer (SET)", fontsize=10, weight="bold")
ax.text(0.1, 0.98, "Reader (GET)", fontsize=10, weight="bold")
for x0, w, t in [(1.8, 1.7, "CAS seq\neven -> odd"), (3.6, 2.2, "modify index\nand entry"), (5.9, 1.7, "seq = even + 2\n(release)")]:
    box(ax, x0, 2.05, w, 0.8, t, fc="#fdf0ea", ec=ORANGE, fs=9)
for x0, w, t in [(1.8, 1.7, "load seq\n(acquire)"), (3.6, 2.2, "lookup, copy value\ninto reply buffer"),
                 (5.9, 1.7, "re-check seq:\nsame -> done"), (7.7, 2.1, "changed -> undo\nreply, retry")]:
    box(ax, x0, 0.65, w, 0.8, t, fs=9)
ax.text(5, 0.15, "Readers never write a shared cache line; only a writer moves the stripe's line between cores (~145 ns)",
        ha="center", fontsize=9, color=INK2)
save(fig, "f_seqlock.png")
print("ok")
