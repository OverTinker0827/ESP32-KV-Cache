// Phase 2 review deck, same format as the team's Phase 1 review deck (20 x 11.25 in, Inter,
// cream / dark green / RV red). Results are the ones measured up to the end of Phase 2
// (results.md Entries 1-5). Build: node build_deck.js  ->  ESP32_KV_Cache_Phase2_Review.pptx
const pptxgen = require("pptxgenjs");
const path = require("path");

const OUT = path.join(__dirname, "ESP32_KV_Cache_Phase2_Review.pptx");
const LOGO = path.join(__dirname, "rvce_logo.png");
const C = {
  bg: "FAF7F0", green: "20342E", red: "9D0517", ink: "161616", muted: "5E6B66", beige: "ECE6D8",
  tan: "A8917E", white: "FFFFFF", line: "E2DBCD", rowAlt: "FBF9F4", pink: "F6E7E7",
};
const F = "Inter";
const FOOT = "Parallel Key-Value Cache on a Dual-Core ESP32  ·  Phase 2 Review";

const pres = new pptxgen();
pres.defineLayout({ name: "R20", width: 20, height: 11.25 });
pres.layout = "R20";
pres.title = "Parallel Key-Value Cache on a Dual-Core ESP32 - Phase 2 Review";
pres.author = "Preetham Chandra, Ruthvik Hegde, Saathwika";
pres.theme = { headFontFace: F, bodyFontFace: F };

pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.bg },
  margin: [0.5, 0.75, 0.9, 0.75],
  objects: [
    { image: { x: 0.72, y: 0.5, w: 1.75, h: 0.914, path: LOGO, altText: "RV College of Engineering logo" } },
    { text: { text: FOOT, options: { x: 0.75, y: 10.45, w: 12, h: 0.4, fontFace: F, fontSize: 14, color: C.muted, margin: 0 } } },
    { placeholder: { options: { name: "title", type: "title", x: 3.45, y: 0.42, w: 15.8, h: 0.95, fontFace: F, fontSize: 46, bold: true, color: C.red, valign: "middle", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "sub", type: "body", x: 3.45, y: 1.32, w: 15.8, h: 0.55, fontFace: F, fontSize: 21, color: C.muted, valign: "top", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 18.55, y: 10.45, w: 0.7, h: 0.4, fontFace: F, fontSize: 14, color: C.muted, align: "right" },
});
pres.defineSlideMaster({ title: "PLAIN", background: { color: C.bg } });

// ---------------------------------------------------------------- helpers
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

// ---------------------------------------------------------------- 1. title
{
  const s = pres.addSlide({ masterName: "PLAIN" });
  s.addImage({ path: LOGO, x: 0.9, y: 1.0, w: 2.6, h: 1.358, altText: "RV College of Engineering logo" });
  T(s, "PHASE 2 REVIEW  ·  PROGRESS REPORT", { x: 0.9, y: 3.15, w: 11, h: 0.4, fontSize: 17, bold: true, color: C.muted, charSpacing: 2 });
  T(s, "Parallel Key-Value Cache on a Dual-Core ESP32", { x: 0.9, y: 3.75, w: 11.3, h: 1.9, fontSize: 50, bold: true, color: C.red });
  T(s, "A Redis-compatible in-memory cache in C that splits its work across both cores of an ESP32, measured step by step against a MicroPython baseline", {
    x: 0.9, y: 5.95, w: 11, h: 1.1, fontSize: 21, color: C.ink });
  T(s, [
    { text: "Presented by:", options: { bold: true, breakLine: true } },
    { text: "Preetham Chandra      1RV23CS182", options: { breakLine: true } },
    { text: "Ruthvik Hegde            1RV23CS204", options: { breakLine: true } },
    { text: "Saathwika                    1RV23CS207" },
  ], { x: 0.9, y: 7.55, w: 8, h: 1.7, fontSize: 19 });
  T(s, [{ text: "Mentor: ", options: { bold: true } }, { text: "Dr. Azra Nasreen" }], { x: 0.9, y: 9.55, w: 8, h: 0.45, fontSize: 19 });
  // right panel: two cores owning 8 shards over one shared SRAM bus (the deck's motif)
  s.addShape(pres.shapes.RECTANGLE, { x: 12.85, y: 0, w: 7.15, h: 11.25, fill: { color: C.green }, line: { color: C.green, width: 0 } });
  const cx = [13.75, 16.75];
  ["Core 0", "Core 1"].forEach((n, i) => {
    rbox(s, cx[i], 1.6, 2.4, 1.1, C.green, C.white, 0.08);
    T(s, n, { x: cx[i], y: 1.6, w: 2.4, h: 1.1, fontSize: 20, bold: true, color: C.white, align: "center", valign: "middle" });
  });
  for (let k = 0; k < 8; k++) {
    const own = k % 2;
    const x = 13.55 + k * 0.7;
    const x0 = cx[own] + 1.2, x1 = x + 0.25;
    s.addShape(pres.shapes.LINE, { x: Math.min(x0, x1), y: 2.7, w: Math.max(0.01, Math.abs(x1 - x0)), h: 2.2, line: { color: "8FA39B", width: 1 }, flipH: x1 < x0 });
    s.addShape(pres.shapes.RECTANGLE, { x, y: 4.9, w: 0.5, h: 0.5, fill: { color: own ? C.white : "C9D3CF" }, line: { color: C.white, width: 0.75 } });
  }
  T(s, "8 shards, each owned by one core", { x: 13.55, y: 5.55, w: 5.6, h: 0.4, fontSize: 14, color: "C9D3CF", align: "center" });
  [0, 1].forEach((i) => s.addShape(pres.shapes.LINE, { x: cx[i] + 1.2, y: 5.95, w: 0, h: 0.65, line: { color: "8FA39B", width: 1 } }));
  s.addShape(pres.shapes.RECTANGLE, { x: 13.55, y: 6.6, w: 5.55, h: 0.5, fill: { color: "34493F" }, line: { color: "8FA39B", width: 0.75 } });
  T(s, "shared SRAM bus", { x: 13.55, y: 6.6, w: 5.55, h: 0.5, fontSize: 14, color: C.white, align: "center", valign: "middle" });
  s.addShape(pres.shapes.LINE, { x: 16.33, y: 7.1, w: 0, h: 0.65, line: { color: "8FA39B", width: 1 } });
  rbox(s, 14.55, 7.75, 3.55, 1.0, C.green, C.white, 0.06);
  T(s, "520 KB SRAM", { x: 14.55, y: 7.75, w: 3.55, h: 1.0, fontSize: 17, color: C.white, align: "center", valign: "middle" });
  T(s, "Owner-based sharding on the ESP32: 1.78x on two cores", { x: 13.2, y: 10.55, w: 6.5, h: 0.4, fontSize: 13, color: "C9D3CF" });
}

// ---------------------------------------------------------------- 2. abstract
{
  const s = content("Abstract");
  s.addShape(pres.shapes.RECTANGLE, { x: 0.75, y: 2.3, w: 10.4, h: 7.6, fill: { color: C.green }, line: { color: C.green, width: 0 } });
  T(s, [
    { text: "Small IoT gateways often need a local cache that several tasks and clients can share. The ESP32 has two processor cores, yet most embedded caches run on one, and the usual desktop answers (locks, worker pools, queues) behave differently on a chip with 520 KB of SRAM, no data cache and one shared memory bus.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 10 } },
    { text: "We built a Redis-compatible key-value cache in C for the ESP32 and used it to test, one technique at a time, how parallel-architecture ideas actually pay off on this hardware.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 10 } },
    { text: "Against our baseline, microredis on MicroPython, the optimized C engine is 179-487x faster on one core. Splitting the data between the two cores reaches 1.78x, close to what the shared memory bus allows, and adaptive load balancing recovers up to 1.59x when the traffic is skewed." },
  ], { x: 1.2, y: 2.75, w: 9.5, h: 6.8, fontSize: 19, color: C.white });
  const steps = [
    ["Baseline", "Port microredis to C, then build a fast single-core engine to beat."],
    ["Parallelise", "Phase 1: locks, sharding, core ownership and queues on two cores."],
    ["Balance", "Phase 2: adaptive load balancing under skew and under a busy core."],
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
  const s = content("Outline", "From the baseline to a balanced two-core cache");
  const items = [
    ["Background", "Key-value caches, the ESP32, parallel basics"], ["Problem and motivation", "What we solve and why it matters"],
    ["Literature survey", "KV stores, synchronisation, load balancing"], ["Baseline and research gaps", "Prior work we start from, and what is missing"],
    ["Objectives and architecture", "What we build and how it fits together"], ["Methodology", "How every technique is measured"],
    ["Phases 1 and 2", "What we tried, what we chose, and the results"], ["Next phase and plan", "Phase 3 goals, testing plan, references"],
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
  const s = content("Introduction and background", "A key-value cache is a shared notebook that many clients read and write");
  T(s, "Key-value cache", { x: 0.75, y: 2.3, w: 9, h: 0.5, fontSize: 22, bold: true });
  T(s, "Clients store a value under a key and read it back later. Everything stays in RAM, so answers come back in microseconds. Redis made this model popular; its text protocol (RESP) is what our cache speaks, so any Redis client works.", { x: 0.75, y: 2.9, w: 9, h: 1.6, fontSize: 17 });
  const ex = [["SET sensor:7:temp 23.5", "+OK"], ["GET sensor:7:temp", "\"23.5\""], ["GET sensor:9:temp", "(nil): not stored"]];
  ex.forEach(([q, a], i) => {
    const y = 4.75 + i * 0.85;
    rbox(s, 0.75, y, 5.3, 0.65, C.green, C.green, 0.08);
    T(s, q, { x: 0.95, y, w: 5.0, h: 0.65, fontSize: 15.5, color: C.white, valign: "middle" });
    T(s, "→", { x: 6.15, y, w: 0.5, h: 0.65, fontSize: 18, color: C.muted, valign: "middle" });
    rbox(s, 6.7, y, 3.05, 0.65, C.beige, C.beige, 0.08);
    T(s, a, { x: 6.9, y, w: 2.8, h: 0.65, fontSize: 15.5, valign: "middle" });
  });
  T(s, "Every request is tiny: one optimized GET or SET on the ESP32 takes about 2.5 microseconds, roughly 600 clock cycles. Any coordination between cores has to cost less than that to be worth it.", { x: 0.75, y: 7.5, w: 9, h: 1.5, fontSize: 17, color: C.muted });
  T(s, "The ESP32 in brief", { x: 10.6, y: 2.3, w: 8.6, h: 0.5, fontSize: 22, bold: true });
  const facts = [
    ["Two Xtensa LX6 cores at 240 MHz", "A small shared-memory multiprocessor running FreeRTOS in SMP mode."],
    ["520 KB of on-chip SRAM, shared", "Both cores reach it over one bus. There is no data cache, so no cache-coherence traffic."],
    ["Atomic compare-and-swap (S32C1I)", "The hardware primitive behind every lock and lock-free structure we build."],
    ["Both cores free for the cache", "Networking is handled by an external network module, so tasks on both cores can serve cache requests."],
  ];
  facts.forEach(([h, b], i) => card(s, 10.6, 2.95 + i * 1.75, 8.65, 1.55, h, b, { hs: 17, bs: 15 }));
}

// ---------------------------------------------------------------- 5. parallel computing on the ESP32
{
  const s = content("Parallel computing on the ESP32", "Two cores share one memory, so the cost of working together decides the speed-up");
  ["Core 0", "Core 1"].forEach((n, i) => {
    const x = 1.2 + i * 4.2;
    rbox(s, x, 2.6, 3.4, 1.2, C.green, C.green, 0.08);
    T(s, n, { x, y: 2.6, w: 3.4, h: 1.2, fontSize: 20, bold: true, color: C.white, align: "center", valign: "middle" });
    T(s, "cache worker", { x, y: 3.9, w: 3.4, h: 0.4, fontSize: 14, color: C.muted, align: "center" });
    s.addShape(pres.shapes.LINE, { x: x + 1.7, y: 4.35, w: 0, h: 1.0, line: { color: C.tan, width: 1.5 } });
  });
  rbox(s, 1.2, 5.35, 7.6, 0.75, C.beige, C.tan, 0.06);
  T(s, "one shared SRAM bus (arbitrated)", { x: 1.2, y: 5.35, w: 7.6, h: 0.75, fontSize: 16, align: "center", valign: "middle" });
  s.addShape(pres.shapes.LINE, { x: 5.0, y: 6.1, w: 0, h: 0.8, line: { color: C.tan, width: 1.5 } });
  rbox(s, 2.5, 6.9, 5.0, 1.0, C.white, C.tan, 0.06);
  T(s, "520 KB SRAM: cache data and both cores' stacks", { x: 2.6, y: 6.9, w: 4.8, h: 1.0, fontSize: 14.5, align: "center", valign: "middle" });
  T(s, "Measured: when both cores work at once, one operation slows from 3.29 to 3.66 us (+11 %) just from sharing the bus.", { x: 1.2, y: 8.25, w: 7.6, h: 1.0, fontSize: 15, italic: true, color: C.muted });
  const cards = [
    ["Shared-memory multiprocessor", "Both cores see the same data. That makes sharing easy, and races easy too: a shared counter without atomics lost 316 updates in 0.4 s."],
    ["Synchronisation cost", "A lock adds about 0.84 us to a 2.3-3 us operation. On two cores a contended lock can erase the whole gain."],
    ["Bus and memory ceiling", "Even with no locks at all, two cores reach 1.78x, not 2x: a parallel efficiency of 89 %."],
    ["Amdahl's law and interference", "Any serial step, such as one task that hands out requests, caps the total speed-up; so does background work that steals time from a core."],
  ];
  cards.forEach(([h, b], i) => card(s, 9.6, 2.3 + i * 1.95, 9.65, 1.75, h, b, { hs: 18, bs: 15.5 }));
}

// ---------------------------------------------------------------- 6. four ways to use two cores
{
  const s = content("Four ways to use two cores", "Classical parallel designs for a shared data structure, as we built them");
  const designs = [
    ["Shared table + lock", "Both cores use one table and take turns through a lock (mutex, spinlock, readers-writer or seqlock).", "Simple; lock contention limits it", "lock"],
    ["Sharded table", "The table is split into shards, each with its own lock. Cores collide only on the same shard.", "Less contention; still pays for locks", "shard"],
    ["Owner-based (shared-nothing)", "Each core owns half the shards and is the only one that touches them. No locks at all.", "Best scaling; requests must reach the owner", "own"],
    ["Pipeline (producer-consumer)", "A receiver task parses requests and hands them to worker tasks through a queue or ring buffer.", "Clean split; the handoff cost decides everything", "pipe"],
  ];
  designs.forEach(([h, b, t, kind], i) => {
    const x = 0.75 + i * 4.68, w = 4.42;
    box(s, x, 2.3, w, 7.4);
    T(s, h, { x: x + 0.28, y: 2.5, w: w - 0.5, h: 0.9, fontSize: 19, bold: true, color: C.red });
    const dy = 3.55;
    if (kind === "lock" || kind === "shard") {
      ["C0", "C1"].forEach((c, k) => {
        rbox(s, x + 0.45 + k * 2.2, dy, 1.3, 0.6, C.green, C.green, 0.06);
        T(s, c, { x: x + 0.45 + k * 2.2, y: dy, w: 1.3, h: 0.6, fontSize: 14, bold: true, color: C.white, align: "center", valign: "middle" });
      });
      if (kind === "lock") {
        rbox(s, x + 0.45, dy + 1.0, 3.5, 0.9, C.beige, C.tan, 0.06);
        T(s, "one table + one lock", { x: x + 0.45, y: dy + 1.0, w: 3.5, h: 0.9, fontSize: 14, align: "center", valign: "middle" });
      } else {
        for (let k = 0; k < 4; k++) {
          rbox(s, x + 0.45 + k * 0.9, dy + 1.0, 0.75, 0.9, C.beige, C.tan, 0.06);
          T(s, "lock", { x: x + 0.45 + k * 0.9, y: dy + 1.0, w: 0.75, h: 0.9, fontSize: 11, align: "center", valign: "middle" });
        }
      }
    } else if (kind === "own") {
      ["C0", "C1"].forEach((c, k) => {
        rbox(s, x + 0.45 + k * 2.2, dy, 1.3, 0.6, C.green, C.green, 0.06);
        T(s, c, { x: x + 0.45 + k * 2.2, y: dy, w: 1.3, h: 0.6, fontSize: 14, bold: true, color: C.white, align: "center", valign: "middle" });
        for (let j = 0; j < 2; j++) rbox(s, x + 0.45 + k * 2.2 + j * 0.68, dy + 1.0, 0.6, 0.9, k ? C.white : "C9D3CF", C.green, 0.06);
      });
    } else {
      rbox(s, x + 0.3, dy + 0.4, 1.3, 0.8, C.green, C.green, 0.06);
      T(s, "receiver", { x: x + 0.3, y: dy + 0.4, w: 1.3, h: 0.8, fontSize: 13, bold: true, color: C.white, align: "center", valign: "middle" });
      for (let k = 0; k < 2; k++) {
        rbox(s, x + 1.85, dy + k * 1.0, 0.9, 0.6, C.beige, C.tan, 0.06);
        T(s, "ring", { x: x + 1.85, y: dy + k * 1.0, w: 0.9, h: 0.6, fontSize: 12, align: "center", valign: "middle" });
        rbox(s, x + 2.95, dy + k * 1.0, 1.2, 0.6, C.green, C.green, 0.06);
        T(s, "worker", { x: x + 2.95, y: dy + k * 1.0, w: 1.2, h: 0.6, fontSize: 12, bold: true, color: C.white, align: "center", valign: "middle" });
      }
    }
    T(s, b, { x: x + 0.28, y: 5.85, w: w - 0.5, h: 2.1, fontSize: 16 });
    rbox(s, x + 0.28, 8.35, w - 0.56, 1.05, C.beige, C.beige, 0.08);
    T(s, t, { x: x + 0.45, y: 8.35, w: w - 0.9, h: 1.05, fontSize: 15, valign: "middle" });
  });
}

// ---------------------------------------------------------------- 7. problem statement
{
  const s = content("Problem statement", "Two cores are available; using them well is the hard part");
  s.addShape(pres.shapes.RECTANGLE, { x: 0.75, y: 2.3, w: 18.5, h: 1.75, fill: { color: C.green }, line: { color: C.green, width: 0 } });
  T(s, "Build a Redis-compatible in-memory cache for the dual-core ESP32 and find out, by measurement on the chip, which parallel-architecture techniques actually speed it up, how close they come to the two-core limit, and how they hold up when the load is uneven or one core is busy with other work.", {
    x: 1.15, y: 2.3, w: 17.7, h: 1.75, fontSize: 20, color: C.white, valign: "middle" });
  const qs = [
    ["Q1", "Speed-up", "How much faster can two cores make a cache whose operations take only 2-3 microseconds?"],
    ["Q2", "Synchronisation", "Which scheme costs least here: locks, readers-writer locks, seqlocks, or no sharing at all?"],
    ["Q3", "Load balance", "What happens when a few keys get most of the traffic, and which balancing policy recovers it?"],
    ["Q4", "Robustness", "Does the gain survive when one core is also busy with background work such as interrupts?"],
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
  const s = content("Motivation and significance", "Edge devices need fast local state, and the second core is usually wasted");
  const cards = [
    ["Edge devices keep local state", "Gateways buffer sensor readings, sessions and configuration close to where they are used, without a round trip to the cloud."],
    ["The second core is mostly idle", "Firmware usually pins one big loop to one core. A cache that uses both cores well can serve more clients on the same hardware."],
    ["Desktop answers do not transfer", "Server caches rely on large CPU caches, many cores and smart network cards. The ESP32 has none of these, so the trade-offs must be re-measured."],
    ["The existing option is slow", "microredis, a MicroPython cache, needs about 1 ms per SET and stops at 1,223 keys; garbage-collection pauses push GET latency to 4 ms."],
  ];
  cards.forEach(([h, b], i) => card(s, 0.75, 2.3 + i * 1.95, 10.2, 1.75, h, b, { hs: 18, bs: 15.5 }));
  const stats = [["487x", "faster SET than the MicroPython baseline, one core"], ["1.78x", "speed-up from the second core, no locks"], ["1.59x", "recovered by load balancing on a hot shard"]];
  stats.forEach(([n, l], i) => {
    const y = 2.3 + i * 2.6;
    box(s, 11.45, y, 7.8, 2.35, C.white);
    T(s, n, { x: 11.8, y: y + 0.2, w: 7.2, h: 1.2, fontSize: 54, bold: true, color: C.red });
    T(s, l, { x: 11.8, y: y + 1.45, w: 7.2, h: 0.75, fontSize: 17, color: C.muted });
  });
}

// ---------------------------------------------------------------- 9. literature landscape
{
  const s = content("Literature landscape", "Eighteen sources in four groups, numbered as cited (IEEE style)");
  const lanes = [
    ["Multicore key-value stores", [["2012", "CPHash [1]"], ["2012", "Masstree [2]"], ["2013", "MemC3 [3]"], ["2014", "MICA [4]"], ["2018", "FASTER [5]"]]],
    ["Synchronisation and inter-core communication", [["1983", "SPSC queue [6]"], ["1996", "MS queue [7]"], ["1998", "RCU [8]"], ["2009", "Multikernel [9]"], ["2012", "Seqlocks [10]"]]],
    ["Load balancing and hot keys", [["1999", "Work stealing [11]"], ["2001", "Two choices [12]"], ["2011", "Small cache [13]"], ["2016", "Slicer [14]"], ["2017", "NetCache [15]"]]],
    ["Baseline and platform", [["GitHub", "microredis [16]"], ["Espressif", "ESP32 TRM [17]"], ["Redis", "RESP spec [18]"]]],
  ];
  lanes.forEach(([name, items], i) => {
    const y = 2.35 + i * 1.85;
    s.addShape(pres.shapes.RECTANGLE, { x: 0.75, y, w: 3.6, h: 1.55, fill: { color: C.green }, line: { color: C.green, width: 0 } });
    T(s, name, { x: 0.95, y, w: 3.2, h: 1.55, fontSize: 16.5, bold: true, color: C.white, valign: "middle" });
    items.forEach(([yr, who], k) => {
      const x = 4.6 + k * 2.0;
      box(s, x, y, 1.85, 1.55);
      T(s, yr, { x: x + 0.12, y: y + 0.2, w: 1.65, h: 0.45, fontSize: 16, bold: true, color: C.red });
      T(s, who, { x: x + 0.12, y: y + 0.72, w: 1.65, h: 0.7, fontSize: 14 });
    });
  });
  const notes = [
    "Per-core partitioning and optimistic readers, built for servers with large caches.",
    "The handoff and read-side techniques our two-core designs are built from.",
    "Remedies for skew: stealing, choice, replicating hot keys, moving shards.",
    "What we must beat, the chip we run on, and the protocol we speak.",
  ];
  notes.forEach((n, i) => T(s, n, { x: 14.75, y: 2.35 + i * 1.85, w: 4.5, h: 1.55, fontSize: 15, italic: true, color: C.muted, valign: "middle" }));
  small(s, "Years are publication years; not to scale.");
}

// ---------------------------------------------------------------- 10-12. survey tables
function survey(title, sub, rows) {
  const s = content(title, sub);
  table(s, [["Ref. and work", "Approach", "Key contribution", "Relevance / gap for this project"]].concat(rows),
    0.75, 2.35, 18.5, [3.9, 4.9, 4.7, 5.0], { gapCol: 3, rowH: 1.3, fs: 14.5 });
}
survey("Survey: multicore key-value stores", "Partitioning data per core is the recurring idea, built for large servers", [
  ["[1] Z. Metreveli et al., \"CPHash,\" PPoPP 2012", "Hash table split into one partition per core; other cores send requests by message passing", "A partition's data stays with one core, so it is rarely locked", "Basis of our owner-based design; built for large multicore CPUs"],
  ["[2] Y. Mao et al., \"Masstree,\" EuroSys 2012", "Tree of B+-trees with optimistic, version-checked readers", "Readers never write shared memory, so reads scale across cores", "Same idea as our seqlock mode; relies on large CPU caches"],
  ["[3] B. Fan et al., \"MemC3,\" NSDI 2013", "Optimistic cuckoo hashing and CLOCK eviction for memcached", "Lock-free reads and near-LRU eviction at very low cost", "We use CLOCK eviction; it assumes one writer and server RAM"],
  ["[4] H. Lim et al., \"MICA,\" NSDI 2014", "Data partitioned per core; the network card steers each request to its owner core", "Near shared-nothing scaling for small requests", "Our dispatcher does the network card's steering in software"],
  ["[5] B. Chandramouli et al., \"FASTER,\" SIGMOD 2018", "Latch-free hash index with epoch protection and in-place updates", "Very high update rates on many threads", "Shows in-place updates beat copying; needs many threads and GBs of RAM"],
]);
survey("Survey: synchronisation and inter-core communication", "How cores hand work to each other and read shared data safely", [
  ["[6] L. Lamport, ACM TOPLAS 1983", "Single-producer, single-consumer queue with no locks", "A provably correct lock-free handoff between two parties", "Our ring from the dispatcher to each core: 1.53x vs 0.35x with FreeRTOS queues"],
  ["[7] M. M. Michael and M. L. Scott, PODC 1996", "Non-blocking multi-producer queue built on compare-and-swap", "A general, practical lock-free queue", "More atomic operations per item than our one-producer case needs"],
  ["[8] P. E. McKenney and J. D. Slingwine, PDCS 1998", "Read-copy update: readers take no lock, writers delay freeing old data", "Almost zero cost on the read side", "Delayed freeing is hard to afford in 520 KB; we chose seqlocks instead"],
  ["[9] A. Baumann et al., \"Multikernel,\" SOSP 2009", "Treat a multicore chip as a distributed system that communicates by messages", "Message passing can beat shared memory", "Supports giving each core its own data instead of sharing it"],
  ["[10] H.-J. Boehm, MSPC 2012", "Seqlocks: readers retry if a writer was active", "Fast reads when writes are rare, made correct for modern memory models", "Our seqlock mode; retries hurt at 50 % GET (p99 21.8 us)"],
]);
survey("Survey: load balancing and hot keys", "Skewed traffic breaks static partitioning; five remedies", [
  ["[11] R. D. Blumofe and C. E. Leiserson, J. ACM 1999", "Idle processors take queued work from busy ones (work stealing)", "Provably efficient dynamic load balancing", "Spill-over: the idle core takes requests from the busy one"],
  ["[12] M. Mitzenmacher, IEEE TPDS 2001", "Send each request to the less loaded of two choices", "A little choice gives a large gain in balance", "Spill-over rule: go to the owner unless it is much busier"],
  ["[13] B. Fan et al., SoCC 2011", "A small cache of the hottest items in front of partitioned servers", "Provable balance with a cache of about n log n items", "Our hot-key replication across the two cores"],
  ["[14] A. Adya et al., \"Slicer,\" OSDI 2016", "Automatic sharding that moves key ranges according to measured load", "Dynamic reassignment with damping to avoid churn", "Our shard migration with hysteresis"],
  ["[15] X. Jin et al., \"NetCache,\" SOSP 2017", "Hottest items cached in a programmable network switch", "Balances highly skewed load across storage servers", "Same goal on two cores of one chip, without special hardware"],
]);

// ---------------------------------------------------------------- 13. baseline
{
  const s = content("Prior work used as our baseline", "microredis on MicroPython, and a straightforward C port");
  T(s, "microredis [16]", { x: 0.75, y: 2.3, w: 8.6, h: 0.5, fontSize: 22, bold: true });
  T(s, [
    { text: "An open-source Redis-compatible server written in MicroPython for the ESP32: Python dictionaries for storage and an asyncio network loop.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 8 } },
    { text: "It did not run as published: we needed three small compatibility fixes and one library (bisect) before it would start. None of them touch GET or SET.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 8 } },
    { text: "Its code alone takes 107 KB of the 164 KB MicroPython heap, leaving little room for data." },
  ], { x: 0.75, y: 2.95, w: 8.6, h: 4.2, fontSize: 17 });
  T(s, "Basic C port (our first step)", { x: 0.75, y: 7.2, w: 8.6, h: 0.5, fontSize: 22, bold: true });
  T(s, "One malloc per entry, a chained hash table and a FreeRTOS mutex: the obvious port, kept as a second baseline.", { x: 0.75, y: 7.8, w: 8.6, h: 1.2, fontSize: 17 });
  const R = (t) => ({ text: t, options: { bold: true, color: C.red } });
  table(s, [
    ["Measured on the ESP32, one core", "microredis", "basic C", "optimized C"],
    ["SET per second", "891", "80,792", R("434,046")],
    ["GET per second", "1,585", "76,995", R("357,079")],
    ["DEL per second", "2,188", "99,698", R("390,579")],
    ["GET latency p50 / p99", "200 / 4,027 us", "12.8 / 17.1 us", R("2.7 / 3.2 us")],
    ["Max keys (16 B key, 32 B value)", "1,223", "3,659", R("3,869")],
    ["Bytes per key", "77+", "68", R("60")],
  ], 9.8, 2.35, 9.45, [3.6, 1.95, 1.95, 1.95], { rowH: 0.85, fs: 15.5 });
  small(s, "Same board, 240 MHz, sequential 16 B keys and 32 B values. microredis bytes per key exclude its 107 KB of code.", 8.65);
}

// ---------------------------------------------------------------- 14. comparative analysis
{
  const s = content("Comparative analysis", "No existing work combines an embedded target with measured multicore design");
  const cols = ["Runs on a\nmicrocontroller", "Data split\nper core", "Lock-free\nreads", "Adaptive load\nbalancing", "Tested under\ninterference", "Redis\nprotocol"];
  const rows = [
    ["CPHash [1]", [0, 2, 1, 0, 0, 0]], ["Masstree [2]", [0, 0, 2, 0, 0, 0]], ["MemC3 [3]", [0, 0, 2, 0, 0, 0]],
    ["MICA [4]", [0, 2, 1, 0, 0, 0]], ["Slicer [14]", [0, 2, 0, 2, 0, 0]], ["NetCache [15]", [0, 0, 0, 2, 0, 0]],
    ["microredis [16]", [2, 0, 0, 0, 0, 2]], ["This project", [2, 2, 2, 2, 2, 2]],
  ];
  const x0 = 5.6, cw = 2.25, y0 = 2.35;
  cols.forEach((c, j) => {
    s.addShape(pres.shapes.RECTANGLE, { x: x0 + j * cw, y: y0, w: cw - 0.05, h: 1.0, fill: { color: C.green }, line: { color: C.green, width: 0 } });
    T(s, c, { x: x0 + j * cw, y: y0, w: cw - 0.05, h: 1.0, fontSize: 13.5, bold: true, color: C.white, align: "center", valign: "middle" });
  });
  rows.forEach(([name, v], i) => {
    const y = y0 + 1.15 + i * 0.76, mine = name === "This project";
    box(s, 0.75, y, 18.5, 0.66, mine ? C.pink : C.white, mine ? C.red : C.line);
    T(s, name, { x: 1.0, y, w: 4.5, h: 0.66, fontSize: 16, bold: mine, color: mine ? C.red : C.ink, valign: "middle" });
    v.forEach((m, j) => {
      const cx = x0 + j * cw + cw / 2 - 0.2;
      s.addShape(pres.shapes.OVAL, { x: cx, y: y + 0.14, w: 0.38, h: 0.38, fill: { color: m === 2 ? C.red : C.white }, line: { color: m === 0 ? "C9C2B4" : C.red, width: m === 1 ? 1.75 : 1 } });
    });
  });
  const ly = 9.65;
  [[2, "addressed"], [1, "partly"], [0, "not addressed"]].forEach(([m, l], k) => {
    s.addShape(pres.shapes.OVAL, { x: 0.8 + k * 3.0, y: ly + 0.05, w: 0.32, h: 0.32, fill: { color: m === 2 ? C.red : C.white }, line: { color: m === 0 ? "C9C2B4" : C.red, width: m === 1 ? 1.75 : 1 } });
    T(s, l, { x: 1.25 + k * 3.0, y: ly, w: 2.5, h: 0.42, fontSize: 15, valign: "middle" });
  });
  T(s, "Qualitative, based on the papers surveyed; not an exhaustive claim.", { x: 10.5, y: ly, w: 8.75, h: 0.42, fontSize: 13.5, italic: true, color: C.muted, align: "right", valign: "middle" });
}

// ---------------------------------------------------------------- 15. research gaps
{
  const s = content("Research gaps", "Six gaps that shaped the project");
  const gaps = [
    ["G1", "Server results may not transfer", "O1, O2", "Multicore KV designs assume large CPU caches and many cores. The ESP32 has two cores, one bus and no data cache."],
    ["G2", "Locks are expensive next to tiny operations", "O2", "A request takes 2-3 us. A lock costs 0.84 us and a queue handoff 6.5 us: the usual tools can cost more than the work."],
    ["G3", "No measured ceiling for two-core caches", "O2", "How close can two microcontroller cores get to 2x, and what stops them?"],
    ["G4", "Skew on two cores is barely studied", "O3", "Hot-key balancing is studied for clusters, not for two cores that share one memory."],
    ["G5", "Interference is usually ignored", "O4", "On a microcontroller, interrupts and background tasks steal time from a core; benchmarks rarely include that."],
    ["G6", "Embedded caches waste memory", "O5", "The baseline needs about 153 B per key and pauses for garbage collection."],
  ];
  gaps.forEach(([g, h, o, b], i) => {
    const x = 0.75 + (i % 2) * 9.4, y = 2.3 + Math.floor(i / 2) * 2.5;
    box(s, x, y, 9.1, 2.25);
    badge(s, x + 0.35, y + 0.3, g);
    T(s, h, { x: x + 1.3, y: y + 0.28, w: 6.2, h: 0.5, fontSize: 18.5, bold: true });
    T(s, "→ " + o, { x: x + 7.4, y: y + 0.28, w: 1.4, h: 0.5, fontSize: 15, bold: true, color: C.red, align: "right" });
    T(s, b, { x: x + 0.35, y: y + 0.95, w: 8.4, h: 1.2, fontSize: 15.5 });
  });
}

// ---------------------------------------------------------------- 16. objectives
{
  const s = content("Proposed idea and objectives", "Measure every technique on the chip; keep only what the numbers support");
  s.addShape(pres.shapes.RECTANGLE, { x: 0.75, y: 2.3, w: 6.0, h: 7.6, fill: { color: C.green }, line: { color: C.green, width: 0 } });
  T(s, "CORE IDEA", { x: 1.15, y: 2.65, w: 5.2, h: 0.4, fontSize: 15, bold: true, color: "C9D3CF", charSpacing: 2 });
  T(s, "Start from a fast single-core cache, then add parallelism one technique at a time.", { x: 1.15, y: 3.2, w: 5.2, h: 2.0, fontSize: 24, bold: true, color: C.white });
  T(s, [
    { text: "Every design runs in the same firmware, on the same keys and memory layout.", options: { bullet: true, breakLine: true } },
    { text: "Speed-up is always measured against one core with no lock.", options: { bullet: true, breakLine: true } },
    { text: "A technique stays only if it wins on the chip.", options: { bullet: true } },
  ], { x: 1.15, y: 5.6, w: 5.2, h: 3.8, fontSize: 17, color: C.white, paraSpaceAfter: 10 });
  const objs = [
    ["O1", "Fast single-core engine", "Compact hash index, slab memory, no allocation per request: the bar every parallel design must clear."],
    ["O2", "Two-core synchronisation", "Compare locks, readers-writer locks, seqlocks, sharding, core ownership and queues."],
    ["O3", "Adaptive load balancing", "Spill-over, shard migration and hot-key replication for skewed traffic."],
    ["O4", "Robustness to interference", "Repeat the comparison while one core is kept busy with background work."],
    ["O5", "Memory-aware design (Phase 3)", "Per-core memory pools, denser storage and a cache that adapts to free memory."],
  ];
  objs.forEach(([o, h, b], i) => {
    const y = 2.3 + i * 1.55;
    box(s, 7.15, y, 12.1, 1.38);
    badge(s, 7.45, y + 0.48, o);
    T(s, h, { x: 8.45, y: y + 0.18, w: 10.5, h: 0.45, fontSize: 18.5, bold: true });
    T(s, b, { x: 8.45, y: y + 0.68, w: 10.5, h: 0.6, fontSize: 15.5, color: C.muted });
  });
}

// ---------------------------------------------------------------- 17. architecture
{
  const s = content("System architecture", "Networking stays outside the chip; requests are routed by key to the core that owns the data");
  const col = (x, w, head, sub, items, dark) => {
    s.addShape(pres.shapes.RECTANGLE, { x, y: 2.3, w, h: 0.95, fill: { color: dark ? C.green : C.tan }, line: { color: dark ? C.green : C.tan, width: 0 } });
    T(s, head, { x: x + 0.15, y: 2.3, w: w - 0.3, h: 0.95, fontSize: 17, bold: true, color: C.white, align: "center", valign: "middle" });
    T(s, sub, { x, y: 3.35, w, h: 0.4, fontSize: 13.5, italic: true, color: C.muted, align: "center" });
    items.forEach((it, k) => {
      box(s, x, 3.9 + k * 0.95, w, 0.8);
      T(s, it, { x: x + 0.12, y: 3.9 + k * 0.95, w: w - 0.24, h: 0.8, fontSize: 14.5, align: "center", valign: "middle" });
    });
  };
  col(0.75, 3.2, "Clients", "any Redis client", ["SET / GET / DEL", "TTL, EXPIRE, INFO", "pipelined requests"], false);
  col(4.45, 3.5, "Network module", "external, off the ESP32", ["WiFi and TCP/IP", "client connections", "byte stream to the ESP32"], false);
  col(8.45, 3.3, "Dispatcher", "lock-free", ["zero-copy RESP parser", "shard = hash(key) mod 8", "SPSC ring per core"], true);
  col(12.25, 3.4, "Core 0 worker", "owns 4 shards", ["slab arena + index", "CLOCK eviction", "TTL sweep, own shards"], true);
  col(16.0, 3.25, "Core 1 worker", "owns 4 shards", ["slab arena + index", "CLOCK eviction", "TTL sweep, own shards"], true);
  [[3.95, 4.45], [7.95, 8.45], [11.75, 12.25]].forEach(([a, b]) =>
    s.addShape(pres.shapes.LINE, { x: a, y: 2.78, w: b - a, h: 0, line: { color: C.red, width: 2, endArrowType: "triangle" } }));
  s.addShape(pres.shapes.LINE, { x: 11.75, y: 3.6, w: 4.25, h: 0, line: { color: C.red, width: 2, endArrowType: "triangle" } });
  box(s, 0.75, 7.05, 9.0, 2.55, C.white);
  T(s, "Balancer (Phase 2)", { x: 1.05, y: 7.25, w: 8.4, h: 0.45, fontSize: 18, bold: true, color: C.red });
  T(s, [
    { text: "Watches each core's queue backlog per epoch of 2,048 requests", options: { bullet: true, breakLine: true } },
    { text: "Spill-over, shard migration with hysteresis, or hot-key replicas", options: { bullet: true, breakLine: true } },
    { text: "Per-core statistics counters, merged only when read", options: { bullet: true } },
  ], { x: 1.05, y: 7.8, w: 8.4, h: 1.7, fontSize: 15.5, paraSpaceAfter: 4 });
  box(s, 10.25, 7.05, 9.0, 2.55, C.white);
  T(s, "Measurement harness", { x: 10.55, y: 7.25, w: 8.4, h: 0.45, fontSize: 18, bold: true, color: C.red });
  T(s, [
    { text: "Every design selectable at run time in one firmware", options: { bullet: true, breakLine: true } },
    { text: "CPU cycle-counter timing: p50, p99, p99.9 per operation", options: { bullet: true, breakLine: true } },
    { text: "Background-load task: keeps one core 40 % busy with interrupts and flash reads", options: { bullet: true } },
  ], { x: 10.55, y: 7.8, w: 8.4, h: 1.7, fontSize: 15.5, paraSpaceAfter: 4 });
}

// ---------------------------------------------------------------- 18. methodology
{
  const s = content("Methodology", "Eight steps; each one is measured before the next is built");
  const steps = [
    ["1", "Port and baseline", "Run microredis and a basic C port on the chip; record speed, latency and memory.", "done"],
    ["2", "Single-core engine", "Slab arena, 4-byte index slots, no lock, hot code in IRAM.", "done"],
    ["3", "Attribution", "Switch each optimisation off in turn to see what it is worth.", "done"],
    ["4", "Phase 1: two cores", "Locks, sharding, ownership and queues in one harness.", "done"],
    ["5", "Phase 2: balancing", "Skewed keys and hot shards; spill-over, migration, replication.", "done"],
    ["6", "Interference", "Repeat with one core kept 40 % busy by background work.", "done"],
    ["7", "Phase 3: memory", "Per-core pools, denser storage, adaptive memory use.", "next"],
    ["8", "Final evaluation", "Long repeated benchmarks and stress tests against the baselines.", "next"],
  ];
  steps.forEach(([n, h, b, st], i) => {
    const x = 0.75 + (i % 4) * 4.68, y = 2.35 + Math.floor(i / 4) * 3.75, w = 4.42;
    const done = st === "done";
    box(s, x, y, w, 3.4, done ? C.white : C.beige, done ? C.line : C.tan);
    s.addShape(pres.shapes.OVAL, { x: x + 0.3, y: y + 0.3, w: 0.75, h: 0.75, fill: { color: done ? C.red : C.tan }, line: { color: done ? C.red : C.tan, width: 0 } });
    T(s, n, { x: x + 0.3, y: y + 0.3, w: 0.75, h: 0.75, fontSize: 19, bold: true, color: C.white, align: "center", valign: "middle" });
    T(s, done ? "done" : "next phase", { x: x + 2.4, y: y + 0.42, w: 1.75, h: 0.45, fontSize: 13.5, bold: true, color: done ? C.green : C.red, align: "right" });
    T(s, h, { x: x + 0.3, y: y + 1.25, w: w - 0.6, h: 0.5, fontSize: 19, bold: true });
    T(s, b, { x: x + 0.3, y: y + 1.85, w: w - 0.6, h: 1.4, fontSize: 15.5, color: C.muted });
  });
}

// ---------------------------------------------------------------- 19. results: baseline -> optimized
{
  const s = content("Starting point: one core, baseline to optimized C", "Most of the gain comes from doing less work per request");
  s.addChart(pres.charts.BAR, [
    { name: "microredis", labels: ["SET", "GET", "DEL"], values: [891, 1585, 2188] },
    { name: "basic C", labels: ["SET", "GET", "DEL"], values: [80792, 76995, 99698] },
    { name: "optimized C", labels: ["SET", "GET", "DEL"], values: [434046, 357079, 390579] },
  ], Object.assign({
    x: 0.75, y: 2.3, w: 10.2, h: 7.5, barDir: "col", barGrouping: "clustered", barGapWidthPct: 60,
    chartColors: [C.tan, "5E6B66", C.red], valAxisLogScaleBase: 10, valAxisMinVal: 100, valAxisMaxVal: 1000000,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 11, dataLabelColor: C.ink, dataLabelFormatCode: "#,##0",
    catAxisLabelFontSize: 16, catAxisLabelColor: C.ink, valAxisLabelFontSize: 12, valAxisLabelColor: C.muted, valAxisLabelFormatCode: "#,##0",
    valGridLine: { color: "E4DED2", size: 0.75 }, catGridLine: { style: "none" },
    showLegend: true, legendPos: "t", legendFontSize: 14, legendColor: C.ink,
    showTitle: true, title: "Operations per second (log scale)", titleFontSize: 15, titleColor: C.muted,
  }, chartText));
  const why = [
    ["microredis → basic C: 46-91x", "No interpreter (about 2 us per loop step), one lookup per command instead of five dictionaries, no garbage-collection pauses."],
    ["basic C → optimized C: 3.9-5.4x", "No lock on the single-owner path (a lock costs 0.84 us), no malloc per entry, no sprintf in replies, hot code kept in IRAM."],
    ["Steadier and smaller", "p99 GET latency falls from 4,027 us (garbage-collection pauses) to 3.2 us, and memory per key from 77+ B to 60 B."],
  ];
  why.forEach(([h, b], i) => card(s, 11.35, 2.3 + i * 2.5, 7.9, 2.3, h, b, { hs: 18, bs: 15.5 }));
}

// ---------------------------------------------------------------- 20. phase 1: tried / result / chosen
const CHOSEN = (t) => ({ text: t, options: { bold: true, color: C.red, fill: { color: C.pink } } });
const pk = (t) => ({ text: t, options: { fill: { color: C.pink }, bold: true } });
{
  const s = content("Phase 1: what we tried and what we chose", "Two cores; speed-up over one core with no lock, 1,024 random keys");
  const r = (a, b, c, d, chosen) => chosen ? [pk(a), pk(b), pk(c), pk(d)].concat([CHOSEN(chosen)]) : null;
  table(s, [
    ["Technique", "Family", "90 % GET", "50 % GET", "Decision and reason"],
    ["Shared table + FreeRTOS mutex", "lock", "0.96x", "1.00x", "Rejected: 98.5 % of lock attempts collide"],
    ["Shared table + CAS spinlock", "lock", "1.13x", "1.19x", "Rejected: one lock still makes the cores take turns"],
    ["Shared table + readers-writer lock", "optimistic read", "1.63x", "1.35x", "Rejected: falls off as writes increase"],
    ["Shared table + seqlock", "optimistic read", "1.65x", "1.24x", "Rejected: readers retry; p99 doubles to 21.8 us"],
    ["2 shards + CAS spinlock", "sharding", "1.45x", "1.47x", "Rejected: still one lock per request"],
    ["2 shards + seqlock", "sharding", "1.69x", "1.47x", "Rejected: weak when half the requests are writes"],
    ["2 shards + readers-writer lock", "sharding", "1.68x", "1.55x", "Kept as a fallback; reused in Phase 2"],
    r("Owner-based, no lock", "shared-nothing", "1.78x", "1.76x", "CHOSEN: fastest and steadiest, p99 4.1 us"),
    ["Pipeline, FreeRTOS queue, 1 worker", "pipeline", "0.35x", "–", "Rejected: 6.5 us per handoff, more than the work"],
    ["Pipeline, FreeRTOS queue, 16 per item", "pipeline", "1.41x", "–", "Rejected: batching helps but still pays the queue"],
    r("Pipeline, lock-free SPSC ring", "pipeline", "1.53x", "–", "CHOSEN as the path that carries requests to each core"),
  ], 0.75, 2.35, 18.5, [5.4, 2.4, 1.6, 1.6, 7.5], { rowH: 0.6, fs: 14.5, hfs: 15 });
  small(s, "Pipeline designs were measured at 90 % GET only. Owner-based ownership plus the lock-free ring together form the Phase 1 design.");
}

// ---------------------------------------------------------------- 21. phase 2: tried / result / chosen
{
  const s = content("Phase 2: what we tried and what we chose", "8 shards over 2 cores; speed-up over static hashing, the Phase 1 design");
  const r = (cells, chosen) => cells.map(pk).concat([CHOSEN(chosen)]);
  table(s, [
    ["Technique", "Even load", "Mild skew", "Strong skew", "Hot shard, 90 % GET", "Hot shard, 50 % GET", "Decision and reason"],
    ["Static hashing (Phase 1)", "1.00x", "1.00x", "1.00x", "1.00x", "1.00x", "Baseline for this phase"],
    ["Round-robin + RW locks", "0.98x", "1.00x", "1.05x", "1.57x", "1.49x", "Rejected: a lock on every request, no gain on spread skew"],
    r(["Spill-over", "1.01x", "1.04x", "1.10x", "1.59x", "1.48x"], "CHOSEN for one hot shard: the idle core helps"),
    ["Shard migration", "1.05x", "1.11x", "1.18x", "1.06x", "1.06x", "Rejected alone: moved shards 28-61 times in 0.4 s"],
    r(["Migration + hysteresis", "1.00x", "1.09x", "1.18x", "1.05x", "1.05x"], "CHOSEN for spread skew: same gain, 0-2 moves"),
    ["Hot-key replication", "0.91x", "1.05x", "1.17x", "1.53x", "1.14x", "Rejected: helps reads only; 9 % slower on even load"],
  ], 0.75, 2.35, 18.5, [3.9, 1.45, 1.45, 1.55, 1.95, 1.95, 6.25], { rowH: 0.8, fs: 14.5, hfs: 14.5 });
  note(s, "Phase 2 design: migration with hysteresis plus spill-over. Migration fixes load spread over many shards; spill-over handles one hot shard, which migration cannot split.", 8.4);
  small(s, "Mild skew: Zipf 0.99; strong skew: Zipf 1.2 (mean of 3 key placements). Hot shard: 91 % of requests land on one core.", 9.55);
}

// ---------------------------------------------------------------- 22. results
{
  const s = content("Results after Phase 2", "What the chosen designs achieve on the ESP32");
  const st = [["179-487x", "faster than microredis on one core"], ["1.78x", "on two cores, owner-based (Phase 1)"], ["1.59x", "recovered on a hot shard (Phase 2)"], ["1.46x", "kept with one core 40 % busy"]];
  st.forEach(([n, l], i) => {
    const x = 0.75 + i * 4.7;
    box(s, x, 2.3, 4.4, 1.95);
    T(s, n, { x: x + 0.3, y: 2.42, w: 3.9, h: 1.0, fontSize: 42, bold: true, color: C.red });
    T(s, l, { x: x + 0.3, y: 3.45, w: 3.9, h: 0.7, fontSize: 15.5, color: C.muted });
  });
  const common = {
    barDir: "col", barGrouping: "clustered", barGapWidthPct: 50, valAxisMinVal: 0, valAxisMaxVal: 2.0, valAxisMajorUnit: 0.5,
    showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 11, dataLabelColor: C.ink, dataLabelFormatCode: "0.00",
    catAxisLabelFontSize: 12.5, catAxisLabelColor: C.ink, valAxisLabelFontSize: 12, valAxisLabelColor: C.muted, valAxisLabelFormatCode: "0.0\"x\"",
    valGridLine: { color: "E4DED2", size: 0.75 }, catGridLine: { style: "none" }, showLegend: true, legendPos: "t", legendFontSize: 13, legendColor: C.ink,
    showTitle: true, titleFontSize: 15, titleColor: C.ink, chartColors: [C.red, C.tan],
  };
  const p1 = ["Shared + CAS", "2 shards + CAS", "2 shards + RW", "2 shards + seqlock", "Owner-based", "Lock-free ring"];
  s.addChart(pres.charts.BAR, [
    { name: "Both cores free", labels: p1, values: [1.13, 1.45, 1.68, 1.69, 1.78, 1.53] },
    { name: "One core 40 % busy", labels: p1, values: [0.88, 1.01, 1.15, 1.40, 1.46, 0.85] },
  ], Object.assign({ x: 0.75, y: 4.55, w: 9.1, h: 5.45, title: "Phase 1 designs: speed-up over one core, 90 % GET" }, common, chartText));
  const p2 = ["Even", "Mild skew", "Strong skew", "Hot, 90 % GET", "Hot, 50 % GET"];
  s.addChart(pres.charts.BAR, [
    { name: "Spill-over", labels: p2, values: [1.01, 1.04, 1.10, 1.59, 1.48] },
    { name: "Migration + hysteresis", labels: p2, values: [1.00, 1.09, 1.18, 1.05, 1.05] },
  ], Object.assign({ x: 10.15, y: 4.55, w: 9.1, h: 5.45, title: "Phase 2 choices: speed-up over static hashing" }, common, chartText));
}

// ---------------------------------------------------------------- 25. concepts map
{
  const s = content("Parallel architecture concepts in this project", "Where each concept is used, and what it gave");
  table(s, [
    ["Concept", "Where we use it", "Result on the ESP32"],
    ["Data partitioning / domain decomposition", "8 shards; each core owns half (shared-nothing)", "1.78x, the best two-core design"],
    ["Mutual exclusion and spinlocks", "FreeRTOS lock vs CAS spinlock per shard", "FreeRTOS lock 0.96x; CAS sharding 1.45x"],
    ["Readers-writer locks and seqlocks", "Optimistic reads on shared or sharded tables", "Up to 1.70x at 90 % GET; weaker under writes"],
    ["Atomic operations (compare-and-swap)", "Locks, counters, ring indices (S32C1I)", "Correct counters; plain ++ lost 316 updates"],
    ["Producer-consumer and lock-free queues", "Receiver → SPSC ring → workers", "1.53x vs 0.35x with FreeRTOS queues"],
    ["Static and dynamic load balancing", "Spill-over, migration with hysteresis, replication", "Up to 1.59x on a hot shard, 1.18x on skew"],
    ["Amdahl's law and parallel efficiency", "Shared-bus ceiling; a single dispatcher as the serial stage", "89 % efficiency; 1.46x with one core 40 % busy"],
      ], 0.75, 2.35, 18.5, [5.6, 6.6, 6.3], { rowH: 0.8, fs: 15.5 });
}

// ---------------------------------------------------------------- 26. next phase goals
{
  const s = content("Goals for the next phase (Phase 3)", "Memory-aware design, then full benchmarking and stress testing");
  T(s, "Techniques to try", { x: 0.75, y: 2.3, w: 9, h: 0.5, fontSize: 21, bold: true, color: C.red });
  const tries = [
    ["Per-core memory pools", "Give each core its own slab arena so allocation never crosses cores (teammate)."],
    ["Denser storage", "Smaller entry headers, size classes that fill a 4 KB page, prefix compression for repeated key names."],
    ["Memory-aware cache", "Let the cache grow and shrink with free memory; study SRAM vs PSRAM tiering on a PSRAM board."],
    ["Large values", "Stream big values through fixed buffers instead of growing the heap."],
    ["Batching and adaptive scheduling", "Batch replies per send; pick the core layout from measured load (teammate)."],
    ["Balancer and network module", "Wire migration plus spill-over into the server, with per-core TTL sweeps; connect the external network module."],
  ];
  tries.forEach(([h, b], i) => {
    const y = 2.95 + i * 1.18;
    box(s, 0.75, y, 9.2, 1.05);
    T(s, h, { x: 1.05, y: y + 0.12, w: 8.7, h: 0.4, fontSize: 16.5, bold: true });
    T(s, b, { x: 1.05, y: y + 0.52, w: 8.7, h: 0.5, fontSize: 14, color: C.muted });
  });
  T(s, "How we will test it", { x: 10.35, y: 2.3, w: 8.9, h: 0.5, fontSize: 21, bold: true, color: C.red });
  card(s, 10.35, 2.95, 8.9, 3.3, "Benchmarks", "Throughput; p50, p95 and p99 latency; RAM per key and maximum keys; CPU use per core; energy per 1,000 requests. Engine-level and end to end through the network module, at least 5 repeated runs each, against microredis and basic C.", { hs: 18, bs: 15.5 });
  card(s, 10.35, 6.45, 8.9, 3.55, "Stress tests", "Long soak runs where every value read back is checked; connection churn; values up to 64 KB; more clients than connection slots; filling memory until eviction; hot-key storms; all repeated with one core kept busy.", { hs: 18, bs: 15.5 });
}

// ---------------------------------------------------------------- 27. expected outcomes
{
  const s = content("Expected outcomes", "What the final phase should deliver");
  const outs = [
    ["E1", "A two-core cache that keeps its speed-up end to end", "Close to the 1.78x engine ceiling, with both cores serving requests and networking kept off the chip."],
    ["E2", "More data in the same memory", "Target: at least 30 % more keys per KB than the Phase 2 engine, far beyond the 1,223-key baseline."],
    ["E3", "Large values without heap growth", "Values up to 64 KB stored and served through fixed-size buffers."],
    ["E4", "Zero wrong answers under stress", "Every stress test checks every value; correctness is a pass/fail gate, not a statistic."],
    ["E5", "A measured guide for dual-core microcontrollers", "Which parallel techniques pay off on small shared-memory chips, which do not, and why."],
  ];
  outs.forEach(([e, h, b], i) => {
    const y = 2.3 + i * 1.55;
    box(s, 0.75, y, 11.6, 1.38);
    badge(s, 1.05, y + 0.48, e);
    T(s, h, { x: 2.05, y: y + 0.18, w: 10.1, h: 0.45, fontSize: 18.5, bold: true });
    T(s, b, { x: 2.05, y: y + 0.68, w: 10.1, h: 0.6, fontSize: 15.5, color: C.muted });
  });
  s.addShape(pres.shapes.RECTANGLE, { x: 12.75, y: 2.3, w: 6.5, h: 7.6, fill: { color: C.green }, line: { color: C.green, width: 0 } });
  T(s, "WHERE WE STAND", { x: 13.15, y: 2.65, w: 5.7, h: 0.4, fontSize: 15, bold: true, color: "C9D3CF", charSpacing: 2 });
  const st = [["179-487x", "faster than the MicroPython baseline on one core"], ["1.78x", "two-core ceiling reached by owner-based sharding"], ["1.59x", "best recovery from skew (spill-over)"], ["1.46x", "kept while one core is 40 % busy"]];
  st.forEach(([n, l], i) => {
    T(s, n, { x: 13.15, y: 3.25 + i * 1.62, w: 5.8, h: 0.8, fontSize: 36, bold: true, color: C.white });
    T(s, l, { x: 13.15, y: 4.0 + i * 1.62, w: 5.8, h: 0.6, fontSize: 15, color: "C9D3CF" });
  });
}

// ---------------------------------------------------------------- 28. work plan
{
  const s = content("Phase-wise work plan", "Three phases, each ending in a reviewable milestone");
  const ph = [
    ["PHASE 1", "Baseline and parallel designs", "Completed", ["microredis running and measured on the ESP32", "Basic C port and optimized single-core engine", "Attribution of every speed-up", "Eight two-core designs and three pipeline designs"]],
    ["PHASE 2", "Load balancing and interference", "This review", ["Skewed and hot-shard workloads", "Spill-over, migration, hysteresis, replication", "All designs with one core under background load", "Best designs integrated into the cache server"]],
    ["PHASE 3", "Memory, integration and evaluation", "Next", ["Per-core memory pools and denser storage", "Memory-aware cache and large values", "Balancer, batching and the network module", "Repeated benchmarks, stress tests, final report"]],
  ];
  s.addShape(pres.shapes.LINE, { x: 1.1, y: 2.75, w: 17.8, h: 0, line: { color: C.tan, width: 1.5 } });
  ph.forEach(([p, h, st, items], i) => {
    const x = 0.75 + i * 6.2, cur = i === 1;
    s.addShape(pres.shapes.OVAL, { x: x + 0.2, y: 2.55, w: 0.4, h: 0.4, fill: { color: cur ? C.red : i === 0 ? C.green : C.tan }, line: { color: C.bg, width: 2 } });
    T(s, p, { x: x + 0.75, y: 2.5, w: 3, h: 0.5, fontSize: 16, bold: true, color: cur ? C.red : C.muted, charSpacing: 1 });
    box(s, x, 3.3, 5.95, 5.9, C.white, cur ? C.red : C.line);
    T(s, h, { x: x + 0.3, y: 3.55, w: 5.35, h: 0.9, fontSize: 19.5, bold: true });
    T(s, st, { x: x + 0.3, y: 4.5, w: 5.35, h: 0.4, fontSize: 15, italic: true, color: C.muted });
    T(s, items.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < items.length - 1 } })), { x: x + 0.3, y: 5.1, w: 5.35, h: 3.9, fontSize: 16, paraSpaceAfter: 8 });
  });
  rbox(s, 0.75, 9.45, 18.5, 0.75, C.pink, C.pink, 0.08);
  T(s, [{ text: "Key risks: ", options: { bold: true, color: C.red } }, { text: "fast instruction memory (IRAM) is nearly full; per-shard memory pools may cap the largest value; the link to the network module may become the bottleneck; energy needs a current sensor." }], { x: 1.05, y: 9.45, w: 18, h: 0.75, fontSize: 15.5, valign: "middle" });
}

// ---------------------------------------------------------------- references (IEEE style)
{
  const refs1 = [
    "[1]  Z. Metreveli, N. Zeldovich, and M. F. Kaashoek, “CPHash: A cache-partitioned hash table,” in Proc. 17th ACM SIGPLAN Symp. Principles Practice Parallel Program. (PPoPP), New Orleans, LA, USA, 2012, pp. 319–320.",
    "[2]  Y. Mao, E. Kohler, and R. T. Morris, “Cache craftiness for fast multicore key-value storage,” in Proc. 7th ACM Eur. Conf. Comput. Syst. (EuroSys), Bern, Switzerland, 2012, pp. 183–196.",
    "[3]  B. Fan, D. G. Andersen, and M. Kaminsky, “MemC3: Compact and concurrent MemCache with dumber caching and smarter hashing,” in Proc. 10th USENIX Symp. Netw. Syst. Des. Implement. (NSDI), Lombard, IL, USA, 2013, pp. 371–384.",
    "[4]  H. Lim, D. Han, D. G. Andersen, and M. Kaminsky, “MICA: A holistic approach to fast in-memory key-value storage,” in Proc. 11th USENIX Symp. Netw. Syst. Des. Implement. (NSDI), Seattle, WA, USA, 2014, pp. 429–444.",
    "[5]  B. Chandramouli, G. Prasaad, D. Kossmann, J. Levandoski, J. Hunter, and M. Barnett, “FASTER: A concurrent key-value store with in-place updates,” in Proc. ACM SIGMOD Int. Conf. Manage. Data, Houston, TX, USA, 2018, pp. 275–290.",
    "[6]  L. Lamport, “Specifying concurrent program modules,” ACM Trans. Program. Lang. Syst., vol. 5, no. 2, pp. 190–222, Apr. 1983.",
    "[7]  M. M. Michael and M. L. Scott, “Simple, fast, and practical non-blocking and blocking concurrent queue algorithms,” in Proc. 15th ACM Symp. Principles Distrib. Comput. (PODC), Philadelphia, PA, USA, 1996, pp. 267–275.",
    "[8]  P. E. McKenney and J. D. Slingwine, “Read-copy update: Using execution history to solve concurrency problems,” in Proc. Int. Conf. Parallel Distrib. Comput. Syst. (PDCS), Las Vegas, NV, USA, 1998, pp. 509–518.",
    "[9]  A. Baumann et al., “The multikernel: A new OS architecture for scalable multicore systems,” in Proc. 22nd ACM Symp. Operating Syst. Principles (SOSP), Big Sky, MT, USA, 2009, pp. 29–44.",
  ];
  const refs2 = [
    "[10]  H.-J. Boehm, “Can seqlocks get along with programming language memory models?” in Proc. ACM SIGPLAN Workshop Memory Syst. Perform. Correctness (MSPC), Beijing, China, 2012.",
    "[11]  R. D. Blumofe and C. E. Leiserson, “Scheduling multithreaded computations by work stealing,” J. ACM, vol. 46, no. 5, pp. 720–748, Sep. 1999.",
    "[12]  M. Mitzenmacher, “The power of two choices in randomized load balancing,” IEEE Trans. Parallel Distrib. Syst., vol. 12, no. 10, pp. 1094–1104, Oct. 2001.",
    "[13]  B. Fan, H. Lim, D. G. Andersen, and M. Kaminsky, “Small cache, big effect: Provable load balancing for randomly partitioned cluster services,” in Proc. 2nd ACM Symp. Cloud Comput. (SoCC), Cascais, Portugal, 2011, Art. no. 23.",
    "[14]  A. Adya et al., “Slicer: Auto-sharding for datacenter applications,” in Proc. 12th USENIX Symp. Operating Syst. Des. Implement. (OSDI), Savannah, GA, USA, 2016, pp. 739–753.",
    "[15]  X. Jin et al., “NetCache: Balancing key-value stores with fast in-network caching,” in Proc. 26th ACM Symp. Operating Syst. Principles (SOSP), Shanghai, China, 2017, pp. 121–136.",
    "[16]  M. Sury, “microredis: Redis-compatible server for MicroPython,” GitHub repository. [Online]. Available: https://github.com/mateuszsury/microredis",
    "[17]  Espressif Systems, “ESP32 Technical Reference Manual” and “ESP-IDF Programming Guide: FreeRTOS (SMP).” [Online]. Available: https://docs.espressif.com",
    "[18]  Redis Ltd., “Redis serialization protocol specification.” [Online]. Available: https://redis.io/docs/latest/develop/reference/protocol-spec/",
  ];
  [[refs1, "References (1 of 2)"], [refs2, "References (2 of 2)"]].forEach(([refs, t]) => {
    const s = content(t);
    T(s, refs.map((r, k) => ({ text: r, options: { breakLine: k < refs.length - 1 } })), { x: 0.75, y: 2.2, w: 18.5, h: 8.0, fontSize: 15.5, paraSpaceAfter: 11 });
  });
}

// ---------------------------------------------------------------- 31. thank you
{
  const s = pres.addSlide({ masterName: "PLAIN" });
  s.addImage({ path: LOGO, x: 0.9, y: 1.0, w: 2.6, h: 1.358, altText: "RV College of Engineering logo" });
  T(s, "Thank you", { x: 0.9, y: 4.4, w: 11, h: 1.4, fontSize: 64, bold: true, color: C.red });
  T(s, "Questions and discussion", { x: 0.9, y: 5.9, w: 11, h: 0.6, fontSize: 24, color: C.muted });
  T(s, FOOT, { x: 0.9, y: 10.45, w: 11, h: 0.4, fontSize: 14, color: C.muted });
  s.addShape(pres.shapes.RECTANGLE, { x: 12.85, y: 0, w: 7.15, h: 11.25, fill: { color: C.green }, line: { color: C.green, width: 0 } });
  const bars = [["microredis", 1585 / 357079], ["basic C", 76995 / 357079], ["optimized, 1 core", 1.0], ["2 cores, owner-based", 1.78]];
  T(s, "Throughput relative to one optimized core", { x: 13.4, y: 1.4, w: 6.0, h: 0.5, fontSize: 15, color: "C9D3CF" });
  bars.forEach(([l, v], i) => {
    const y = 2.4 + i * 1.75, bw = Math.max(0.06, 3.2 * v);
    T(s, l, { x: 13.4, y, w: 6, h: 0.45, fontSize: 15, color: C.white });
    s.addShape(pres.shapes.RECTANGLE, { x: 13.4, y: y + 0.55, w: bw, h: 0.55, fill: { color: i === 3 ? C.white : "8FA39B" }, line: { color: C.green, width: 0 } });
    T(s, v < 0.1 ? v.toFixed(3) + "x" : v.toFixed(2) + "x", { x: 13.4 + bw + 0.15, y: y + 0.55, w: 1.4, h: 0.55, fontSize: 15, bold: true, color: C.white, valign: "middle" });
  });
}

pres.writeFile({ fileName: OUT }).then((f) => console.log("wrote", f));
