# Figures for the IEEE paper: black-and-white, sized for one column (3.5 in) or two (7.16 in), 8 pt text.
# All numbers come from rpi/results.md (Entries P1-P12).
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figs")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(HERE, "..", "pagp_report"))
import p12  # noqa: E402

K, DK, MID, LT, W = "#000000", "#404040", "#8a8a8a", "#d4d4d4", "#ffffff"
COL, WIDE = 3.45, 7.0
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "Nimbus Roman", "Times"], "mathtext.fontset": "stix",
    "font.size": 8, "axes.labelsize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.5,
    "axes.edgecolor": K, "axes.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#bbbbbb", "grid.linewidth": 0.4, "grid.linestyle": ":", "axes.axisbelow": True,
    "hatch.linewidth": 0.6, "savefig.bbox": "tight", "savefig.pad_inches": 0.02, "pdf.fonttype": 42})
SRV = {"kvpi": dict(color=K, hatch=""), "redis": dict(color=W, hatch="////"), "valkey": dict(color=LT, hatch="....")}


def save(fig, name):
    fig.savefig(os.path.join(OUT, name + ".pdf"))
    fig.savefig(os.path.join(OUT, name + ".png"), dpi=300)
    plt.close(fig)


def hbar(name, labels, vals, fmt, xlabel, hi, h):
    fig, ax = plt.subplots(figsize=(COL, h))
    y = list(range(len(labels)))[::-1]
    for yi, l, v in zip(y, labels, vals):
        mine = hi(l)
        ax.barh(yi, v, color=K if mine else W, hatch="" if mine else "////", height=0.62, edgecolor=K, linewidth=0.6)
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.grid(axis="y", visible=False)
    m = max(vals)
    for yi, v in zip(y, vals):
        ax.text(v + m * 0.012, yi, fmt(v), va="center", fontsize=7)
    ax.set_xlim(0, m * 1.2)
    ax.set_xlabel(xlabel)
    save(fig, name)


# Fig: what each optimisation added (pipelined GET, one core)
steps = ["v2: io_uring", "+ -O3 -mcpu=cortex-a76", "+ CRC32C hash", "+ fast RESP parser", "+ batched prefetch",
         "+ conntrack bypass (OS)", "+ skb_defer_max=0 (OS)", "+ multishot receive"]
vals = [1229154, 1230527, 1263682, 1528614, 1761018, 1838545, 1902103, 1968763]
hbar("ladder", steps, [v / 1e6 for v in vals], lambda v: f"{v:.2f}", "Pipelined GET, one server core (million req/s)",
     lambda l: True, 2.15)

# Fig: CPU per request, 2 cores, unpipelined GET
hbar("cpureq", ["kvpi", "Redis 8.12", "memcached 1.6.45", "Dragonfly 2.1", "Valkey 9.2.1", "KeyDB 6.3.4", "Garnet 2.2.14"],
     [4.81, 6.69, 6.81, 8.78, 11.19, 11.4, 24.0], lambda v: f"{v:.1f}", "Server CPU per request (µs), lower is better",
     lambda l: l == "kvpi", 1.95)

# Fig: scaling 1 -> 2 cores
fig, ax = plt.subplots(figsize=(COL, 1.95))
srv = ["Redis", "Valkey", "Dragonfly", "kvpi"]
one = [149463, 149465, 124453, 169630]
two = [161862, 163162, 209012, 356495]
x = list(range(4))
w = 0.36
ax.bar([i - w / 2 for i in x], [v / 1e3 for v in one], w, color=W, hatch="////", edgecolor=K, linewidth=0.6, label="1 server core")
ax.bar([i + w / 2 for i in x], [v / 1e3 for v in two], w, color=K, edgecolor=K, linewidth=0.6, label="2 server cores")
for i in x:
    ax.text(i + w / 2, two[i] / 1e3 + 7, f"{two[i] / one[i]:.2f}x", ha="center", fontsize=7)
ax.set_xticks(x)
ax.set_xticklabels(srv)
ax.set_ylabel("GET, thousand req/s")
ax.set_ylim(0, 410)
ax.grid(axis="x", visible=False)
ax.legend(frameon=False, loc="upper left")
save(fig, "scaling")

