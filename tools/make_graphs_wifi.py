"""Entry 8 graphs: all three systems behind the same WiFi co-processor (laptop -> WiFi -> ESP8266
-> SPI -> ESP32), requests placed from the laptop by tools/loadgen.py.
  ours_single : our cache, "network" design (one loop on core 1)
  ours_owner  : our cache, "no-network" design (owner-based shards on both cores)
  microredis  : upstream microredis on MicroPython, same link
Writes docs/graphs/wifi_*.png. Usage: python tools/make_graphs_wifi.py"""
import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "docs" / "graphs"
OUT.mkdir(parents=True, exist_ok=True)

# reference palette (dataviz skill, light): categorical slots in fixed order, text/surface tokens
S1, S2, S3 = "#2a78d6", "#eb6834", "#1baf7a"
SURF, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
plt.rcParams.update({
    "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "text.color": INK, "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True, "lines.linewidth": 2,
})
SYSTEMS = [("ours_single", "ours, network design (1 loop)", S1),
           ("ours_owner", "ours, no-network design (owner, 2 cores)", S3),
           ("microredis", "microredis (MicroPython)", S2)]
NOTE = "All requests from the laptop over WiFi -> ESP8266 -> SPI -> ESP32. 90 % GET / 10 % SET, 16 B keys, 32 B values."


def load(label):
    f = RES / f"entry8_load_{label}.jsonl"
    if not f.exists():
        return {}
    return {r["scenario"]: r for r in (json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip())}


data = {lab: load(lab) for lab, _, _ in SYSTEMS}


def finish(fig, ax, name, legend_loc="upper left"):
    ax.legend(frameon=False, loc=legend_loc)
    fig.text(0.01, 0.01, NOTE, fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(OUT / name, dpi=130)
    plt.close(fig)


# 1. requests/s over time, steady load
fig, ax = plt.subplots(figsize=(11, 4.4))
for lab, name, col in SYSTEMS:
    r = data[lab].get("steady_4clients")
    if not r:
        continue
    tl = r["timeline_rps"]
    ax.plot(range(1, len(tl) + 1), tl, color=col, label=f"{name}: mean {r['rps']:,.0f}/s")
ax.set_xlabel("time (s)")
ax.set_ylabel("requests per second")
ax.set_ylim(bottom=0)
ax.set_title("Requests per second over time: 4 clients, 1 request in flight each, 60 s", loc="left")
finish(fig, ax, "wifi_1_throughput_over_time.png", "center right")

# 2. ramp: 1 -> 2 -> 4 clients, one timeline
fig, ax = plt.subplots(figsize=(11, 4.4))
step = None
for lab, name, col in SYSTEMS:
    r = data[lab].get("ramp")
    if not r:
        continue
    step = r["step_seconds"]
    tl = r["timeline_rps"]
    ax.plot(range(1, len(tl) + 1), tl, color=col, label=name)
if step:
    for i, n in enumerate((1, 2, 4)):
        if i:
            ax.axvline(i * step + 0.5, color=INK2, linewidth=1, linestyle=(0, (4, 3)))
        ax.text(i * step + step / 2, ax.get_ylim()[1] * 0.97, f"{n} client{'s' if n > 1 else ''}", ha="center",
                va="top", color=INK2, fontsize=9)
ax.set_xlabel("time (s)")
ax.set_ylabel("requests per second")
ax.set_ylim(bottom=0)
ax.set_title("Requests per second over time while clients are added (1 -> 2 -> 4)", loc="left")
finish(fig, ax, "wifi_2_ramp_over_time.png", "center left")

# 3. throughput vs clients
fig, ax = plt.subplots(figsize=(8, 4.4))
for lab, name, col in SYSTEMS:
    r = data[lab].get("ramp")
    if not r:
        continue
    xs = [s["clients"] for s in r["steps"]]
    ys = [s["rps"] for s in r["steps"]]
    ax.plot(xs, ys, color=col, marker="o", markersize=8, label=name)
    ax.annotate(f"{ys[-1]:,.0f}", (xs[-1], ys[-1]), textcoords="offset points", xytext=(8, 0), va="center",
                fontsize=9, color=INK)
ax.set_xticks([1, 2, 4])
ax.set_xlabel("concurrent clients")
ax.set_ylabel("requests per second")
ax.set_ylim(bottom=0)
ax.set_title("Throughput vs number of clients", loc="left")
finish(fig, ax, "wifi_3_throughput_vs_clients.png")

# 4. latency CDF (steady run)
fig, ax = plt.subplots(figsize=(10, 4.4))
qs = list(range(1, 100))
for lab, name, col in SYSTEMS:
    r = data[lab].get("steady_4clients")
    if not r:
        continue
    ax.plot([v / 1000 for v in r["lat_cdf_us"]], qs, color=col,
            label=f"{name}: p50 {r['lat_p50_us'] / 1000:.1f} ms, p99 {r['lat_p99_us'] / 1000:.0f} ms")
ax.set_xscale("log")
ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
ax.set_xlabel("latency per request (ms, log scale)")
ax.set_ylabel("% of requests at or below")
ax.set_ylim(0, 100)
ax.set_title("Latency distribution (CDF), 4 clients", loc="left")
finish(fig, ax, "wifi_4_latency_cdf.png", "lower right")

# 5. pipelined throughput over time
fig, ax = plt.subplots(figsize=(11, 4.4))
for lab, name, col in SYSTEMS:
    r = data[lab].get("pipelined_4x16")
    if not r:
        continue
    tl = r["timeline_rps"]
    ax.plot(range(1, len(tl) + 1), tl, color=col, label=f"{name}: mean {r['rps']:,.0f}/s")
ax.set_xlabel("time (s)")
ax.set_ylabel("requests per second")
ax.set_ylim(bottom=0)
ax.set_title("Pipelined: 4 clients x 16 requests in flight (microredis cannot pipeline)", loc="left")
finish(fig, ax, "wifi_5_pipelined_over_time.png", "center right")
print("wrote", sorted(p.name for p in OUT.glob("wifi_*.png")))
