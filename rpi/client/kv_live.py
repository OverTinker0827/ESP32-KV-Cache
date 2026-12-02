#!/usr/bin/env python3
"""
kv_live.py - load the Raspberry Pi's key-value server over Ethernet and watch it in real time.

A window with every setting on the left, Start / Stop buttons, and three live graphs on the right:
requests per second (GET, SET, total), batch latency (p50, p99) and the server's CPU use on the Pi.

    python kv_live.py                       # open the window with the default settings
    python kv_live.py --server kvpi --cores 2 --pipeline 16 --busy   # same, with the form pre-filled

Server on the Pi: choose kvpi, redis, valkey, dragonfly, keydb or garnet and Start launches it over SSH
(using ~/kvpi/eth_ctl.sh on the Pi) on the chosen number of cores, taken from the top (1 = cpu3,
2 = cpu2-3, 3 = cpu1-3, 4 = cpu0-3) because cpu0 handles all Ethernet interrupts. "use running server"
skips that and loads whatever already listens on host:port. "Busy other cores" runs a background job
(integer work + memory copies) on every core the server does not use. "Benchmark OS settings" applies
the same kernel settings the benchmarks used. Stop ends the load and, unless "Keep server running"
is ticked, stops the server and the background jobs. All settings can be changed between runs.

Load: each worker process keeps its connections open and runs a closed loop: send a batch of
`pipeline` requests on every connection, then read all replies; latency is per batch. Python manages
roughly 50-150 k requests/s per process, so raise "processes" (up to about one per laptop core) and
"pipeline" to push harder. Needs Python 3 with matplotlib (tkinter ships with Python on Windows).
"""
import argparse
import multiprocessing as mp
import queue
import random
import socket
import subprocess
import sys
import threading
import time
from collections import deque

SERVERS = {"kvpi": "kvpi6", "redis": "redis", "valkey": "valkey", "dragonfly": "dragonfly",
           "keydb": "keydb", "garnet": "garnet"}
NO_SERVER = "use running server"
CTL = "~/kvpi/eth_ctl.sh"


# ----------------------------------------------------------------------------- RESP helpers
def resp(*args):
    out = [b"*%d\r\n" % len(args)]
    for x in args:
        if isinstance(x, str):
            x = x.encode()
        out.append(b"$%d\r\n%s\r\n" % (len(x), x))
    return b"".join(out)


class ReplyReader:
    """Counts complete RESP replies in a byte stream (handles +, -, :, $ bulk, * arrays)."""

    def __init__(self, sock):
        self.sock = sock
        self.buf = bytearray()
        self.pos = 0
        self.errors = 0

    def _fill(self):
        chunk = self.sock.recv(1 << 20)
        if not chunk:
            raise ConnectionError("server closed the connection")
        if self.pos > (1 << 16):
            del self.buf[:self.pos]
            self.pos = 0
        self.buf += chunk

    def _line(self):
        while True:
            i = self.buf.find(b"\r\n", self.pos)
            if i >= 0:
                line = bytes(self.buf[self.pos:i])
                self.pos = i + 2
                return line
            self._fill()

    def _one(self):
        line = self._line()
        t = line[:1]
        if t == b"$":
            n = int(line[1:])
            if n >= 0:
                while len(self.buf) - self.pos < n + 2:
                    self._fill()
                self.pos += n + 2
        elif t == b"*":
            for _ in range(max(int(line[1:]), 0)):
                self._one()
        elif t == b"-":
            self.errors += 1

    def read(self, count):
        for _ in range(count):
            self._one()


# ----------------------------------------------------------------------------- Pi control over SSH
def ssh_cmd(cfg, remote):
    return ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", cfg["ssh"], remote]