# Fig: Ethernet, two panels (two-column figure). Bars: median of the six runs; whiskers: min and max.
import csv, glob, statistics  # noqa: E402
_runs = {}
for f in glob.glob(os.path.join(HERE, "..", "..", "rpi", "results", "eth_p11", "eth_p11[cde]_*.csv")):
    for r in csv.DictReader(open(f)):
        _runs.setdefault((r["server"], r["workload"]), []).append(float(r["ops"]))
SNAME = {"kvpi": "kvpi6nic", "redis": "redis", "valkey": "valkey"}
fig, (a1, a2) = plt.subplots(1, 2, figsize=(WIDE, 2.2), gridspec_kw={"width_ratios": [4, 3]})
panels = [
    (a1, ["GET", "SET", "mix 90/10", "1 KiB values", "1000 conns"], ["get_P1", "set_P1", "mix90_P1", "val1k_P1", "conn1000_P1"],
     1e3, "(a) Unpipelined, thousand req/s", 250),
    (a2, ["GET", "SET", "mix 90/10", "Zipf 90/10"], ["get_P16", "set_P16", "mix90_P16", "zipf90_P16"],
     1e6, "(b) Pipelined (P=16), million req/s", 2.3)]
w = 0.27
for ax, wls, keys, sc, title, top in panels:
    x = list(range(len(wls)))
    for off, s, lab in [(-w, "kvpi", "kvpi, 3 cores (cpu1-3)"), (0, "redis", "Redis 8.12, 4 cores"),
                        (w, "valkey", "Valkey 9.2.1, 4 cores")]:
        runs = [_runs[(SNAME[s], k)] for k in keys]
        med = [statistics.median(v) / sc for v in runs]
        err = [[m - min(v) / sc for m, v in zip(med, runs)], [max(v) / sc - m for m, v in zip(med, runs)]]
        ax.bar([i + off for i in x], med, w, label=lab, edgecolor=K, linewidth=0.6, **SRV[s])
        ax.errorbar([i + off for i in x], med, yerr=err, fmt="none", ecolor=MID if s == "kvpi" else K, elinewidth=0.7, capsize=1.6)
    ax.set_xticks(x)
    ax.set_xticklabels(wls)
    ax.set_title(title, fontsize=8)
    ax.grid(axis="x", visible=False)
    ax.set_ylim(0, top)
h, l = a1.get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.04))
fig.tight_layout(rect=(0, 0.07, 1, 1))
save(fig, "ethernet")

# Fig: server cores, other cores idle or busy (two-column figure)
d12 = p12.load()
shade = {"kvpi6": K, "redis": DK, "valkey": MID}
mk = {"kvpi6": "o", "redis": "s", "valkey": "^"}
fig, axs = plt.subplots(1, 2, figsize=(WIDE, 2.3))
for ax, wkey, sc, title in ((axs[0], "mix90_P1", 1e3, "(a) mix 90/10, unpipelined (thousand req/s)"),
                            (axs[1], "mix90_P16", 1e6, "(b) mix 90/10, pipelined (million req/s)")):
    for s in p12.SERVERS:
        for mode, ls in (("idle", "-"), ("busy", "--")):
            xs = [c for c in (1, 2, 3, 4) if (c, mode, s, wkey) in d12]
            ys = [d12[(c, mode, s, wkey)]["ops"] / sc for c in xs]
            lo = [y - d12[(c, mode, s, wkey)]["lo"] / sc for c, y in zip(xs, ys)]
            hi = [d12[(c, mode, s, wkey)]["hi"] / sc - y for c, y in zip(xs, ys)]
            ax.errorbar(xs, ys, yerr=[lo, hi], fmt="none", ecolor=shade[s], elinewidth=0.6, capsize=1.5, alpha=0.8)
            ax.plot(xs, ys, ls=ls, marker=mk[s], ms=4.5, lw=1.2, color=shade[s],
                    markerfacecolor=shade[s] if mode == "idle" else W, markeredgecolor=shade[s], markeredgewidth=0.9,
                    label=f"{'kvpi' if s == 'kvpi6' else p12.NAMES[s]}, others {mode}")
    ax.set_xticks([1, 2, 3, 4])
    ax.set_xlabel("server cores")
    ax.set_title(title, fontsize=8)
    ax.set_ylim(bottom=0)
