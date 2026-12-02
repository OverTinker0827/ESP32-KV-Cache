// kvpi (Raspberry Pi 5) project review deck, same format as the team's ESP32 Phase 2 review deck
// (docs/phase2_review/build_deck.js: 20 x 11.25 in, Inter, cream / dark green / RV red).
// Every number comes from rpi/results.md, Entries P1-P12. Build: node build_deck.js -> kvpi_RPi5_Review.pptx
const path = require("path");
const pptxgen = require(path.join(__dirname, "..", "phase2_review", "node_modules", "pptxgenjs"));

const OUT = path.join(__dirname, "kvpi_RPi5_Review.pptx");
const LOGO = path.join(__dirname, "rvce_logo.png");
const C = {
  bg: "FAF7F0", green: "20342E", red: "9D0517", ink: "161616", muted: "5E6B66", beige: "ECE6D8",
  tan: "A8917E", white: "FFFFFF", line: "E2DBCD", rowAlt: "FBF9F4", pink: "F6E7E7", sage: "8FA39B", mist: "C9D3CF",
};
const F = "Inter";
const FOOT = "kvpi: a multi-core key-value cache on the Raspberry Pi 5  ·  PAGP project review";

const pres = new pptxgen();
pres.defineLayout({ name: "R20", width: 20, height: 11.25 });
pres.layout = "R20";
pres.title = "kvpi: A Multi-Core Key-Value Cache Optimised for the Raspberry Pi 5";
pres.author = "Preetham Chandra B Yadagere, Rutvik Hegde, Saathwika";
pres.theme = { headFontFace: F, bodyFontFace: F };

pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.bg },
  margin: [0.5, 0.75, 0.9, 0.75],
  objects: [
    { image: { x: 0.72, y: 0.5, w: 1.75, h: 0.914, path: LOGO, altText: "RV College of Engineering logo" } },
    { text: { text: FOOT, options: { x: 0.75, y: 10.45, w: 14, h: 0.4, fontFace: F, fontSize: 14, color: C.muted, margin: 0 } } },
    { placeholder: { options: { name: "title", type: "title", x: 3.45, y: 0.42, w: 15.8, h: 0.95, fontFace: F, fontSize: 46, bold: true, color: C.red, valign: "middle", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "sub", type: "body", x: 3.45, y: 1.32, w: 15.8, h: 0.55, fontFace: F, fontSize: 21, color: C.muted, valign: "top", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 18.55, y: 10.45, w: 0.7, h: 0.4, fontFace: F, fontSize: 14, color: C.muted, align: "right" },
});
pres.defineSlideMaster({ title: "PLAIN", background: { color: C.bg } });

// ---------------------------------------------------------------- helpers (same as the ESP32 deck)
function content(title, sub) {
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText(title, { placeholder: "title" });
  if (sub) s.addText(sub, { placeholder: "sub" });
  return s;
}
function T(s, text, o) {
  s.addText(text, Object.assign({ fontFace: F, fontSize: 17, color: C.ink, margin: 0, valign: "top", isTextBox: true }, o));
}
function box(s, x, y, w, h, fill, line) {
  s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: fill || C.white }, line: { color: line || C.line, width: 0.75 } });
}
function rbox(s, x, y, w, h, fill, line, r) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: r || 0.12, fill: { color: fill || C.white }, line: { color: line || fill || C.line, width: 0.75 } });
}
function badge(s, x, y, label, fill, w) {
  rbox(s, x, y, w || 0.72, 0.42, fill || C.red, fill || C.red, 0.21);
  T(s, label, { x, y, w: w || 0.72, h: 0.42, fontSize: 15, bold: true, color: C.white, align: "center", valign: "middle" });
}
function card(s, x, y, w, h, head, body, o) {
  o = o || {};
  box(s, x, y, w, h, o.fill || C.white, o.line);
  T(s, head, { x: x + 0.3, y: y + 0.22, w: w - 0.6, h: 0.45, fontSize: o.hs || 18, bold: true, color: o.hc || C.red });
  T(s, body, { x: x + 0.3, y: y + 0.72, w: w - 0.6, h: h - 0.9, fontSize: o.bs || 15.5, color: o.bc || C.ink, paraSpaceAfter: 4 });
}
function note(s, text, y) {
  rbox(s, 0.75, y, 18.5, 0.95, C.beige, C.beige, 0.12);
  T(s, text, { x: 1.1, y, w: 17.8, h: 0.95, fontSize: 17, valign: "middle" });
}
function small(s, text, y) {
  T(s, text, { x: 0.75, y: y || 9.95, w: 18.5, h: 0.35, fontSize: 13.5, italic: true, color: C.muted });
}
function table(s, rows, x, y, w, colW, o) {
  o = o || {};
  const hdr = rows[0].map((t) => ({ text: t, options: { bold: true, color: C.white, fill: { color: C.green }, fontSize: o.hfs || 16 } }));
  const body = rows.slice(1).map((r, i) =>
    r.map((cell, j) => {
      const c = typeof cell === "string" ? { text: cell } : cell;
      const opt = Object.assign({ fill: { color: i % 2 ? C.rowAlt : C.white }, color: C.ink, fontSize: o.fs || 15 }, c.options || {});
      if (j === 0 && o.boldFirst !== false && opt.bold === undefined) opt.bold = true;
      if (o.gapCol === j && opt.color === C.ink) opt.color = C.red;
      return { text: c.text, options: opt };
    })
  );
  s.addTable([hdr].concat(body), {
    x, y, w, colW, fontFace: F, valign: "middle", margin: [0.06, 0.12, 0.06, 0.12],
    border: { type: "solid", pt: 0.75, color: C.line }, rowH: o.rowH, autoPage: false,
  });
}
const chartText = { catAxisLabelFontFace: F, valAxisLabelFontFace: F, dataLabelFontFace: F, legendFontFace: F, titleFontFace: F };
const chartBase = {
  showValue: true, dataLabelFontSize: 11, dataLabelColor: C.ink,
  catAxisLabelFontSize: 13, catAxisLabelColor: C.ink, valAxisLabelFontSize: 12, valAxisLabelColor: C.muted,
  valGridLine: { color: "E4DED2", size: 0.75 }, catGridLine: { style: "none" },
  showLegend: true, legendPos: "t", legendFontSize: 13, legendColor: C.ink, showTitle: true, titleFontSize: 15, titleColor: C.ink,
};
const SRV = [C.red, C.tan, C.sage]; // kvpi, Redis, Valkey on every chart
const CHOSEN = (t) => ({ text: t, options: { bold: true, color: C.red, fill: { color: C.pink } } });
const pk = (t) => ({ text: t, options: { fill: { color: C.pink }, bold: true } });
const R = (t) => ({ text: t, options: { bold: true, color: C.red } });

// ---------------------------------------------------------------- 1. title
{
  const s = pres.addSlide({ masterName: "PLAIN" });
  s.addImage({ path: LOGO, x: 0.9, y: 1.0, w: 2.6, h: 1.358, altText: "RV College of Engineering logo" });
  T(s, "PAGP EXPERIENTIAL LEARNING  ·  PROJECT REVIEW", { x: 0.9, y: 3.15, w: 11.3, h: 0.4, fontSize: 17, bold: true, color: C.muted, charSpacing: 2 });
  T(s, "kvpi: a Multi-Core Key-Value Cache for the Raspberry Pi 5", { x: 0.9, y: 3.75, w: 11.3, h: 1.9, fontSize: 48, bold: true, color: C.red });
  T(s, "A Redis-compatible in-memory cache in C, designed from measurements of the Pi 5's four Cortex-A76 cores and compared fairly against Redis, Valkey, Dragonfly, KeyDB and Garnet", {
    x: 0.9, y: 5.95, w: 11, h: 1.1, fontSize: 20, color: C.ink });
  T(s, [
    { text: "Presented by:", options: { bold: true, breakLine: true } },
    { text: "Preetham Chandra B Yadagere      1RV23CS182", options: { breakLine: true } },
    { text: "Rutvik Hegde                                  1RV23CS204", options: { breakLine: true } },
    { text: "Saathwika                                       1RV23CS207" },
  ], { x: 0.9, y: 7.55, w: 9, h: 1.7, fontSize: 19 });
  T(s, [{ text: "Faculty: ", options: { bold: true } }, { text: "[Faculty Name], [Designation], Dept. of CSE" }], { x: 0.9, y: 9.55, w: 11, h: 0.45, fontSize: 19 });
  // right panel motif: four pinned workers, one shared striped store, shared L3 and DRAM
  s.addShape(pres.shapes.RECTANGLE, { x: 12.85, y: 0, w: 7.15, h: 11.25, fill: { color: C.green }, line: { color: C.green, width: 0 } });
  for (let i = 0; i < 4; i++) {
    const x = 13.45 + i * 1.5;
    rbox(s, x, 1.5, 1.25, 1.0, C.green, C.white, 0.08);
    T(s, "cpu" + i, { x, y: 1.5, w: 1.25, h: 1.0, fontSize: 17, bold: true, color: C.white, align: "center", valign: "middle" });
    s.addShape(pres.shapes.LINE, { x: x + 0.62, y: 2.5, w: 0, h: 1.1, line: { color: C.sage, width: 1 } });
  }
  T(s, "one pinned worker per core, own io_uring ring", { x: 13.3, y: 2.6, w: 6.1, h: 0.4, fontSize: 13, color: C.mist, align: "center" });
  for (let k = 0; k < 16; k++) {
    const x = 13.45 + (k % 8) * 0.72, y = 3.75 + Math.floor(k / 8) * 0.62;
    s.addShape(pres.shapes.RECTANGLE, { x, y, w: 0.52, h: 0.48, fill: { color: k % 3 ? C.mist : C.white }, line: { color: C.white, width: 0.75 } });
  }
  T(s, "64 seqlock stripes: reads never write shared memory", { x: 13.3, y: 5.05, w: 6.1, h: 0.4, fontSize: 13, color: C.mist, align: "center" });
  s.addShape(pres.shapes.LINE, { x: 16.33, y: 5.5, w: 0, h: 0.6, line: { color: C.sage, width: 1 } });
  s.addShape(pres.shapes.RECTANGLE, { x: 13.55, y: 6.1, w: 5.55, h: 0.55, fill: { color: "34493F" }, line: { color: C.sage, width: 0.75 } });
  T(s, "shared 2 MiB L3 cache", { x: 13.55, y: 6.1, w: 5.55, h: 0.55, fontSize: 14, color: C.white, align: "center", valign: "middle" });
  s.addShape(pres.shapes.LINE, { x: 16.33, y: 6.65, w: 0, h: 0.6, line: { color: C.sage, width: 1 } });
  rbox(s, 14.55, 7.25, 3.55, 1.0, C.green, C.white, 0.06);
  T(s, "8 GB LPDDR4X", { x: 14.55, y: 7.25, w: 3.55, h: 1.0, fontSize: 17, color: C.white, align: "center", valign: "middle" });
  T(s, "2.10x from one core to two, where Redis and Valkey gain under 1.1x", { x: 13.2, y: 10.3, w: 6.5, h: 0.6, fontSize: 13, color: C.mist });
}