def pi(cfg, remote, check=True):
    kw = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    r = subprocess.run(ssh_cmd(cfg, remote), capture_output=True, text=True, timeout=120, **kw)
    if check and r.returncode != 0:
        raise RuntimeError(f"ssh {cfg['ssh']} '{remote}' failed: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip()


class ServerCpu(threading.Thread):
    """Streams the server's CPU ticks from the Pi twice a second; .samples gets (local_time, cpu_pct)."""

    def __init__(self, cfg):
        super().__init__(daemon=True)
        loop = f"while :; do echo $(date +%s.%N) $({CTL} cpu 2>/dev/null || echo 0); sleep 0.5; done"
        kw = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
        self.p = subprocess.Popen(ssh_cmd(cfg, loop), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, **kw)
        self.samples = deque(maxlen=4000)

    def run(self):
        prev = None
        for line in self.p.stdout:
            try:
                ts, ticks = (float(v) for v in line.split())
            except ValueError:
                continue
            if prev and ts > prev[0] and ticks >= prev[1]:
                self.samples.append((time.perf_counter(), (ticks - prev[1]) / (ts - prev[0])))  # % of one core
            prev = (ts, ticks)

    def stop(self):
        self.p.kill()


def cpu_range(cfg):
    n = cfg["cores"]
    first = cfg["first_cpu"] if cfg["first_cpu"] is not None else 4 - n
    if not (1 <= n <= 4 and 0 <= first and first + n <= 4):
        raise ValueError("cores must be 1-4 and fit on cpu0-3 together with the first cpu")
    return first, [str(c) for c in range(4) if not first <= c < first + n]


def setup_pi(cfg, log):
    first, others = cpu_range(cfg)
    log(f"Pi: starting {cfg['server']} on cpu{first}-{first + cfg['cores'] - 1} ...")
    pi(cfg, f"{CTL} hog_off; {CTL} stop", check=False)
    if cfg["tune"]:
        log("Pi: " + pi(cfg, f"{CTL} os_on 0"))
    out = pi(cfg, f"{CTL} start {SERVERS[cfg['server']]} {cfg['cores']} {first}")
    if "pid" not in out or out.rstrip().endswith("pid"):
        raise RuntimeError("server did not start; see /tmp/eth_srv.log on the Pi")
    log("Pi: " + out)
    if cfg["busy"] and others:
        log("Pi: " + pi(cfg, f"{CTL} hog_on {','.join(others)}"))


def cleanup_pi(cfg, log):
    _, others = cpu_range(cfg)
    if cfg["busy"] and others:
        pi(cfg, f"{CTL} hog_off", check=False)
    if not cfg["keep"]:
        pi(cfg, f"{CTL} stop", check=False)
        log("Pi: server stopped")
    if cfg["tune"]:
        pi(cfg, f"{CTL} os_off", check=False)


# ----------------------------------------------------------------------------- load
def zipf_pool(n_keys, theta, size, seed):
    rnd = random.Random(seed)
    if theta <= 0:
        return [rnd.randrange(n_keys) for _ in range(size)]
    weights = [1.0 / (i + 1) ** theta for i in range(n_keys)]
    return rnd.choices(range(n_keys), weights=weights, k=size)


def worker(wid, cfg, q, stop):
    try:
        rnd = random.Random(1000 + wid)
        value = b"v" * cfg["value"]
        keys = [b"key:%012d" % i for i in range(cfg["keys"])]
        get_req = [resp(b"GET", k) for k in keys]
        set_req = [resp(b"SET", k, value) for k in keys]
        pool = zipf_pool(cfg["keys"], cfg["zipf"], 200_000, wid)
        pool_i = rnd.randrange(len(pool))
        get_frac = cfg["mix"] / 100.0
        P = cfg["pipeline"]
        conns = []
        for _ in range(cfg["conns"]):
            s = socket.create_connection((cfg["host"], cfg["port"]), timeout=10)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            conns.append((s, ReplyReader(s)))
        gets = sets = 0
        lats = []
        last = time.perf_counter()
        while not stop.is_set():
            t0 = time.perf_counter()
            for s, _ in conns:
                parts = []
                for _ in range(P):
                    k = pool[pool_i]
                    pool_i = pool_i + 1 if pool_i + 1 < len(pool) else 0
                    if rnd.random() < get_frac:
                        parts.append(get_req[k]); gets += 1
                    else:
                        parts.append(set_req[k]); sets += 1
                s.sendall(b"".join(parts))
            for _, r in conns:
                r.read(P)
            t1 = time.perf_counter()
            lats.append((t1 - t0) * 1e6)
            if t1 - last >= 0.25:
                q.put((wid, t1, gets, sets, lats, sum(r.errors for _, r in conns)))
                gets = sets = 0
                lats = []
                last = t1
        for s, _ in conns:
            s.close()
    except Exception as e:
        q.put((wid, "error", repr(e)))


def preload(cfg, log):
    s = socket.create_connection((cfg["host"], cfg["port"]), timeout=30)
    r = ReplyReader(s)
    value = b"v" * cfg["value"]
    t0 = time.perf_counter()
    for start in range(0, cfg["keys"], 1000):
        n = min(1000, cfg["keys"] - start)
        s.sendall(b"".join(resp(b"SET", b"key:%012d" % i, value) for i in range(start, start + n)))
        r.read(n)
    s.close()
    log(f"preloaded {cfg['keys']:,} keys of {cfg['value']} B in {time.perf_counter() - t0:.1f} s")


def ping(cfg):
    s = socket.create_connection((cfg["host"], cfg["port"]), timeout=5)
    s.sendall(resp(b"PING"))
    ok = s.recv(64).startswith(b"+PONG")
    s.close()
    if not ok:
        raise RuntimeError("server did not answer PING")


def percentile(sorted_vals, p):
    if not sorted_vals:
        return 0.0
    return sorted_vals[min(len(sorted_vals) - 1, int(p / 100.0 * len(sorted_vals)))]


# ----------------------------------------------------------------------------- window
FIELDS = [  # (key, label, kind, default, choices/limits)
    ("Server on the Pi", None, "section", None, None),
    ("server", "server", "choice", "kvpi", [NO_SERVER] + list(SERVERS)),
    ("cores", "server cores (1-4)", "int", 4, (1, 4)),
    ("first_cpu", "first cpu (blank = auto)", "optint", None, (0, 3)),
    ("busy", "busy other cores", "bool", False, None),
    ("tune", "benchmark OS settings", "bool", False, None),
    ("keep", "keep server running on Stop", "bool", False, None),
    ("Connection", None, "section", None, None),
    ("host", "Pi address", "str", "169.254.194.68", None),
    ("port", "port", "int", 7777, (1, 65535)),
    ("ssh", "SSH login (blank = deadname@address)", "str", "", None),
    ("Load", None, "section", None, None),
    ("procs", "processes", "int", 4, (1, 64)),
    ("conns", "connections per process", "int", 4, (1, 256)),
    ("pipeline", "pipeline depth", "int", 1, (1, 1024)),
    ("mix", "GET percent (rest SET)", "float", 90.0, (0, 100)),
    ("keys", "keys", "int", 100_000, (1, 10_000_000)),
    ("value", "value size (bytes)", "int", 32, (1, 1_000_000)),
    ("zipf", "Zipf skew (0 = uniform)", "float", 0.0, (0, 3)),
    ("load", "preload keys on Start", "bool", True, None),
    ("Display", None, "section", None, None),
    ("window", "seconds shown", "float", 60.0, (5, 3600)),
    ("csv", "CSV log file (optional)", "str", "", None),
]


class App:
    BUCKET = 0.5   # seconds per plotted point

    def __init__(self, defaults):
        import tkinter as tk
        from tkinter import ttk
        import matplotlib
        matplotlib.use("TkAgg")
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        from matplotlib.figure import Figure

        self.tk, self.ttk = tk, ttk
        if sys.platform == "win32":     # sharp text and true sizes on scaled (125 %, 150 %) Windows displays
            try:
                import ctypes
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception:
                pass
        self.root = tk.Tk()
        self.root.title("kv_live: Raspberry Pi key-value load")
        self.root.geometry("1400x860")
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.msgs = queue.Queue()          # log lines and state changes from helper threads
        self.state = "idle"                # idle | starting | running | stopping
        self.vars, self.widgets = {}, []

        left = ttk.Frame(self.root, padding=10)
        left.pack(side="left", fill="y")
        row = 0
        for key, label, kind, default, extra in FIELDS:
            if kind == "section":
                ttk.Label(left, text=key, font=("Segoe UI", 10, "bold")).grid(row=row, column=0, columnspan=2, sticky="w", pady=(10 if row else 0, 2))
                row += 1
                continue
            val = defaults.get(key, default)
            if kind == "bool":
                v = tk.BooleanVar(value=bool(val))
                w = ttk.Checkbutton(left, text=label, variable=v)
                w.grid(row=row, column=0, columnspan=2, sticky="w")
            else:
                ttk.Label(left, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8))
                v = tk.StringVar(value="" if val is None else str(val))
                if kind == "choice":
                    w = ttk.Combobox(left, textvariable=v, values=extra, state="readonly", width=20)
                elif kind in ("int", "float") and extra:
                    w = ttk.Spinbox(left, textvariable=v, from_=extra[0], to=extra[1], width=20,
                                    increment=1 if kind == "int" else 5 if key == "mix" else 0.1)
                else:
                    w = ttk.Entry(left, textvariable=v, width=22)
                w.grid(row=row, column=1, sticky="we", pady=1)
            self.vars[key] = (v, kind, extra, label)
            self.widgets.append(w)
            row += 1
        btns = ttk.Frame(left)
        btns.grid(row=row, column=0, columnspan=2, pady=(14, 4), sticky="we")
        self.start_b = ttk.Button(btns, text="Start", command=self.on_start)
        self.stop_b = ttk.Button(btns, text="Stop", command=self.on_stop, state="disabled")
        self.start_b.pack(side="left", expand=True, fill="x", padx=(0, 4))
        self.stop_b.pack(side="left", expand=True, fill="x")
        row += 1
        self.status = tk.StringVar(value="Idle. Set the options and press Start.")
        ttk.Label(left, textvariable=self.status, wraplength=320, foreground="#9D0517").grid(row=row, column=0, columnspan=2, sticky="w", pady=4)
        row += 1
        self.logbox = tk.Text(left, width=44, height=12, font=("Consolas", 9), state="disabled", wrap="word")
        self.logbox.grid(row=row, column=0, columnspan=2, sticky="nswe")
        left.rowconfigure(row, weight=1)

        self.fig = Figure(figsize=(10, 8.4), dpi=100)
        self.ax1 = self.fig.add_subplot(311)
        self.ax2 = self.fig.add_subplot(312, sharex=self.ax1)
        self.ax3 = self.fig.add_subplot(313, sharex=self.ax1)
        self.l_tot, = self.ax1.plot([], [], color="#2a78d6", lw=2, label="total")
        self.l_get, = self.ax1.plot([], [], color="#1baf7a", lw=1.3, label="GET")
        self.l_set, = self.ax1.plot([], [], color="#eb6834", lw=1.3, label="SET")
        self.l_50, = self.ax2.plot([], [], color="#2a78d6", lw=2, label="p50")
        self.l_99, = self.ax2.plot([], [], color="#eb6834", lw=1.5, label="p99")
        self.l_cpu, = self.ax3.plot([], [], color="#6250d6", lw=2, label="server CPU")
        self.cpu_cap = self.ax3.axhline(400, color="#999", ls="--", lw=1, label="cores x 100 %")
        for ax, yl in ((self.ax1, "requests / s"), (self.ax2, "batch latency (µs)"), (self.ax3, "server CPU (%)")):
            ax.set_ylabel(yl)
            ax.grid(alpha=0.3)
            ax.legend(loc="upper left", frameon=False)
        self.ax3.set_xlabel("time (s)")
        self.ax1.set_xlim(0, 60)
        self.ax1.set_ylim(0, 1000)
        self.ax2.set_ylim(0, 1000)
        self.ax3.set_ylim(0, 460)
        self.info = self.ax1.text(0.99, 0.97, "", transform=self.ax1.transAxes, ha="right", va="top", fontsize=11,
                                  family="monospace", bbox=dict(boxstyle="round", fc="white", ec="#bbb"))
        self.fig.tight_layout(rect=(0, 0, 1, 0.96))
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.root)
        self.canvas.get_tk_widget().pack(side="right", fill="both", expand=True)
        self.root.after(250, self.tick)

    # ---------------------------------------------------------------- settings
    def read_cfg(self):
        cfg = {}
        for key, (v, kind, extra, label) in self.vars.items():
            raw = v.get()
            try:
                if kind == "bool":
                    cfg[key] = bool(raw)
                elif kind == "int":
                    cfg[key] = int(raw)
                elif kind == "optint":
                    cfg[key] = int(raw) if str(raw).strip() else None
                elif kind == "float":
                    cfg[key] = float(raw)
                else:
                    cfg[key] = str(raw).strip()
            except ValueError:
                raise ValueError(f"'{label}' must be a number")
            if kind in ("int", "float", "optint") and extra and cfg[key] is not None and not extra[0] <= cfg[key] <= extra[1]:
                raise ValueError(f"'{label}' must be between {extra[0]} and {extra[1]}")
        cfg["ssh"] = cfg["ssh"] or f"deadname@{cfg['host']}"
        cfg["managed"] = cfg["server"] != NO_SERVER
        if cfg["managed"]:
            cpu_range(cfg)
        return cfg

    def log(self, text):
        self.msgs.put(("log", text))

    def set_form(self, enabled):
        for w in self.widgets:
            try:
                w.configure(state=("readonly" if isinstance(w, self.ttk.Combobox) else "normal") if enabled else "disabled")
            except Exception:
                pass

    # ---------------------------------------------------------------- start / stop
    def on_start(self):
        if self.state != "idle":
            return
        try:
            cfg = self.read_cfg()
        except ValueError as e:
            self.status.set(str(e))
            return
        self.cfg = cfg
        self.state = "starting"
        self.set_form(False)
        self.start_b.configure(state="disabled")
        self.stop_b.configure(state="normal")
        self.status.set("Starting ...")
        self.reset_plot()
        threading.Thread(target=self._start_bg, daemon=True).start()

    def _start_bg(self):
        cfg = self.cfg
        try:
            if cfg["managed"]:
                setup_pi(cfg, self.log)
            ping(cfg)
            if cfg["load"]:
                preload(cfg, self.log)
            if self.state != "starting":      # Stop pressed meanwhile
                raise RuntimeError("stopped before the load began")
            self.q = mp.Queue()
            self.stop_ev = mp.Event()
            self.procs = [mp.Process(target=worker, args=(i, cfg, self.q, self.stop_ev), daemon=True) for i in range(cfg["procs"])]
            for p in self.procs:
                p.start()
            self.cpu_mon = None
            if cfg["managed"]:
                self.cpu_mon = ServerCpu(cfg)
                self.cpu_mon.start()
            self.csvf = open(cfg["csv"], "w") if cfg["csv"] else None
            if self.csvf:
                self.csvf.write("t_s,ops_per_s,get_per_s,set_per_s,p50_us,p99_us,server_cpu_pct,errors\n")
            self.t_start = time.perf_counter()
            self.msgs.put(("state", "running"))
        except Exception as e:
            self.log(f"start failed: {e}")
            self.msgs.put(("failed", str(e)))

    def on_stop(self):
        if self.state not in ("starting", "running"):
            return
        was_running = self.state == "running"
        self.state = "stopping"
        self.stop_b.configure(state="disabled")
        self.status.set("Stopping ...")
        threading.Thread(target=self._stop_bg, args=(was_running,), daemon=True).start()

    def _stop_bg(self, was_running):
        cfg = self.cfg
        if was_running:
            self.stop_ev.set()
            for p in self.procs:
                p.join(timeout=3)
                if p.is_alive():
                    p.terminate()
            if self.cpu_mon:
                self.cpu_mon.stop()
        if cfg["managed"]:
            try:
                cleanup_pi(cfg, self.log)
            except Exception as e:
                self.log(f"cleanup on the Pi failed: {e}")
        self.msgs.put(("state", "idle"))

    def on_close(self):
        if self.state in ("starting", "running"):
            self.on_stop()
            self.closing = True
            self.status.set("Stopping, the window closes when done ...")
        elif self.state == "stopping":
            self.closing = True
        else:
            self.destroyed = True
            self.root.destroy()

    # ---------------------------------------------------------------- plotting
    def reset_plot(self):
        self.pending = {}
        self.xs, self.tot, self.gs, self.ss, self.p50, self.p99 = (deque() for _ in range(6))
        self.cpu_x, self.cpu_y = deque(), deque()
        self.errors = 0
        self.last_err = ""
        cfg = self.cfg
        if cfg["managed"]:
            first, _ = cpu_range(cfg)
            where = f"{cfg['server']} on Pi cpu{first}-{first + cfg['cores'] - 1}" + (", other cores busy" if cfg["busy"] else "")
            self.cpu_cap.set_ydata([cfg["cores"] * 100] * 2)
            self.ax3.set_ylim(0, cfg["cores"] * 115)
        else:
            where = "server already running (CPU not tracked)"
        self.fig.suptitle(f"{where}   |   {cfg['host']}:{cfg['port']}, {cfg['procs']} procs x {cfg['conns']} conns, pipeline {cfg['pipeline']}, "
                          f"GET {cfg['mix']:g}%, {cfg['keys']:,} keys, {cfg['value']} B" + (f", zipf {cfg['zipf']:g}" if cfg["zipf"] else ""), fontsize=10)
        for line in (self.l_tot, self.l_get, self.l_set, self.l_50, self.l_99, self.l_cpu):
            line.set_data([], [])
        self.info.set_text("")
        self.canvas.draw_idle()

    def drain_workers(self):
        while True:
            try:
                m = self.q.get_nowait()
            except Exception:
                break
            if m[1] == "error":
                self.last_err = f"worker {m[0]}: {m[2]}"
                self.log(self.last_err)
                continue
            _, t, g, s_, lats, errs = m
            b = int((t - self.t_start) / self.BUCKET)
            e = self.pending.setdefault(b, [0, 0, [], 0])
            e[0] += g; e[1] += s_; e[2].extend(lats); e[3] = max(e[3], errs)
        now_b = int((time.perf_counter() - self.t_start) / self.BUCKET)
        for b in sorted(k for k in self.pending if k < now_b - 1):
            g, s_, lats, errs = self.pending.pop(b)
            lats.sort()
            x = (b + 1) * self.BUCKET
            self.xs.append(x); self.gs.append(g / self.BUCKET); self.ss.append(s_ / self.BUCKET)
            self.tot.append((g + s_) / self.BUCKET)
            self.p50.append(percentile(lats, 50)); self.p99.append(percentile(lats, 99))
            self.errors = max(self.errors, errs)
            if self.csvf:
                cpu = self.cpu_y[-1] if self.cpu_y else ""
                self.csvf.write(f"{x:.1f},{self.tot[-1]:.0f},{self.gs[-1]:.0f},{self.ss[-1]:.0f},{self.p50[-1]:.0f},{self.p99[-1]:.0f},{cpu},{errs}\n")
        if self.cpu_mon:
            while self.cpu_mon.samples:
                t, pct = self.cpu_mon.samples.popleft()
                self.cpu_x.append(t - self.t_start); self.cpu_y.append(pct)
        win = self.cfg["window"]
        while self.xs and self.xs[0] < self.xs[-1] - win:
            for d in (self.xs, self.tot, self.gs, self.ss, self.p50, self.p99):
                d.popleft()
        while self.cpu_x and self.xs and self.cpu_x[0] < self.xs[-1] - win:
            self.cpu_x.popleft(); self.cpu_y.popleft()

    def redraw(self):
        if not self.xs:
            return
        for line, ys in ((self.l_tot, self.tot), (self.l_get, self.gs), (self.l_set, self.ss), (self.l_50, self.p50), (self.l_99, self.p99)):
            line.set_data(self.xs, ys)
        self.l_cpu.set_data(self.cpu_x, self.cpu_y)
        win = self.cfg["window"]
        self.ax1.set_xlim(max(0, self.xs[-1] - win), max(self.xs[-1], 5))
        self.ax1.set_ylim(0, max(self.tot) * 1.15 + 1)
        self.ax2.set_ylim(0, max(self.p99) * 1.15 + 1)
        txt = f"{self.tot[-1]:>11,.0f} req/s\np50 {self.p50[-1]:>7,.0f} µs\np99 {self.p99[-1]:>7,.0f} µs"
        if self.cpu_y and self.tot[-1] > 0:
            txt += f"\nCPU {self.cpu_y[-1]:>6.0f} %\n{self.cpu_y[-1] / 100 / self.tot[-1] * 1e6:>5.2f} µs/req"
        if self.errors:
            txt += f"\nerror replies {self.errors}"
        self.info.set_text(txt)
        self.canvas.draw_idle()

    def tick(self):
        try:
            self._tick()
        except Exception as e:          # never let one bad update stop the window's loop
            self.log(f"display error: {e!r}")
        if getattr(self, "destroyed", False):
            return
        self.root.after(250, self.tick)

    def _tick(self):
        while True:
            try:
                kind, val = self.msgs.get_nowait()
            except queue.Empty:
                break
            if kind == "log":
                self.logbox.configure(state="normal")
                self.logbox.insert("end", val + "\n")
                self.logbox.see("end")
                self.logbox.configure(state="disabled")
            elif kind == "failed":
                self.status.set("Start failed: " + val[:200])
                self.state = "stopping"
                threading.Thread(target=self._stop_bg, args=(False,), daemon=True).start()
            elif kind == "state":
                if val == "running" and self.state == "starting":
                    self.state = "running"
                    self.status.set("Running. Press Stop to end the load.")
                elif val == "running":      # Stop was pressed while starting: wind it down
                    self.state = "running"
                    self.on_stop()
                elif val == "idle":
                    if self.state == "stopping" and hasattr(self, "q") and hasattr(self, "t_start"):
                        self.drain_workers()        # last points, then close the log file here, on this thread
                        self.redraw()
                    if getattr(self, "csvf", None):
                        self.csvf.close()
                        self.csvf = None
                    self.state = "idle"
                    self.set_form(True)
                    self.start_b.configure(state="normal")
                    self.stop_b.configure(state="disabled")
                    if not self.status.get().startswith("Start failed"):
                        self.status.set("Stopped. Change settings and press Start again.")
                    if getattr(self, "closing", False):
                        self.destroyed = True
                        self.root.destroy()
                        return
        if self.state in ("running", "stopping") and hasattr(self, "q") and hasattr(self, "t_start"):
            self.drain_workers()
            self.redraw()

    def run(self):
        self.root.mainloop()