h, l = axs[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.08))
fig.tight_layout(rect=(0, 0.12, 1, 1))
save(fig, "cores")

# Fig: what kind of background load hurts
hbar("hogab", ["no background load", "CPU-only, 3 cores", "memory copy, cpu0", "memory copy, 2 cores", "memory copy, 3 cores"],
     [154.812, 154.593, 118.196, 51.855, 42.306], lambda v: f"{v:.0f}", "kvpi on one core, unpipelined GET (thousand req/s)",
     lambda l: not l.startswith("memory"), 1.55)


# ---------- diagrams ----------
def box(ax, x, y, w_, h, text, fc=W, ls="-", fs=7, bold=False, lw=0.8):
    ax.add_patch(FancyBboxPatch((x, y), w_, h, boxstyle="round,pad=0.02,rounding_size=0.06", fc=fc, ec=K, lw=lw, ls=ls))
    ax.text(x + w_ / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, weight="bold" if bold else "normal")


def arrow(ax, a, b):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=7, color=K, lw=0.7))


# Fig 1: architecture (one column)
fig, ax = plt.subplots(figsize=(COL, 2.9))
ax.set_xlim(0, 10); ax.set_ylim(0, 8.3); ax.axis("off")
box(ax, 0.1, 7.45, 9.8, 0.7, "Clients (any Redis client), TCP", fc="#eeeeee", fs=6.5)
box(ax, 0.1, 6.4, 9.8, 0.7, "Linux TCP + SO_REUSEPORT: one socket per worker", fc="#eeeeee", fs=6.5)
for i in range(4):
    x0 = 0.1 + i * 2.5
    box(ax, x0, 4.05, 2.3, 1.95, f"Worker {i}\n\nio_uring\nloop", fs=6.3, lw=1.1)
    arrow(ax, (x0 + 1.15, 6.4), (x0 + 1.15, 6.02))
    arrow(ax, (x0 + 1.15, 4.05), (x0 + 1.15, 3.62))
box(ax, 0.1, 1.55, 9.8, 2.05, "", fc="#e4e4e4", lw=1.1)
ax.text(5, 3.25, "Shared store: 64 striped seqlocks", ha="center", fontsize=6.5, weight="bold")
for j in range(8):
    box(ax, 0.35 + j * 1.19, 2.15, 1.0, 0.75, f"S{j * 8}", fs=5.8)
ax.text(5, 1.8, "any worker serves any key", ha="center", fontsize=6.0, style="italic")
box(ax, 0.1, 0.1, 4.75, 1.05, "QSBR memory\nreclamation", ls="--", fs=6.2)
box(ax, 5.15, 0.1, 4.75, 1.05, "expiry sweep,\napproximate LRU", ls="--", fs=6.2)
save(fig, "arch")

# Fig 2: seqlock read and write (one column)
fig, ax = plt.subplots(figsize=(COL, 1.25))
ax.set_xlim(0, 10); ax.set_ylim(0, 3.1); ax.axis("off")
ax.text(0, 2.35, "SET", fontsize=7, weight="bold", va="center")
ax.text(0, 1.0, "GET", fontsize=7, weight="bold", va="center")
for x0, w_, t in [(1.0, 2.3, "CAS seq\neven to odd"), (3.45, 2.6, "modify index\nand entry"), (6.2, 2.4, "store seq+1\n(release)")]:
    box(ax, x0, 1.95, w_, 0.85, t, fc="#e4e4e4", fs=6.2)
for x0, w_, t in [(1.0, 2.3, "load seq\n(acquire)"), (3.45, 2.6, "look up, copy value\ninto the reply"), (6.2, 1.85, "same seq:\ndone"),
                  (8.15, 1.85, "changed:\nundo, retry")]:
    box(ax, x0, 0.55, w_, 0.85, t, fs=6.2)
ax.text(5, 0.12, "a reader never writes shared memory", ha="center", fontsize=6.2, style="italic")
save(fig, "seqlock")
print("ok:", sorted(os.listdir(OUT)))
