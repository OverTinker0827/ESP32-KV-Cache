"""Entry 8 graphs (PNG, docs/graphs/): the storage engine without network (Entry 7 data) and the
SPI link to the ESP8266. The WiFi comparison graphs are in tools/make_graphs_wifi.py. All numbers come from results/ files measured on 2026-11-25.
Usage: python tools/make_graphs.py"""
import json
import pathlib
import statistics as st

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "docs" / "graphs"
OUT.mkdir(parents=True, exist_ok=True)

# reference palette (dataviz skill, light mode): categorical slots in fixed order + text/surface tokens
S1, S2, S3 = "#2a78d6", "#eb6834", "#1baf7a"
SURF, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
plt.rcParams.update({
    "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "text.color": INK, "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True,
})


def jl(name):
    f = RES / name
    return [json.loads(l) for l in f.read_text(encoding="utf-8-sig").splitlines() if l.strip().startswith("{")]


def fmt(v):
    return f"{v / 1000:.0f}k" if v >= 100000 else f"{v / 1000:.1f}k" if v >= 10000 else f"{v:,.0f}"


from matplotlib.ticker import FuncFormatter  # noqa: E402

KFMT = FuncFormatter(lambda v, _: f"{v / 1000:.0f}k" if v >= 1000 else f"{v:.0f}")


def hbars(ax, labels, vals, color, title, xlabel, errs=None):
    y = range(len(labels))
    ax.barh(y, vals, color=color, height=0.62, edgecolor=SURF, linewidth=2,
            xerr=errs, error_kw={"ecolor": INK2, "elinewidth": 1, "capsize": 3} if errs else None)
    ax.set_yticks(list(y), labels)
    ax.invert_yaxis()
    ax.set_title(title, loc="left")
    ax.set_xlabel(xlabel)
    ax.grid(axis="y", visible=False)
    top = max(vals)
    for i, v in enumerate(vals):
        ax.text(v + top * 0.01, i, fmt(v), va="center", color=INK, fontsize=9)
    ax.set_xlim(0, top * 1.15)
    ax.xaxis.set_major_formatter(KFMT)


# ---------------------------------------------------------------- 1. no network (engine only)
nonet = jl("entry7_nonet.jsonl") + jl("entry7_microredis_engine.jsonl")
perf = [r for r in nonet if r.get("part") == "final"]
names = [("microredis", "microredis (MicroPython)"), ("single_core", "ours, 1 core"),
         ("shared_seqlock", "ours, shared table (2 cores)"), ("sharded8_seqlock", "ours, 8 shards (2 cores)"),
         ("owner", "ours, owner-based (2 cores)"), ("dispatch_1worker", "ours, queue dispatch")]
fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)
for ax, (wl, wname) in zip(axes, (("g90_uniform", "90 % GET / 10 % SET"), ("g50_uniform", "50 % GET / 50 % SET"))):
    vals, errs = [], [[], []]
    for d, _ in names:
        xs = [r["ops_per_s"] for r in perf if r["design"] == d and r["workload"] == wl]
        m = st.fmean(xs)
        vals.append(m)
        errs[0].append(m - min(xs))
        errs[1].append(max(xs) - m)
    hbars(ax, [n for _, n in names], vals, S1, f"Storage engine, no network: {wname}", "operations per second (5 runs x 3 s, mean, min-max)", errs)
fig.suptitle("Without network, owner-based sharding is fastest (1.81x one core); microredis does 6.9k/s",
             x=0.01, ha="left", fontsize=11, color=INK2)
fig.tight_layout()
fig.savefig(OUT / "1_engine_no_network.png", dpi=130)
plt.close(fig)

# ---------------------------------------------------------------- 4. SPI link: raw errors vs link layer
sweep = [json.loads(l[l.index("{"):]) for l in (RES / "spilink_test5.log").read_text(encoding="utf-8", errors="replace").splitlines()
         if "RESULT" in l and "spi_mode\":1" in l and "\"drive\":1" in l]
rel = [json.loads(l[l.index("{"):]) for l in (RES / "spilink_test7_radio_on.log").read_text(encoding="utf-8", errors="replace").splitlines()
       if "RESULT" in l]
fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
ax = axes[0]
labs = [f"{r['clock_hz'] / 1e6:.0f} MHz" for r in sweep]
errp = [100 * (r["frames"] - r["ok"]) / r["frames"] for r in sweep]
ax.bar(labs, errp, color=S2, width=0.55, edgecolor=SURF, linewidth=2)
for i, v in enumerate(errp):
    ax.text(i, v + 0.1, f"{v:.1f} %", ha="center", va="bottom", fontsize=9)
ax.set_ylabel("frames with an error (%)")
ax.set_ylim(0, max(errp) * 1.25)
ax.set_title("Raw SPI link (no retries, radio off): errors per frame", loc="left")
ax.grid(axis="x", visible=False)
ax = axes[1]
labs = [f"{r['clock_hz'] / 1e6:.0f} MHz, drive {r['drive']}" for r in rel]
fps = [r["frames_per_s"] for r in rel]
ax.bar(labs, fps, color=S3, width=0.55, edgecolor=SURF, linewidth=2)
for i, r in enumerate(rel):
    ax.text(i, r["frames_per_s"] + 40, f"{r['frames_per_s']:,.0f}/s\n{r['wrong_payload_delivered']} wrong of {r['frames']:,}",
            ha="center", va="bottom", fontsize=8.5)
ax.set_ylim(0, max(fps) * 1.3)
ax.set_ylabel("32-byte frames per second")
ax.set_title("With CRC + retry, WiFi on: delivered frames", loc="left")
ax.grid(axis="x", visible=False)
fig.tight_layout()
fig.savefig(OUT / "4_spi_link.png", dpi=130)
plt.close(fig)

print("wrote", sorted(p.name for p in OUT.glob("*.png")))