def main():
    ap = argparse.ArgumentParser(description="Live RESP load generator with a settings window (options pre-fill the form)")
    for key, label, kind, default, extra in FIELDS:
        if kind == "section":
            continue
        flag = "--" + key.replace("_", "-")
        if kind == "bool":
            ap.add_argument(flag, dest=key, action="store_true", default=None, help=label)
        elif kind == "choice":
            ap.add_argument(flag, dest=key, choices=extra, help=label)
        else:
            ap.add_argument(flag, dest=key, type=(int if kind in ("int", "optint") else float if kind == "float" else str), help=label)
    ap.add_argument("--no-load", dest="load", action="store_false", help="do not preload keys on Start")
    a = ap.parse_args()
    try:
        import numpy  # noqa: F401  (matplotlib needs it)
        import matplotlib  # noqa: F401
        import tkinter  # noqa: F401
    except ImportError as e:
        sys.exit(f"kv_live needs numpy, matplotlib and tkinter, but this Python ({sys.executable}) is missing "
                 f"'{e.name}'.\nInstall them into it:   {sys.executable} -m pip install numpy matplotlib\n"
                 "or, in a conda environment:            conda install numpy matplotlib\n"
                 "or run kv_live with another Python that has them.")
    App({k: v for k, v in vars(a).items() if v is not None}).run()


if __name__ == "__main__":
    mp.freeze_support()
    main()