// ---------------------------------------------------------------- 2. abstract
{
  const s = content("Abstract");
  s.addShape(pres.shapes.RECTANGLE, { x: 0.75, y: 2.3, w: 10.4, h: 7.6, fill: { color: C.green }, line: { color: C.green, width: 0 } });
  T(s, [
    { text: "Redis-style caches run every command on one thread, so on a four-core Raspberry Pi 5 most of the processor sits idle while the server is saturated.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 10 } },
    { text: "We measured the chip first: moving one cache line between cores costs about 145 ns, shared atomics stop scaling at two threads, and DRAM is 70 times slower than L1. kvpi is built around those numbers: one pinned worker per core, reads that never write shared memory, batched prefetch, hardware CRC32C hashing and io_uring.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 10 } },
    { text: "On the same cores and OS settings, kvpi leads Redis, Valkey, Dragonfly, KeyDB and Garnet in 13 of 14 workloads by 1.65-2.98x, uses 4.8 µs of CPU per request against 6.7-24 µs, and over real gigabit Ethernet does 1.98 M pipelined GETs/s on three cores against about 1.0-1.1 M for Redis and Valkey on four." },
  ], { x: 1.2, y: 2.75, w: 9.5, h: 6.8, fontSize: 18.5, color: C.white });
  const steps = [
    ["Measure", "Probe the A76: cache latencies, core-to-core cost, atomics, hashing, memory bandwidth."],
    ["Build and optimise", "v0 to v6: one change at a time, each measured before and after, the losers kept on record."],
    ["Compare fairly", "Five strongest servers, same cores and OS settings, loopback and real Ethernet, idle and busy cores."],
  ];
  steps.forEach(([h, b], i) => {
    const y = 2.45 + i * 2.5;
    s.addShape(pres.shapes.OVAL, { x: 11.75, y, w: 0.8, h: 0.8, fill: { color: C.red }, line: { color: C.red, width: 0 } });
    T(s, String(i + 1), { x: 11.75, y, w: 0.8, h: 0.8, fontSize: 20, bold: true, color: C.white, align: "center", valign: "middle" });
    T(s, h, { x: 12.85, y: y + 0.08, w: 6.4, h: 0.5, fontSize: 21, bold: true });
    T(s, b, { x: 12.85, y: y + 0.7, w: 6.4, h: 1.2, fontSize: 17, color: C.muted });
  });
}

// ---------------------------------------------------------------- 3. outline
{
  const s = content("Outline", "From measuring the chip to beating the strongest servers on it");
  const items = [
    ["Background", "Key-value caches and the Pi 5 as a parallel machine"], ["Problem and motivation", "What we solve and why it matters"],
    ["Literature survey and baselines", "Existing servers and the techniques behind them"], ["Objectives and architecture", "What we built and how it fits together"],
    ["Methodology", "How every change is measured fairly"], ["Optimisations", "Pi-specific techniques; what we kept and what we dropped"],
    ["Results", "Scaling, workloads, Ethernet, busy cores"], ["Conclusion and next steps", "Limitations, future work, references"],
  ];
  items.forEach(([h, b], i) => {
    const col = i % 2, row = Math.floor(i / 2);
    const x = 0.75 + col * 9.4, y = 2.35 + row * 1.9;
    box(s, x, y, 9.1, 1.6);
    T(s, String(i + 1).padStart(2, "0"), { x: x + 0.35, y, w: 1.2, h: 1.6, fontSize: 30, bold: true, color: C.red, valign: "middle" });
    T(s, h, { x: x + 1.7, y: y + 0.32, w: 7.2, h: 0.5, fontSize: 21, bold: true });
    T(s, b, { x: x + 1.7, y: y + 0.88, w: 7.2, h: 0.5, fontSize: 16, color: C.muted });
  });
}

// ---------------------------------------------------------------- 4. background
{
  const s = content("Introduction and background", "A key-value cache answers tiny requests from RAM, millions of times a second");
  T(s, "Key-value cache", { x: 0.75, y: 2.3, w: 9, h: 0.5, fontSize: 22, bold: true });
  T(s, "Applications keep session tokens, page fragments and counters in a cache so they can read them in microseconds instead of asking a database. Redis's text protocol (RESP) is the common language: Valkey, Dragonfly, KeyDB, Garnet and kvpi all speak it, so any Redis client works.", { x: 0.75, y: 2.9, w: 9, h: 1.9, fontSize: 17 });
  const ex = [["SET session:42 alice EX 600", "+OK"], ["GET session:42", "\"alice\""], ["INCR page:views", "(integer) 1093"]];
  ex.forEach(([q, a], i) => {
    const y = 5.0 + i * 0.85;
    rbox(s, 0.75, y, 5.6, 0.65, C.green, C.green, 0.08);
    T(s, q, { x: 0.95, y, w: 5.3, h: 0.65, fontSize: 15.5, color: C.white, valign: "middle" });
    T(s, "→", { x: 6.45, y, w: 0.5, h: 0.65, fontSize: 18, color: C.muted, valign: "middle" });
    rbox(s, 7.0, y, 2.75, 0.65, C.beige, C.beige, 0.08);
    T(s, a, { x: 7.2, y, w: 2.5, h: 0.65, fontSize: 15.5, valign: "middle" });
  });
  T(s, "Each request is tiny: a 16-byte key and a 32-byte value. Unpipelined, about 74 % of the server's time goes to the Linux network stack and only 4.4 % to the lookup itself.", { x: 0.75, y: 7.75, w: 9, h: 1.5, fontSize: 17, color: C.muted });
  T(s, "The Raspberry Pi 5 in brief", { x: 10.6, y: 2.3, w: 8.6, h: 0.5, fontSize: 22, bold: true });
  const facts = [
    ["4x Cortex-A76 at up to 2.4 GHz", "Out-of-order ARMv8.2 cores, no SMT: a four-core shared-memory multiprocessor (UMA)."],
    ["Private L1/L2, shared 2 MiB L3", "64 KiB L1 and 512 KiB L2 per core; one 2 MiB L3 and 8 GB of LPDDR4X shared by all four."],
    ["CRC32, LSE atomics, NEON", "Hardware hashing, single-instruction compare-and-swap and 128-bit SIMD."],
    ["One gigabit NIC with one queue", "The RP1 Ethernet chip sends every network interrupt to cpu0."],
  ];
  facts.forEach(([h, b], i) => card(s, 10.6, 2.95 + i * 1.75, 8.65, 1.55, h, b, { hs: 17, bs: 15 }));
}

// ---------------------------------------------------------------- 5. the Pi 5 as a parallel machine
{
  const s = content("The Pi 5 as a parallel machine", "We measured the chip before writing the server: sharing is what costs");
  s.addChart(pres.charts.BAR, [
    { name: "latency", labels: ["L1", "L2", "L3", "DRAM"], values: [1.67, 4.8, 17.5, 113] },
  ], Object.assign({}, chartBase, {
    x: 0.75, y: 2.3, w: 6.0, h: 5.5, barDir: "col", barGapWidthPct: 60, chartColors: [C.green], showLegend: false,
    valAxisLogScaleBase: 10, valAxisMinVal: 1, valAxisMaxVal: 1000, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0\" ns\"",
    valAxisLabelFormatCode: "0", title: "Load latency (ns, log scale)",
  }, chartText));
  s.addChart(pres.charts.LINE, [
    { name: "total fetch_add", labels: ["1", "2", "3", "4"], values: [184.5, 35.7, 35.7, 35.3] },
  ], Object.assign({}, chartBase, {
    x: 7.0, y: 2.3, w: 6.0, h: 5.5, chartColors: [C.red], lineSize: 3, lineDataSymbol: "circle", lineDataSymbolSize: 10,
    showLegend: false, dataLabelPosition: "t", dataLabelFormatCode: "0.0", valAxisMinVal: 0, valAxisMaxVal: 220,
    title: "One shared counter: M increments/s vs threads",
  }, chartText));
  const cards = [
    ["145 ns per cache-line transfer", "Any line written by one core and read by another pays about 350 cycles, for every pair of cores."],
    ["Shared atomics collapse", "184.5 M/s on one thread, 35.7 M/s in total on two to four. Adding cores makes it slower."],
    ["DRAM is 70x L1", "113 ns against 1.67 ns. 100 k keys need about 10 MB, so most lookups miss to DRAM."],
    ["One core fills the memory bus", "memcpy: 10.2 GB/s on one core, 8.4 GB/s on all four."],
  ];
  cards.forEach(([h, b], i) => card(s, 13.35, 2.3 + i * 1.45, 5.9, 1.35, h, b, { hs: 16, bs: 14 }));
  note(s, "Design rule from these numbers: keep written data private to one core, let cores share only what they read, and overlap memory misses instead of waiting on them.", 8.1);
  small(s, "bench/hw_probe.c, performance governor (results.md Entry P1). Hardware CRC32C hashes a 16 B key in 2.27 ns; FNV-1a takes 15.0 ns.", 9.3);
}

// ---------------------------------------------------------------- 6. four ways to use four cores
{
  const s = content("Four ways to use four cores", "How the existing servers share work, and what each costs on this chip");
  const designs = [
    ["One command thread", "Redis, Valkey", "I/O threads read and parse; a single main thread still executes every command.", "Serial command thread; a hand-off on every request", "one"],
    ["Shared-nothing, forwarding", "Dragonfly", "Each thread owns a shard; a request for another thread's key hops there.", "(N-1)/N of requests pay a hop and a wake-up", "own"],
    ["Shared data, global lock", "KeyDB", "Several threads serve one dataset behind one spinlock.", "Threads queue on one lock line", "lock"],
    ["Shared data, optimistic reads", "kvpi", "Any core serves any key; 64 striped seqlocks; reads write nothing shared.", "One CAS per write; reads are free", "kvpi"],
  ];
  designs.forEach(([h, who, b, t, kind], i) => {
    const x = 0.75 + i * 4.68, w = 4.42, mine = kind === "kvpi";
    box(s, x, 2.3, w, 7.6, mine ? C.pink : C.white, mine ? C.red : C.line);
    T(s, h, { x: x + 0.28, y: 2.5, w: w - 0.5, h: 0.9, fontSize: 19, bold: true, color: C.red });
    T(s, who, { x: x + 0.28, y: 3.35, w: w - 0.5, h: 0.4, fontSize: 15, italic: true, color: C.muted });
    const dy = 3.95;
    const core = (cx, label) => {
      rbox(s, cx, dy, 0.82, 0.55, C.green, C.green, 0.06);
      T(s, label, { x: cx, y: dy, w: 0.82, h: 0.55, fontSize: 12.5, bold: true, color: C.white, align: "center", valign: "middle" });
    };
    for (let k = 0; k < 4; k++) core(x + 0.35 + k * 0.95, "C" + k);
    if (kind === "one") {
      rbox(s, x + 0.35, dy + 0.85, 3.67, 0.5, C.beige, C.tan, 0.06);
      T(s, "queue to the main thread", { x: x + 0.35, y: dy + 0.85, w: 3.67, h: 0.5, fontSize: 12.5, align: "center", valign: "middle" });
      rbox(s, x + 1.3, dy + 1.5, 1.8, 0.5, C.red, C.red, 0.06);
      T(s, "main thread", { x: x + 1.3, y: dy + 1.5, w: 1.8, h: 0.5, fontSize: 12.5, bold: true, color: C.white, align: "center", valign: "middle" });
    } else if (kind === "own") {
      for (let k = 0; k < 4; k++) {
        rbox(s, x + 0.35 + k * 0.95, dy + 0.85, 0.82, 0.6, k % 2 ? C.white : C.mist, C.green, 0.06);
        T(s, "S" + k, { x: x + 0.35 + k * 0.95, y: dy + 0.85, w: 0.82, h: 0.6, fontSize: 12, align: "center", valign: "middle" });
      }
      T(s, "hop to the owner", { x: x + 0.35, y: dy + 1.55, w: 3.67, h: 0.4, fontSize: 12.5, color: C.red, align: "center" });
    } else if (kind === "lock") {
      rbox(s, x + 0.35, dy + 0.85, 3.67, 1.1, C.beige, C.tan, 0.06);
      T(s, "one dataset + one lock", { x: x + 0.35, y: dy + 0.85, w: 3.67, h: 1.1, fontSize: 13, align: "center", valign: "middle" });
    } else {
      for (let k = 0; k < 8; k++) {
        rbox(s, x + 0.35 + k * 0.46, dy + 0.85, 0.38, 0.6, C.white, C.red, 0.04);
      }
      T(s, "64 stripes, seqlock each", { x: x + 0.35, y: dy + 1.55, w: 3.67, h: 0.4, fontSize: 12.5, color: C.red, align: "center" });
    }
    T(s, b, { x: x + 0.28, y: 6.25, w: w - 0.5, h: 1.8, fontSize: 15.5 });
    rbox(s, x + 0.28, 8.45, w - 0.56, 1.2, mine ? C.white : C.beige, mine ? C.red : C.beige, 0.08);
    T(s, t, { x: x + 0.45, y: 8.45, w: w - 0.9, h: 1.2, fontSize: 15, valign: "middle", bold: mine, color: mine ? C.red : C.ink });
  });
}

// ---------------------------------------------------------------- 7. problem statement
{
  const s = content("Problem statement", "Four cores are on the board; using them well is the hard part");
  s.addShape(pres.shapes.RECTANGLE, { x: 0.75, y: 2.3, w: 18.5, h: 1.75, fill: { color: C.green }, line: { color: C.green, width: 0 } });
  T(s, "Design and implement a Redis-compatible in-memory cache that uses all four Cortex-A76 cores of the Raspberry Pi 5 efficiently, and show, under identical hardware and OS conditions, that it beats the strongest existing servers in throughput and in CPU used per request.", {
    x: 1.15, y: 2.3, w: 17.7, h: 1.75, fontSize: 20, color: C.white, valign: "middle" });
  const qs = [
    ["Q1", "Thread-level parallelism", "Can several cores serve requests at once without paying 145 ns line transfers, contended atomics and hand-offs on every request?"],
    ["Q2", "Memory-level parallelism", "With data far larger than the 2 MiB L3, each lookup costs two DRAM misses. Can we overlap them instead of waiting?"],
    ["Q3", "User and kernel", "Three quarters of an unpipelined request is Linux TCP. How do we cut kernel crossings and place network interrupts?"],
    ["Q4", "Robustness", "Does the lead survive real Ethernet, more connections, larger values, and other programs busy on the remaining cores?"],
  ];
  qs.forEach(([q, h, b], i) => {
    const x = 0.75 + (i % 2) * 9.4, y = 4.5 + Math.floor(i / 2) * 2.7;
    box(s, x, y, 9.1, 2.4);
    badge(s, x + 0.35, y + 0.35, q);
    T(s, h, { x: x + 1.3, y: y + 0.33, w: 7.4, h: 0.5, fontSize: 20, bold: true });
    T(s, b, { x: x + 0.35, y: y + 1.05, w: 8.4, h: 1.2, fontSize: 17 });
  });
}

// ---------------------------------------------------------------- 8. motivation
{
  const s = content("Motivation and significance", "Most of the board was idle while Redis was saturated");
  const cards = [
    ["Three of four cores wasted", "Redis 8 did about 150 k GETs/s on one core. Giving Valkey two I/O threads used two cores but gained only 8-22 %."],
    ["A design for one chip can be wrong for another", "On our earlier ESP32 work (no caches) core ownership won. On the A76 a forwarded request costs microseconds and a shared read costs nothing, so the answer changes."],
    ["The Pi is a real deployment target", "Edge caches, home servers and classroom clusters run on it. Two to three times more work from the same four cores, or the same work with half the CPU, is directly useful."],
    ["A course-sized parallel machine", "Coherence traffic, memory-level parallelism and interrupt placement are large and measurable here, so every design choice can be justified by numbers."],
  ];
  cards.forEach(([h, b], i) => card(s, 0.75 + (i % 2) * 9.4, 2.3 + Math.floor(i / 2) * 3.0, 9.1, 2.75, h, b, { hs: 19, bs: 16.5 }));
  note(s, "Goal: derive the right parallel design for this chip from measurements, instead of copying an existing server.", 8.55);
}

// ---------------------------------------------------------------- 9-10. survey tables
function survey(title, sub, rows) {
  const s = content(title, sub);
  table(s, [["Ref. and work", "Approach", "Key contribution", "Relevance / gap for this project"]].concat(rows),
    0.75, 2.35, 18.5, [3.9, 4.9, 4.7, 5.0], { gapCol: 3, rowH: 1.25, fs: 14.5 });
}
survey("Survey: multi-core key-value servers", "The five servers we compare against, and the research behind them", [
  ["[1] Redis 8.12; [2] Valkey 9.2.1", "One command thread; I/O threads read, parse and write sockets; Valkey batches lookups with prefetch", "Simple, lock-free command execution", "Commands stay on one core: 1.08x from one core to two on the Pi"],
  ["[3] Dragonfly 2.1", "Shared-nothing: a shard per thread, fibers, io_uring; requests hop to the owner", "No locks on the data path", "Per-request hop and wake-up; 8.0 µs per request on one core vs Redis 6.7"],
  ["[4] KeyDB 6.3.4", "Several threads over one dataset behind a global spinlock", "Multi-threaded Redis fork", "Lock and spinning threads: 27-53 µs per request on four small cores"],
  ["[5] Garnet 2.2.14; [6] FASTER", "Latch-free shared hash index with epoch protection, on .NET", "High update rates on many threads", "About 24 µs per request unpipelined on the Pi"],
  ["[7] MICA; [8] CPHash", "Partition per core plus batched, prefetched lookups", "Memory-level parallelism and cache-line ownership make KV stores scale", "We use their batching and prefetch idea inside each core"],
]);
survey("Survey: synchronisation, reclamation and I/O", "The building blocks kvpi is made of", [
  ["[9] C. Lameter, seqlocks", "Readers read a version, read the data, re-check the version; writers bump it", "Readers write no shared memory", "Our 64 stripes: GETs never move a cache line between cores"],
  ["[10] McKenney and Slingwine, RCU / QSBR", "Free retired memory only after every thread passes a quiescent point", "Readers may touch memory a writer just removed", "Our v6 frees old index tables safely: -13 % memory at 10 M keys"],
  ["[11] J. Axboe, io_uring", "Shared submission and completion rings between user space and kernel", "Many socket operations per system call", "Our event loop: one submit per pass, multishot receive"],
  ["[12] Mellor-Crummey and Scott", "Scalable spin locks; cost of contended shared lines", "Why one global lock cannot scale", "Explains KeyDB; why kvpi stripes its locks"],
  ["[13] Amdahl; [14] Little", "Speed-up bound by the serial part; L = X x W", "Limits of optimising one part; latency from throughput", "74 % kernel caps user-code gains at 1.35x; 1000 conns at 233 k = 4.3 ms"],
]);

// ---------------------------------------------------------------- 11. baselines on the Pi
{
  const s = content("Baselines measured on the Pi 5", "The newest version of each server, each at its best thread setting, on one and two cores");
  table(s, [
    ["Server (loopback, kvload client)", "GET, 1 core, P=1", "GET, 2 cores, P=1", "1 → 2 cores", "GET, 1 core, P=16", "CPU per request, 1 core"],
    ["Redis 8.12 (jemalloc)", "149,463", "161,862", "1.08x", "928,291", "6.69 µs"],
    ["Valkey 9.2.1 (io-threads)", "149,465", "163,162", "1.09x", "901,310", "6.67 µs"],
    ["Dragonfly 2.1", "124,453", "209,012", "1.68x", "449,593", "8.01 µs"],
    ["KeyDB 6.3.4", "37,254", "125,871", "3.38x (from a low base)", "372,294", "26.8 µs"],
    ["Garnet 2.2.14 (.NET 10)", "41,488", "83,571", "2.01x (from a low base)", "522,904", "24.1 µs"],
    [R("kvpi v2 (ours, at that point)"), R("169,630"), R("356,495"), R("2.10x"), R("1,228,268"), R("5.89 µs")],
  ], 0.75, 2.35, 18.5, [4.6, 2.6, 2.7, 3.2, 2.7, 2.7], { rowH: 0.78, fs: 15.5 });
  note(s, "Redis and Valkey barely scale because one thread still runs every command. Dragonfly scales but starts slower; KeyDB and Garnet pay 4x the CPU of Redis per request.", 8.15);
  small(s, "results.md Entry P4. Requests per second, median of 3, 50 connections, 100 k keys, 32 B values. P=16 = pipeline of 16 requests.", 9.4);
}

// ---------------------------------------------------------------- 12. comparative analysis
{
  const s = content("Comparative analysis", "What each design does on the request path");
  const cols = ["Commands on\nevery core", "No hand-off\nbetween threads", "Reads write no\nshared memory", "Batched\nprefetch", "io_uring\nevent loop", "Tuned for\nthe A76"];
  const rows = [
    ["Redis 8.12 [1]", [0, 0, 2, 0, 0, 0]], ["Valkey 9.2.1 [2]", [0, 0, 2, 2, 0, 0]], ["Dragonfly 2.1 [3]", [2, 0, 1, 0, 2, 0]],
    ["KeyDB 6.3.4 [4]", [2, 1, 0, 0, 0, 0]], ["Garnet 2.2.14 [5]", [2, 1, 1, 0, 0, 0]], ["MICA [7]", [2, 2, 1, 2, 0, 0]],
    ["kvpi (this project)", [2, 2, 2, 2, 2, 2]],
  ];
  const x0 = 5.6, cw = 2.25, y0 = 2.35;
  cols.forEach((c, j) => {
    s.addShape(pres.shapes.RECTANGLE, { x: x0 + j * cw, y: y0, w: cw - 0.05, h: 1.0, fill: { color: C.green }, line: { color: C.green, width: 0 } });
    T(s, c, { x: x0 + j * cw, y: y0, w: cw - 0.05, h: 1.0, fontSize: 13.5, bold: true, color: C.white, align: "center", valign: "middle" });
  });
  rows.forEach(([name, v], i) => {
    const y = y0 + 1.15 + i * 0.82, mine = name.startsWith("kvpi");
    box(s, 0.75, y, 18.5, 0.7, mine ? C.pink : C.white, mine ? C.red : C.line);
    T(s, name, { x: 1.0, y, w: 4.5, h: 0.7, fontSize: 16, bold: mine, color: mine ? C.red : C.ink, valign: "middle" });
    v.forEach((m, j) => {
      const cx = x0 + j * cw + cw / 2 - 0.2;
      s.addShape(pres.shapes.OVAL, { x: cx, y: y + 0.16, w: 0.38, h: 0.38, fill: { color: m === 2 ? C.red : C.white }, line: { color: m === 0 ? "C9C2B4" : C.red, width: m === 1 ? 1.75 : 1 } });
    });
  });
  const ly = 9.55;
  [[2, "yes"], [1, "partly"], [0, "no"]].forEach(([m, l], k) => {
    s.addShape(pres.shapes.OVAL, { x: 0.8 + k * 2.4, y: ly + 0.05, w: 0.32, h: 0.32, fill: { color: m === 2 ? C.red : C.white }, line: { color: m === 0 ? "C9C2B4" : C.red, width: m === 1 ? 1.75 : 1 } });
    T(s, l, { x: 1.25 + k * 2.4, y: ly, w: 1.9, h: 0.42, fontSize: 15, valign: "middle" });
  });
  T(s, "Qualitative, from each project's documented design; not an exhaustive claim.", { x: 8.5, y: ly, w: 10.75, h: 0.42, fontSize: 13.5, italic: true, color: C.muted, align: "right", valign: "middle" });
}

// ---------------------------------------------------------------- 13. objectives
{
  const s = content("Proposed idea and objectives", "Let the hardware's measured costs decide the design");
  s.addShape(pres.shapes.RECTANGLE, { x: 0.75, y: 2.3, w: 6.0, h: 7.6, fill: { color: C.green }, line: { color: C.green, width: 0 } });
  T(s, "CORE IDEA", { x: 1.15, y: 2.65, w: 5.2, h: 0.4, fontSize: 15, bold: true, color: C.mist, charSpacing: 2 });
  T(s, "Keep every request on the core that received it, and never write shared memory on a read.", { x: 1.15, y: 3.2, w: 5.2, h: 2.3, fontSize: 24, bold: true, color: C.white });
  T(s, [
    { text: "One change at a time, measured before and after.", options: { bullet: true, breakLine: true } },
    { text: "OS settings that help us are applied to every server.", options: { bullet: true, breakLine: true } },
    { text: "Every reply checked against Redis.", options: { bullet: true } },
  ], { x: 1.15, y: 5.9, w: 5.2, h: 3.6, fontSize: 17, color: C.white, paraSpaceAfter: 10 });
  const objs = [
    ["O1", "Characterise the hardware", "Cache latencies, core-to-core cost, atomics, hashing and memory bandwidth of the BCM2712."],
    ["O2", "Multi-core architecture", "Requests never move between cores and reads never write shared memory; near-linear scaling."],
    ["O3", "Optimise at every level", "Thread, memory, instruction and kernel level, each measured; the losers documented."],
    ["O4", "Enough Redis for a fair test", "51 command kinds, expiry, LRU eviction, lists, hashes, sets, sorted sets; replies identical to Redis."],
    ["O5", "Fair, wide evaluation", "Five baselines, 14 workloads, real Ethernet, 1-4 cores with the other cores idle or busy."],
  ];
  objs.forEach(([o, h, b], i) => {
    const y = 2.3 + i * 1.55;
    box(s, 7.15, y, 12.1, 1.38);
    badge(s, 7.45, y + 0.48, o);
    T(s, h, { x: 8.45, y: y + 0.18, w: 10.5, h: 0.45, fontSize: 18.5, bold: true });
    T(s, b, { x: 8.45, y: y + 0.68, w: 10.5, h: 0.6, fontSize: 15.5, color: C.muted });
  });
}

// ---------------------------------------------------------------- 14. architecture
{
  const s = content("System architecture", "SO_REUSEPORT spreads connections over pinned workers; all workers share one striped store");
  box(s, 0.75, 2.3, 11.6, 0.75, C.beige, C.tan);
  T(s, "Clients (any Redis client) over TCP", { x: 0.75, y: 2.3, w: 11.6, h: 0.75, fontSize: 16, align: "center", valign: "middle" });
  box(s, 0.75, 3.3, 11.6, 0.75, C.beige, C.tan);
  T(s, "Linux kernel: TCP; SO_REUSEPORT gives each worker its own listening socket", { x: 0.75, y: 3.3, w: 11.6, h: 0.75, fontSize: 16, align: "center", valign: "middle" });
  for (let i = 0; i < 4; i++) {
    const x = 0.75 + i * 2.95;
    s.addShape(pres.shapes.LINE, { x: x + 1.35, y: 4.05, w: 0, h: 0.35, line: { color: C.red, width: 2, endArrowType: "triangle" } });
    rbox(s, x, 4.4, 2.7, 1.9, C.green, C.green, 0.06);
    T(s, [
      { text: "Worker " + i, options: { bold: true, breakLine: true } },
      { text: "pinned to one core", options: { breakLine: true, fontSize: 13 } },
      { text: "io_uring, multishot recv", options: { breakLine: true, fontSize: 13 } },
      { text: "batch parse + prefetch", options: { fontSize: 13 } },
    ], { x: x + 0.1, y: 4.4, w: 2.5, h: 1.9, fontSize: 16, color: C.white, align: "center", valign: "middle" });
    s.addShape(pres.shapes.LINE, { x: x + 1.35, y: 6.3, w: 0, h: 0.35, line: { color: C.red, width: 2, endArrowType: "triangle" } });
  }
  box(s, 0.75, 6.65, 11.6, 1.75, C.pink, C.red);
  T(s, "Shared store: 64 stripes", { x: 1.0, y: 6.75, w: 11.1, h: 0.45, fontSize: 17, bold: true, color: C.red, align: "center" });
  for (let k = 0; k < 8; k++) {
    rbox(s, 1.05 + k * 1.4, 7.3, 1.2, 0.8, C.white, C.red, 0.05);
    T(s, "S" + k * 8 + "-" + (k * 8 + 7), { x: 1.05 + k * 1.4, y: 7.3, w: 1.2, h: 0.8, fontSize: 12, align: "center", valign: "middle" });
  }
  box(s, 0.75, 8.65, 5.65, 1.25, C.white);
  T(s, "QSBR reclamation: old index tables, large-value blobs", { x: 0.95, y: 8.65, w: 5.25, h: 1.25, fontSize: 14.5, valign: "middle" });
  box(s, 6.7, 8.65, 5.65, 1.25, C.white);
  T(s, "Expiry sweep and approximate LRU, inside each worker's loop", { x: 6.9, y: 8.65, w: 5.25, h: 1.25, fontSize: 14.5, valign: "middle" });
  const cards = [
    ["Stripe = engine instance", "Own open-addressing index, slab arena and free lists, plus one sequence word on its own 64 B line."],
    ["GET: optimistic read", "Read sequence, look up, copy value into the reply, re-check; retry if a writer interfered."],
    ["SET: one CAS", "Sequence even → odd, modify, release with the next even value."],
    ["8-byte index slot", "[ttl:1 | tag:11 | lru:12 | ref:40]: the tag rejects almost every wrong slot without touching the entry."],
  ];
  cards.forEach(([h, b], i) => card(s, 12.75, 2.3 + i * 1.95, 6.5, 1.78, h, b, { hs: 16.5, bs: 14.5 }));
}

// ---------------------------------------------------------------- 15. request path
{
  const s = content("Inside a worker: one loop pass", "Batch the work, overlap the memory misses, cross into the kernel once");
  const st = [["1", "multishot recv", "kernel fills buffers from a ring we refill"], ["2", "parse up to 64", "digit loops; command name read as one 64-bit word"],
    ["3", "hash all keys", "hardware CRC32C, two lanes"], ["4", "prefetch slots", "stripe word + home index slot of every key"],
    ["5", "prefetch entries", "every entry those slots point to"], ["6", "execute in order", "seqlock reads, CAS writes, replies in order"],
    ["7", "one submit", "all sends of all connections, then wait"]];
  st.forEach(([n, h, b], i) => {
    const x = 0.75 + i * 2.66, w = 2.42;
    box(s, x, 2.4, w, 3.3, i === 3 || i === 4 ? C.pink : C.white, i === 3 || i === 4 ? C.red : C.line);
    s.addShape(pres.shapes.OVAL, { x: x + 0.25, y: 2.6, w: 0.65, h: 0.65, fill: { color: C.red }, line: { color: C.red, width: 0 } });
    T(s, n, { x: x + 0.25, y: 2.6, w: 0.65, h: 0.65, fontSize: 17, bold: true, color: C.white, align: "center", valign: "middle" });
    T(s, h, { x: x + 0.25, y: 3.45, w: w - 0.4, h: 0.5, fontSize: 16.5, bold: true });
    T(s, b, { x: x + 0.25, y: 4.0, w: w - 0.4, h: 1.6, fontSize: 14, color: C.muted });
    if (i < 6) s.addShape(pres.shapes.LINE, { x: x + w + 0.02, y: 4.05, w: 0.2, h: 0, line: { color: C.red, width: 2, endArrowType: "triangle" } });
  });
  card(s, 0.75, 6.1, 9.05, 3.3, "Why batch and prefetch (memory-level parallelism)", "A GET at DRAM sizes is two dependent misses of about 115 ns. Waiting for each request in turn keeps one miss in flight; prefetching all 16 of a pipelined batch keeps many in flight, so the latency is paid roughly once per batch. Measured: +15 % GET and +19 % SET, pipelined.", { hs: 18, bs: 16 });
  card(s, 10.2, 6.1, 9.05, 3.3, "The GPU idea, on the CPU", "The VideoCore GPU has no CUDA/OpenCL and a driver round trip costs more than a whole request, so we did not use it. Instead we borrowed its principles: many independent requests in flight to hide memory latency, stage-by-stage batch processing, and one kernel crossing amortised over many requests.", { hs: 18, bs: 16 });
}

// ---------------------------------------------------------------- 16. methodology
{
  const s = content("Methodology", "Measure, change one thing, measure again; every result in an append-only log");
  const steps = [
    ["1", "Probe the hardware", "hw_probe.c: latency per cache level, core-to-core, atomics, hash cost, bandwidth."],
    ["2", "Measure baselines", "Newest Redis, Valkey, Dragonfly, KeyDB, Garnet at 1, 2, 3 cores."],
    ["3", "Port and profile", "v0: single thread, epoll; perf shows 74 % kernel, 4.4 % lookup."],
    ["4", "Add parallelism", "v1 workers + seqlock stripes, v2 io_uring; each version frozen."],
    ["5", "Optimise each level", "v3-v6: hash, parser, prefetch, multishot, QSBR, zero-copy."],
    ["6", "OS settings for all", "Anything that helps kvpi is applied to every baseline too."],
    ["7", "Prove correctness", "Model test, multi-process stress with checksums, reply-by-reply diff vs Redis."],
    ["8", "Evaluate widely", "14 workloads, real Ethernet, 1-4 cores, idle and busy cores."],
  ];
  steps.forEach(([n, h, b], i) => {
    const x = 0.75 + (i % 4) * 4.68, y = 2.35 + Math.floor(i / 4) * 3.75, w = 4.42;
    box(s, x, y, w, 3.4);
    s.addShape(pres.shapes.OVAL, { x: x + 0.3, y: y + 0.3, w: 0.75, h: 0.75, fill: { color: C.red }, line: { color: C.red, width: 0 } });
    T(s, n, { x: x + 0.3, y: y + 0.3, w: 0.75, h: 0.75, fontSize: 19, bold: true, color: C.white, align: "center", valign: "middle" });
    T(s, "done", { x: x + 2.4, y: y + 0.42, w: 1.75, h: 0.45, fontSize: 13.5, bold: true, color: C.green, align: "right" });
    T(s, h, { x: x + 0.3, y: y + 1.25, w: w - 0.6, h: 0.5, fontSize: 19, bold: true });
    T(s, b, { x: x + 0.3, y: y + 1.85, w: w - 0.6, h: 1.4, fontSize: 15.5, color: C.muted });
  });
  small(s, "Fairness: same cores and OS settings for every server, median of 3 runs (6 over Ethernet), server CPU per request reported, no throttling in any run.");
}

// ---------------------------------------------------------------- 17. hardware-specific optimisations
{
  const s = content("Optimisations specific to the Pi 5 and the A76", "Each one starts from a measured property of this chip");
  table(s, [
    ["Hardware feature (measured)", "What kvpi does with it", "Measured effect"],
    ["ARMv8 CRC32 instructions: 2.27 ns vs 15.0 ns per key", "Hash with __crc32cd, two independent lanes in parallel", "Engine GET -20 % (L2) and -27 % (L3)"],
    ["LSE atomics: CAS in 5.8 ns", "A stripe lock is one CAS instruction, no retry loop", "One atomic per SET; readers touch no lock"],
    ["Weak ARMv8 memory model (LDAR/STLR)", "Seqlock uses only acquire loads and release stores", "Read path: no barrier, no atomic"],
    ["64 B lines; 145 ns per transfer", "Lock words on own lines; counters 128 B apart; LRU stamp at most once a second", "No false sharing; all v5 features cost 2-8 %"],
    ["2 MiB L3, 113 ns DRAM, out-of-order core", "Two-stage batch prefetch over up to 64 requests", "+15 % GET, +19 % SET pipelined"],
    ["One core fills the memory bus", "Large values sent straight from the stored blob (sendmsg)", "16 KiB values +35 %"],
    ["16 KiB kernel pages", "64 KiB slab pages (four kernel pages); page-aligned buffers", "32 MiB limit no longer reserves 64 MiB"],
    ["4 cores, no SMT", "One pinned worker per core, no helper threads", "SQPOLL rejected: 209 k vs 414 k"],
    ["RP1 NIC: one queue, all IRQs on cpu0", "Server cores from cpu3 down; cpu0 left to the network", "1000 connections: 120 k → 153 k"],
  ], 0.75, 2.35, 18.5, [6.2, 7.0, 5.3], { rowH: 0.72, fs: 14.5, hfs: 15.5 });
  small(s, "Also measured: -O3 -mcpu=cortex-a76 gave +0.1 % (no gain). Not yet done: NEON tag compare in 64 B buckets, huge pages for the arena.", 9.75);
}

// ---------------------------------------------------------------- 18. optimisation ladder
{
  const s = content("What each optimisation bought", "Pipelined GET on one core, each step on top of the one before");
  const labels = ["v2 io_uring", "v3a -O3 A76", "v3b CRC32C", "v3c fast parser", "v3d prefetch", "+ conntrack bypass", "+ skb_defer_max", "+ multishot recv"];
  s.addChart(pres.charts.BAR, [
    { name: "GET P=16, 1 core", labels, values: [1.229, 1.231, 1.264, 1.529, 1.761, 1.839, 1.902, 1.969] },
  ], Object.assign({}, chartBase, {
    x: 0.75, y: 2.3, w: 11.0, h: 7.5, barDir: "bar", barGapWidthPct: 45, chartColors: [C.red], showLegend: false,
    dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00\" M\"", valAxisMinVal: 0, valAxisMaxVal: 2.4, valAxisLabelFormatCode: "0.0",
    catAxisOrientation: "maxMin", catAxisLabelFontSize: 14, title: "Million requests per second",
  }, chartText));
  const why = [
    ["Fast RESP parser: +21 %", "With 16 requests per read, strtol, memchr and string compares cost more than hashing. Digit loops and a 64-bit command word fixed that."],
    ["Batched prefetch: +15 %", "100 k keys need about 10 MB, five times the L3. Overlapping the misses of a batch is memory-level parallelism."],
    ["Unpipelined: only +2 %", "Amdahl's law: 74 % of an unpipelined request is the kernel. That is why multishot recv (+12.5 %) and the OS settings mattered there."],
  ];
  why.forEach(([h, b], i) => card(s, 12.15, 2.3 + i * 2.5, 7.1, 2.3, h, b, { hs: 18, bs: 15.5 }));
}

// ---------------------------------------------------------------- 19-20. tried / result / chosen
{
  const s = content("Tried and chosen: cores, memory, code", "Every change measured against the version before it");
  table(s, [
    ["Technique", "Level", "Measured effect", "Decision and reason"],
    [pk("Worker per core, SO_REUSEPORT (v1)"), pk("thread"), pk("2.10x from 1 to 2 cores, unpipelined"), CHOSEN("CHOSEN: no hand-off, a request never leaves its core")],
    [pk("64 seqlock stripes, optimistic reads"), pk("synchronisation"), pk("-4 to -7 % on one core, then scales"), CHOSEN("CHOSEN: reads write nothing shared")],
    ["Owner forwarding (Dragonfly / ESP32 style)", "thread", "Hop + wake-up of 1-3 µs per remote key", "Rejected by analysis: costs more than the lookup"],
    [pk("Hardware CRC32C hash"), pk("instruction"), pk("+2.7 % pipelined; engine -20 to -27 %"), CHOSEN("CHOSEN")],
    ["-O3 -mcpu=cortex-a76", "compiler", "+0.1 %", "Kept, credited with nothing: memory- and kernel-bound"],
    [pk("Fast parser + integer dispatch"), pk("user code"), pk("+21 % pipelined GET"), CHOSEN("CHOSEN: the largest user-space gain")],
    [pk("Two-stage batched prefetch"), pk("memory"), pk("+15 % GET, +19 % SET pipelined"), CHOSEN("CHOSEN: overlaps DRAM misses")],
    ["1 MiB slab pages", "memory", "32 MiB limit reserved 64 MiB", "Replaced by 64 KiB pages (v5)"],
    ["Never unmap old index tables", "memory", "Leaked ~128 MB at 10 M keys", "Replaced by QSBR (v6)"],
    [pk("QSBR + ref-counted blobs, zero-copy send (v6)"), pk("memory"), pk("16 KiB +35 %; 10 M keys 804 → 699 MB"), CHOSEN("CHOSEN: least memory of all six servers")],
  ], 0.75, 2.35, 18.5, [5.6, 2.3, 4.9, 5.7], { rowH: 0.66, fs: 14.5, hfs: 15 });
  small(s, "Pipelined = 16 requests per round trip, 1 or 2 server cores on loopback (results.md Entries P3-P10).", 9.75);
}
{
  const s = content("Tried and chosen: kernel and network", "Several well-known tricks did not pay on this board");
  table(s, [
    ["Technique", "Level", "Measured effect", "Decision and reason"],
    [pk("io_uring event loop (v2)"), pk("kernel"), pk("+4.6 % / +7.3 %; p99 322 → 189 µs"), CHOSEN("CHOSEN: one system call per loop pass")],
    [pk("Multishot recv + buffer ring (v4)"), pk("kernel"), pk("+12.5 % unpipelined on one core"), CHOSEN("CHOSEN: no re-arm per request")],
    ["Busy-polling 20 / 50 µs", "kernel", "+1 % for 1.4-1.9x the CPU", "Rejected: no idle time to save when busy"],
    ["SQPOLL kernel polling thread", "kernel", "209 k vs 414 k on 2 cores", "Rejected: a whole core is worth more as a worker"],
    [pk("Conntrack bypass, skb_defer_max=0"), pk("OS"), pk("+8.4 %, +3.8 %"), CHOSEN("Applied to EVERY server, not credited to kvpi")],
    ["tcp_timestamps = 0", "OS", "0 %", "Rejected"],
    ["Receive Packet Steering over 4 cores", "network", "2.24 M → 1.69 M", "Rejected: adds a cross-core wake-up per packet"],
    ["Receive Flow Steering", "network", "No change", "Rejected: the hard interrupt stays on cpu0"],
    ["Worker pinned on cpu0 (NIC core)", "placement", "1000 conns: 120 k", "Rejected: competes with the network stack"],
    [pk("3 workers on cpu1-3, cpu0 to the NIC"), pk("placement"), pk("1000 conns: 153 k, less CPU"), CHOSEN("CHOSEN for Ethernet")],
  ], 0.75, 2.35, 18.5, [5.6, 2.3, 4.9, 5.7], { rowH: 0.66, fs: 14.5, hfs: 15 });
  small(s, "results.md Entries P4, P6 and P11.", 9.75);
}

// ---------------------------------------------------------------- 21. correctness
{
  const s = content("Correctness: fast and right", "Every version passed all four tests before it was measured");
  const tests = [
    ["Model test", "3 M random SET/GET/DEL against a reference model, with index growth, class changes and values up to 65 KB.", "passes, v0-v6"],
    ["Concurrency stress", "8 processes hammer 64 hot keys with values of 0-9 KB, each carrying its own CRC; pipelines of 1, 4, 16.", "2.83 M ops, 0 bad (v1)"],
    ["Differential test vs Redis", "The same random stream of 51 command kinds to Redis 8.12 and kvpi; every reply compared byte for byte.", "45 seeds, 0 mismatches"],
    ["Feature tests", "Lazy and swept expiry, NX/XX/KEEPTTL, LRU under an 8 MiB limit, noeviction refusals.", "4,996 / 5,000 hot keys kept"],
  ];
  tests.forEach(([h, b, r], i) => {
    const x = 0.75 + (i % 2) * 9.4, y = 2.3 + Math.floor(i / 2) * 2.75;
    box(s, x, y, 9.1, 2.5);
    T(s, h, { x: x + 0.35, y: y + 0.25, w: 5.5, h: 0.5, fontSize: 20, bold: true, color: C.red });
    rbox(s, x + 5.7, y + 0.25, 3.1, 0.5, C.green, C.green, 0.08);
    T(s, r, { x: x + 5.7, y: y + 0.25, w: 3.1, h: 0.5, fontSize: 13.5, bold: true, color: C.white, align: "center", valign: "middle" });
    T(s, b, { x: x + 0.35, y: y + 0.95, w: 8.4, h: 1.4, fontSize: 16 });
  });
  note(s, "Bugs the differential test caught: a truncated WRONGTYPE error, MGET erroring on non-string keys, a 4 ms coarse clock that kept 1 ms TTLs alive, and integer parsing that accepted \"07\".", 7.95);
  small(s, "Stress test retried 2,753 optimistic reads in 2.83 M operations, so the seqlock retry path was really exercised.", 9.15);
}

// ---------------------------------------------------------------- 22. scaling and CPU per request
{
  const s = content("Result: scaling and efficiency", "Adding cores without adding communication");
  const srv = ["Redis 8.12", "Valkey 9.2.1", "Dragonfly 2.1", "kvpi v2"];
  s.addChart(pres.charts.BAR, [
    { name: "1 server core", labels: srv, values: [149.5, 149.5, 124.5, 169.6] },
    { name: "2 server cores", labels: srv, values: [161.9, 163.2, 209.0, 356.5] },
  ], Object.assign({}, chartBase, {
    x: 0.75, y: 2.3, w: 9.1, h: 6.3, barDir: "col", barGapWidthPct: 50, chartColors: [C.tan, C.red],
    dataLabelPosition: "outEnd", dataLabelFormatCode: "0", valAxisMinVal: 0, valAxisMaxVal: 400, title: "Unpipelined GET, thousand requests/s (Entry P4)",
  }, chartText));
  s.addChart(pres.charts.BAR, [
    { name: "µs of server CPU per request", labels: ["kvpi v5", "Redis 8.12", "Dragonfly 2.1", "Valkey 9.2.1", "KeyDB 6.3.4", "Garnet 2.2.14"], values: [4.81, 6.69, 8.78, 11.19, 11.4, 24.0] },
  ], Object.assign({}, chartBase, {
    x: 10.15, y: 2.3, w: 9.1, h: 6.3, barDir: "bar", barGapWidthPct: 45, chartColors: [C.sage], showLegend: false,
    dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0\" µs\"", valAxisMinVal: 0, valAxisMaxVal: 28, catAxisOrientation: "maxMin",
    title: "CPU per unpipelined GET on 2 cores, lower is better (Entry P8)",
  }, chartText));
  note(s, "kvpi scales 2.10x from one core to two; Redis and Valkey 1.08-1.09x. Their thread hand-offs also raise CPU per request as cores are added: Valkey 6.7 → 12.3 → 15.5 µs.", 8.85);
}

// ---------------------------------------------------------------- 23. workloads
{
  const s = content("Result: 14 workloads, two cores each", "Mixed, skewed, large, TTL, many connections, 10 M keys");
  s.addChart(pres.charts.BAR, [
    { name: "kvpi / best baseline", labels: ["Zipf 0.99 90/10, P=16", "mix 90/10, P=16", "1 KiB values, P=1", "mix 90/10, P=1", "10 M keys, P=16", "1000 connections, P=1", "16 KiB values, P=1 (v6)"], values: [2.71, 2.45, 2.09, 1.98, 1.97, 1.65, 1.32] },
  ], Object.assign({}, chartBase, {
    x: 0.75, y: 2.3, w: 8.6, h: 7.5, barDir: "bar", barGapWidthPct: 40, chartColors: [C.red], showLegend: false,
    dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00\"x\"", valAxisMinVal: 0, valAxisMaxVal: 3.2, valAxisLabelFormatCode: "0.0\"x\"",
    catAxisOrientation: "maxMin", title: "kvpi throughput divided by the best baseline",
  }, chartText));
  table(s, [
    ["Workload (ops/s)", "kvpi", "Redis", "Valkey", "Dragonfly"],
    ["mix 90/10, P=16", R("3,495,275"), "1,413,087", "1,426,751", "776,824"],
    ["Zipf 0.99 50/50, P=16", R("3,837,851"), "1,234,582", "1,287,585", "747,709"],
    ["SET with EX, 50/50, P=1", R("396,571"), "166,660", "175,507", "193,903"],
    ["1000 conns, P=1 (p99)", R("232,891 (4.4 ms)"), "96,856 (20 ms)", "102,361 (10 ms)", "94,549 (31 ms)"],
    ["10 M keys GET, P=16", R("3,071,764"), "1,557,108", "1,419,854", "759,433"],
    ["16 KiB values, P=1", R("74,600"), "50,336", "56,322", "42,618"],
  ], 9.75, 2.35, 9.5, [2.9, 1.8, 1.6, 1.6, 1.6], { rowH: 0.82, fs: 13.5, hfs: 14.5 });
  card(s, 9.75, 8.2, 9.5, 1.65, "Hot keys help kvpi", "Readers of a hot key share its cache line, so Zipf traffic is faster than uniform (3.96 M vs 3.50 M).", { hs: 16.5, bs: 14.5 });
}

// ---------------------------------------------------------------- 24. memory and large values
{
  const s = content("Result: large values and memory (v6)", "Removing a pass over the data, and freeing what readers no longer need");
  const st = [["+35 %", "16 KiB values, v5 → v6 (55 k → 74.6 k req/s)"], ["26.8 µs", "CPU per 16 KiB request, now below Redis's 28.4"], ["699 MB", "for 10 M keys: least of all six servers"]];
  st.forEach(([n, l], i) => {
    const x = 0.75 + i * 6.25;
    box(s, x, 2.3, 5.95, 1.95);
    T(s, n, { x: x + 0.3, y: 2.42, w: 5.4, h: 1.0, fontSize: 42, bold: true, color: C.red });
    T(s, l, { x: x + 0.3, y: 3.45, w: 5.4, h: 0.7, fontSize: 15.5, color: C.muted });
  });
  table(s, [
    ["Resident memory after loading", "kvpi v5", "kvpi v6", "Redis", "Valkey", "Dragonfly"],
    ["10 M keys x (16 B key + 32 B value)", "804 MB", R("699 MB"), "1,046 MB", "796 MB", "858 MB"],
    ["20 k x 16 KiB values (328 MB of data)", "454 MB", R("349 MB"), "415 MB", "413 MB", "309 MB"],
  ], 0.75, 4.6, 18.5, [6.0, 2.5, 2.5, 2.5, 2.5, 2.5], { rowH: 0.75, fs: 15.5 });
  card(s, 0.75, 7.15, 9.05, 2.75, "Why 16 KiB values were slow", "perf showed the run was limited by memory bandwidth: about six passes over every value (arena → reply buffer → kernel → client) on a board with 8-10 GB/s. v6 sends large values straight from a reference-counted blob with sendmsg.", { hs: 18, bs: 15.5 });
  card(s, 10.2, 7.15, 9.05, 2.75, "Why memory fell", "Old index tables are now freed through QSBR once every worker has passed a quiescent point, instead of staying mapped forever so readers could never fault. Slab pages above 4 KiB now hold a whole number of chunks.", { hs: 18, bs: 15.5 });
}

// ---------------------------------------------------------------- 25. ethernet
{
  const s = content("Result: four cores over gigabit Ethernet", "Client on a laptop, direct cable; kvpi on three cores against Redis and Valkey on four");
  const w1 = ["GET", "SET", "1 KiB", "1000 conns"];
  s.addChart(pres.charts.BAR, [
    { name: "kvpi v6, 3 workers", labels: w1, values: [218.3, 160.6, 120.2, 153.1] },
    { name: "Redis 8.12, 4 cores", labels: w1, values: [203.1, 158.7, 122.5, 153.8] },
    { name: "Valkey 9.2.1, 4 cores", labels: w1, values: [204.7, 159.5, 122.3, 155.7] },
  ], Object.assign({}, chartBase, {
    x: 0.75, y: 2.3, w: 7.6, h: 6.2, barDir: "col", barGapWidthPct: 45, chartColors: SRV, dataLabelPosition: "outEnd", dataLabelFormatCode: "0",
    dataLabelFontSize: 10, valAxisMinVal: 0, valAxisMaxVal: 260, title: "Unpipelined, thousand requests/s",
  }, chartText));
  const w2 = ["GET", "SET", "Zipf 90/10"];
  s.addChart(pres.charts.BAR, [
    { name: "kvpi v6, 3 workers", labels: w2, values: [1.98, 1.55, 2.00] },
    { name: "Redis 8.12, 4 cores", labels: w2, values: [1.02, 1.03, 1.59] },
    { name: "Valkey 9.2.1, 4 cores", labels: w2, values: [1.09, 0.83, 1.34] },
  ], Object.assign({}, chartBase, {
    x: 8.55, y: 2.3, w: 6.2, h: 6.2, barDir: "col", barGapWidthPct: 45, chartColors: SRV, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00",
    dataLabelFontSize: 10, valAxisMinVal: 0, valAxisMaxVal: 2.4, title: "Pipelined (P=16), million requests/s",
  }, chartText));
  const cards = [
    ["Pipelined: 1.25-1.9x", "with one core fewer; the link caps everyone near 2.2 M."],
    ["Unpipelined: a tie", "The RP1 NIC's single queue puts all interrupt work on cpu0 and caps every server at ~160-220 k."],
    ["Half the CPU", "GET P=1: kvpi 7.7 µs per request, Redis 13.1, Valkey 18.9."],
  ];
  cards.forEach(([h, b], i) => card(s, 15.0, 2.3 + i * 2.1, 4.25, 1.95, h, b, { hs: 16, bs: 13.5 }));
  note(s, "1 KiB values hit gigabit line rate for everyone (~122 k req/s ≈ 1 Gbit/s). Median of 6 runs in rotating server order; laptop on mains power.", 8.8);
}

// ---------------------------------------------------------------- 26. core budget
{
  const s = content("Result: 1-4 server cores, others idle or busy", "Pipelined mix 90/10 over Ethernet; \"busy\" = background jobs on every other core");
  const cats = ["1 idle", "1 busy", "2 idle", "2 busy", "3 idle", "3 busy", "4 idle"];
  s.addChart(pres.charts.BAR, [
    { name: "kvpi v6", labels: cats, values: [1.528, 0.401, 1.949, 1.090, 1.954, 1.919, 1.955] },
    { name: "Redis 8.12", labels: cats, values: [0.813, 0.246, 1.248, 0.346, 1.459, 0.891, 1.440] },
    { name: "Valkey 9.2.1", labels: cats, values: [0.806, 0.281, 1.293, 0.532, 1.524, 1.244, 1.542] },
  ], Object.assign({}, chartBase, {
    x: 0.75, y: 2.3, w: 11.4, h: 6.4, barDir: "col", barGapWidthPct: 40, chartColors: SRV, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00",
    dataLabelFontSize: 9.5, valAxisMinVal: 0, valAxisMaxVal: 2.3, title: "Million requests/s by server cores and state of the other cores",
  }, chartText));
  s.addChart(pres.charts.BAR, [
    { name: "kvpi on cpu3, GET P=1", labels: ["no load", "CPU-only load, 3 cores", "memory load on cpu0", "memory load, 2 cores", "memory load, 3 cores"], values: [154.8, 154.6, 118.2, 51.9, 42.3] },
  ], Object.assign({}, chartBase, {
    x: 12.45, y: 2.3, w: 6.8, h: 4.3, barDir: "bar", barGapWidthPct: 40, chartColors: [C.green], showLegend: false,
    dataLabelPosition: "outEnd", dataLabelFormatCode: "0\" k\"", valAxisMinVal: 0, valAxisMaxVal: 190, catAxisOrientation: "maxMin",
    catAxisLabelFontSize: 12, title: "What kind of load hurts? (thousand req/s)",
  }, chartText));
  card(s, 12.45, 6.8, 6.8, 1.9, "Shared memory, not CPU", "CPU-only jobs cost nothing. Jobs that copy memory flush the shared L3 and fill DRAM: 6.3 → 23.3 µs per request.", { hs: 16.5, bs: 14 });
  note(s, "Two cores already reach the link ceiling for kvpi. With the other cores busy, kvpi keeps 56 % (2 cores) and 98 % (3 cores) of its speed; Redis 28 % and 61 %, Valkey 41 % and 82 %.", 8.95);
}

// ---------------------------------------------------------------- 27. results summary
{
  const s = content("Results at a glance", "What the measured design achieves on the Raspberry Pi 5");
  const st = [["2.10x", "from one core to two (Redis 1.08x)"], ["13 / 14", "workloads won, 1.65-2.98x the best baseline"], ["4.8 µs", "CPU per request vs 6.7-24 µs"], ["1.98 M", "pipelined GETs/s over Ethernet, 3 cores"]];
  st.forEach(([n, l], i) => {
    const x = 0.75 + i * 4.7;
    box(s, x, 2.3, 4.4, 1.95);
    T(s, n, { x: x + 0.3, y: 2.42, w: 3.9, h: 1.0, fontSize: 42, bold: true, color: C.red });
    T(s, l, { x: x + 0.3, y: 3.45, w: 3.9, h: 0.7, fontSize: 15.5, color: C.muted });
  });
  table(s, [
    ["Setting", "Best baseline", "kvpi", "Ratio"],
    ["1 core, GET P=1 (P8)", "Redis 164,147", "215,548", R("1.31x")],
    ["2 cores, GET P=1 (P8)", "Dragonfly 227,555", "414,995", R("1.82x")],
    ["2 cores, GET P=16 (P8)", "Redis 1,543,584", "3,553,940", R("2.30x")],
    ["2 cores, SET P=16 (P8)", "Redis 1,134,699", "3,471,042", R("3.06x")],
    ["Ethernet, GET P=16, 3 vs 4 cores (P11)", "Valkey 1,089,684", "1,976,814", R("1.81x")],
    ["Ethernet, 2 cores, others busy, mix P=16 (P12)", "Valkey 532,205", "1,089,953", R("2.05x")],
  ], 0.75, 4.6, 18.5, [7.3, 4.4, 3.6, 3.2], { rowH: 0.72, fs: 15.5 });
}

// ---------------------------------------------------------------- 28. concepts map
{
  const s = content("Parallel architecture concepts in this project", "Where each concept from the course shows up, and what it gave");
  table(s, [
    ["Concept", "Where we use it", "Result on the Pi 5"],
    ["Shared-memory MIMD / UMA multiprocessor", "Four workers, one address space, one striped store", "2.10x from one core to two"],
    ["Cache coherence and false sharing", "Reads write nothing shared; lines padded and aligned", "Concurrency costs 4-7 % on one core"],
    ["Synchronisation: CAS, seqlocks, ARMv8 ordering", "Stripe lock = one CAS; acquire/release reads", "0 corrupted values in 2.83 M stressed ops"],
    ["Memory reclamation (QSBR / RCU)", "Old index tables and blobs freed after quiescence", "10 M keys: 804 → 699 MB"],
    ["Memory-level parallelism / GPU-style latency hiding", "Batch parse, hash, prefetch, then execute", "+15 % GET, +19 % SET pipelined"],
    ["SIMD and ISA extensions", "CRC32C instructions (NEON tags: future work)", "Hash 15.0 → 2.27 ns"],
    ["Amdahl's law", "74 % kernel caps user-code gains unpipelined", "Unpipelined +2 % vs pipelined +43 %"],
    ["Little's law", "1000 connections at 233 k req/s", "Predicts 4.3 ms; measured p99 4.4 ms"],
    ["Shared-resource interference", "Background memory jobs on other cores", "Up to -73 %; CPU-only jobs cost 0 %"],
  ], 0.75, 2.35, 18.5, [6.3, 6.6, 5.6], { rowH: 0.74, fs: 14.5, hfs: 15.5 });
}

// ---------------------------------------------------------------- 29. limitations and future work
{
  const s = content("Limitations and future work", "What is not done yet, and what comes next");
  T(s, "Limitations", { x: 0.75, y: 2.3, w: 9, h: 0.5, fontSize: 21, bold: true, color: C.red });
  const lim = [
    ["No persistence, replication, scripting or cluster yet", "Baselines ran with persistence off too, so the comparison is fair, but kvpi cannot survive a restart."],
    ["Memory not returned when values shrink", "About 200 MB vs Redis's 50 MB after 1 KiB values become 32 B; plus 8 MiB of receive buffers per worker."],
    ["Unpipelined SET on 3 workers over Ethernet", "149 k vs Redis 206 k with kvpi's workers only 128 % busy; not yet diagnosed."],
    ["Single-queue NIC; one board", "Unpipelined Ethernet is capped for every server by cpu0; the method transfers, the numbers do not."],
  ];
  lim.forEach(([h, b], i) => {
    const y = 2.95 + i * 1.75;
    box(s, 0.75, y, 9.2, 1.58);
    T(s, h, { x: 1.05, y: y + 0.14, w: 8.7, h: 0.45, fontSize: 16.5, bold: true });
    T(s, b, { x: 1.05, y: y + 0.62, w: 8.7, h: 0.9, fontSize: 14.5, color: C.muted });
  });
  T(s, "Next steps", { x: 10.35, y: 2.3, w: 8.9, h: 0.5, fontSize: 21, bold: true, color: C.red });
  card(s, 10.35, 2.95, 8.9, 3.4, "v7: the missing Redis features (written, not yet compiled)", "Per-thread write-ahead log with a per-stripe sequence number; fork-free snapshots taken stripe by stripe; streaming replication; Lua scripts that lock their keys' stripes in sorted order; Redis-Cluster slots with MOVED and CROSSSLOT. Then each feature on and off against Redis and Valkey.", { hs: 17.5, bs: 15 });
  card(s, 10.35, 6.55, 8.9, 3.35, "More Pi-specific work", "NEON 64-byte buckets comparing 8 tags per instruction; huge pages for the arena at 10 M keys; returning emptied slab pages; building the owner-forwarding design on the Pi to confirm the analysis; a multi-queue PCIe network card.", { hs: 17.5, bs: 15 });
}

// ---------------------------------------------------------------- references (IEEE style)
{
  const refs1 = [
    "[1]  Redis Ltd., “Redis,” version 8.12.0, 2026. [Online]. Available: https://redis.io",
    "[2]  Linux Foundation, “Valkey: an open source, in-memory data store,” version 9.2.1, 2026. [Online]. Available: https://valkey.io",
    "[3]  DragonflyDB Ltd., “Dragonfly,” version 2.1, 2026. [Online]. Available: https://github.com/dragonflydb/dragonfly",
    "[4]  Snap Inc., “KeyDB: a multithreaded fork of Redis,” version 6.3.4. [Online]. Available: https://github.com/Snapchat/KeyDB",
    "[5]  Microsoft Research, “Garnet: a remote cache-store,” version 2.2.14, 2026. [Online]. Available: https://github.com/microsoft/garnet",
    "[6]  B. Chandramouli, G. Prasaad, D. Kossmann, J. Levandoski, J. Hunter, and M. Barnett, “FASTER: A concurrent key-value store with in-place updates,” in Proc. ACM SIGMOD, Houston, TX, USA, 2018, pp. 275–290.",
    "[7]  H. Lim, D. Han, D. G. Andersen, and M. Kaminsky, “MICA: A holistic approach to fast in-memory key-value storage,” in Proc. USENIX NSDI, Seattle, WA, USA, 2014, pp. 429–444.",
    "[8]  Z. Metreveli, N. Zeldovich, and M. F. Kaashoek, “CPHash: A cache-partitioned hash table,” in Proc. ACM PPoPP, New Orleans, LA, USA, 2012, pp. 319–320.",
    "[9]  C. Lameter, “Effective synchronization on Linux/NUMA systems,” in Proc. Gelato Federation Meeting, San Jose, CA, USA, 2005.",
  ];
  const refs2 = [
    "[10]  P. E. McKenney and J. D. Slingwine, “Read-copy update: Using execution history to solve concurrency problems,” in Proc. PDCS, Las Vegas, NV, USA, 1998, pp. 509–518.",
    "[11]  J. Axboe, “Efficient IO with io_uring,” 2019. [Online]. Available: https://kernel.dk/io_uring.pdf",
    "[12]  J. M. Mellor-Crummey and M. L. Scott, “Algorithms for scalable synchronization on shared-memory multiprocessors,” ACM Trans. Comput. Syst., vol. 9, no. 1, pp. 21–65, Feb. 1991.",
    "[13]  G. M. Amdahl, “Validity of the single processor approach to achieving large scale computing capabilities,” in Proc. AFIPS Spring Joint Comput. Conf., 1967, pp. 483–485.",
    "[14]  J. D. C. Little, “A proof for the queuing formula: L = λW,” Oper. Res., vol. 9, no. 3, pp. 383–387, 1961.",
    "[15]  J. L. Hennessy and D. A. Patterson, Computer Architecture: A Quantitative Approach, 6th ed. Cambridge, MA, USA: Morgan Kaufmann, 2017.",
    "[16]  D. B. Kirk and W. W. Hwu, Programming Massively Parallel Processors: A Hands-on Approach, 4th ed. Morgan Kaufmann, 2022.",
    "[17]  Arm Ltd., “Arm Cortex-A76 Core Technical Reference Manual,” rev. r4p1; Raspberry Pi Ltd., “Raspberry Pi 5 product brief” and “RP1 peripherals,” 2023–2024.",
    "[18]  Redis Ltd., “Redis serialization protocol specification.” [Online]. Available: https://redis.io/docs/latest/develop/reference/protocol-spec/",
  ];
  [[refs1, "References (1 of 2)"], [refs2, "References (2 of 2)"]].forEach(([refs, t]) => {
    const s = content(t);
    T(s, refs.map((r, k) => ({ text: r, options: { breakLine: k < refs.length - 1 } })), { x: 0.75, y: 2.2, w: 18.5, h: 8.0, fontSize: 15.5, paraSpaceAfter: 11 });
  });
}

// ---------------------------------------------------------------- thank you
{
  const s = pres.addSlide({ masterName: "PLAIN" });
  s.addImage({ path: LOGO, x: 0.9, y: 1.0, w: 2.6, h: 1.358, altText: "RV College of Engineering logo" });
  T(s, "Thank you", { x: 0.9, y: 4.4, w: 11, h: 1.4, fontSize: 64, bold: true, color: C.red });
  T(s, "Questions and discussion", { x: 0.9, y: 5.9, w: 11, h: 0.6, fontSize: 24, color: C.muted });
  T(s, FOOT, { x: 0.9, y: 10.45, w: 11.5, h: 0.4, fontSize: 14, color: C.muted });
  s.addShape(pres.shapes.RECTANGLE, { x: 12.85, y: 0, w: 7.15, h: 11.25, fill: { color: C.green }, line: { color: C.green, width: 0 } });
  const bars = [["Redis 8.12, 4 cores", 1.024], ["Valkey 9.2.1, 4 cores", 1.090], ["kvpi, 3 cores", 1.977]];
  T(s, "Pipelined GET over gigabit Ethernet (million req/s)", { x: 13.4, y: 1.4, w: 6.0, h: 0.8, fontSize: 15, color: C.mist });
  bars.forEach(([l, v], i) => {
    const y = 2.6 + i * 2.0, bw = 2.2 * v;
    T(s, l, { x: 13.4, y, w: 6, h: 0.45, fontSize: 15, color: C.white });
    s.addShape(pres.shapes.RECTANGLE, { x: 13.4, y: y + 0.55, w: bw, h: 0.6, fill: { color: i === 2 ? C.white : C.sage }, line: { color: C.green, width: 0 } });
    T(s, v.toFixed(2) + " M", { x: 13.4 + bw + 0.15, y: y + 0.55, w: 1.4, h: 0.6, fontSize: 15, bold: true, color: C.white, valign: "middle" });
  });
}

pres.writeFile({ fileName: OUT }).then((f) => console.log("wrote", f));
