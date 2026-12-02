// WiFi co-processor for the ESP32 cache: joins WiFi, accepts Redis clients on port 6379 and moves
// their bytes to/from the ESP32 over SPI. It never parses Redis; the ESP32 does all the work.
//
// Wiring (ESP8266 hardware SPI slave): MOSI GPIO13/D7, MISO GPIO12/D6, SCK GPIO14/D5, CS GPIO15/D8.
// Link protocol (mirrored in kvcache/main/server_spi.c, the master):
//   frame: [0] seq  [1] type | rx_full<<4  [2] conn  [3] len  [4..27] payload  [28..31] crc32
//   type: 0 none, 1 data, 2 open (to master), 3 close
//   status: [7:0] seq applied  bit 8 crc bad  bit 9 more pending
//           [19:16] connections whose to-client buffer is nearly full  [31:24] 0xA5
// The SPI interrupt only moves bytes between ring buffers; loop() does all WiFi/TCP work.
#include <ESP8266WiFi.h>
#include <SPISlave.h>  // only so its low-level driver (hspi_slave.c) is compiled in
extern "C" {
#include "hspi_slave.h"
}
#include "wifi_creds.h"

#define NCONN 4
#define PAY 24
#define RING 2048  // power of two
enum { T_NONE = 0, T_DATA = 1, T_OPEN = 2, T_CLOSE = 3 };
enum { S_FREE, S_OPENING, S_OPEN, S_CLOSE_REQ, S_CLOSE_SENT, S_MCLOSED };
#define ST_MAGIC 0xA5000000u
#define ST_BAD (1u << 8)
#define ST_MORE (1u << 9)

// Everything the SPI interrupt runs lives in IRAM. The Arduino SPISlave wrapper's callbacks run
// from flash, and the ESP8266 cannot execute flash code while the flash is busy (WiFi reading
// its settings at boot, for example): with the ESP32 polling the link, that crashed the chip with
// Exception 0 inside WiFi.mode(). So we register our own IRAM handler with the low-level driver
// (whose interrupt handler is already IRAM) and write the reply registers ourselves.
struct Ring {
  uint8_t b[RING];
  volatile uint32_t h = 0, t = 0;  // h: producer index, t: consumer index (free-running)
  inline __attribute__((always_inline)) uint32_t used() const { return h - t; }
  inline __attribute__((always_inline)) uint32_t space() const { return RING - (h - t); }
  inline __attribute__((always_inline)) void reset() { h = t = 0; }
};

static Ring rq[NCONN];  // client -> ESP32 (loop produces, ISR consumes)
static Ring tq[NCONN];  // ESP32 -> client (ISR produces, loop consumes)
static volatile uint8_t state[NCONN];
static WiFiServer server(6379);
static WiFiClient cl[NCONN];
static volatile uint8_t last_seq = 0;
static volatile uint32_t isr_frames = 0, isr_bad = 0, isr_dup = 0, overflow = 0;
static uint8_t rr = 0;

static uint32_t IRAM_ATTR crc32b(const uint8_t *p, size_t n) {
  uint32_t c = 0xFFFFFFFF;
  while (n--) {
    c ^= *p++;
    for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320 & (0u - (c & 1)));
  }
  return ~c;
}

static inline void IRAM_ATTR set_status(uint32_t s) { SPI1WS = s; }

static void IRAM_ATTR set_reply(const uint8_t *r) {  // 32 bytes into the slave's read buffer W8..W15
  for (int w = 0; w < 8; w++)
    SPI1W(8 + w) = (uint32_t)r[4 * w] | (uint32_t)r[4 * w + 1] << 8 | (uint32_t)r[4 * w + 2] << 16 |
                   (uint32_t)r[4 * w + 3] << 24;
}

static uint32_t IRAM_ATTR flags_now() {
  uint32_t f = 0;
  for (int i = 0; i < NCONN; i++) {
    if (tq[i].space() < 2 * PAY) f |= 1u << (16 + i);
    uint8_t s = state[i];
    if (s == S_OPENING || (s == S_CLOSE_REQ) || ((s == S_OPEN || s == S_CLOSE_REQ) && rq[i].used())) f |= ST_MORE;
  }
  return f;
}

static void IRAM_ATTR on_frame(void *arg, uint8_t *d, uint8_t len) {
  (void)arg;
  uint32_t crc = (uint32_t)d[28] | (uint32_t)d[29] << 8 | (uint32_t)d[30] << 16 | (uint32_t)d[31] << 24;
  uint8_t seq = d[0];
  if (len < 32 || crc != crc32b(d, 28)) {
    isr_bad++;
    set_status(ST_MAGIC | ST_BAD | seq);
    return;
  }
  if (seq == last_seq) {  // the master repeated a frame we applied: keep the reply we already have
    isr_dup++;
    set_status(ST_MAGIC | seq | flags_now());
    return;
  }
  isr_frames++;
  uint8_t type = d[1] & 15, mfull = d[1] >> 4, c = d[2], n = d[3];
  if (c < NCONN && n <= PAY) {
    if (type == T_DATA && (state[c] == S_OPEN || state[c] == S_CLOSE_REQ)) {
      if (tq[c].space() >= n) {
        for (int i = 0; i < n; i++) tq[c].b[(tq[c].h + i) & (RING - 1)] = d[4 + i];
        tq[c].h += n;
      } else
        overflow++;
    } else if (type == T_CLOSE && state[c] != S_FREE) {
      state[c] = S_MCLOSED;
    }
  }
  // reply: pending open first, then data (round robin, not to a full master buffer), then close
  uint8_t r[32];
  for (int i = 0; i < 32; i++) r[i] = 0;
  r[0] = seq;
  int done = 0;
  for (int k = 0; k < NCONN && !done; k++)
    if (state[k] == S_OPENING) {
      r[1] = T_OPEN, r[2] = k, state[k] = S_OPEN, done = 1;
    }
  for (int k = 0; k < NCONN && !done; k++) {
    int i = (rr + k) & (NCONN - 1);
    uint8_t s = state[i];
    if ((s == S_OPEN || s == S_CLOSE_REQ) && rq[i].used() && !(mfull & (1 << i))) {
      uint32_t m = rq[i].used();
      if (m > PAY) m = PAY;
      for (uint32_t j = 0; j < m; j++) r[4 + j] = rq[i].b[(rq[i].t + j) & (RING - 1)];
      rq[i].t += m;
      r[1] = T_DATA, r[2] = i, r[3] = m, done = 1;
    }
  }
  rr = (rr + 1) & (NCONN - 1);
  for (int k = 0; k < NCONN && !done; k++)
    if (state[k] == S_CLOSE_REQ && rq[k].used() == 0) {
      r[1] = T_CLOSE, r[2] = k, state[k] = S_CLOSE_SENT, done = 1;
    }
  uint32_t rc = crc32b(r, 28);
  r[28] = rc, r[29] = rc >> 8, r[30] = rc >> 16, r[31] = rc >> 24;
  set_reply(r);
  last_seq = seq;
  set_status(ST_MAGIC | seq | flags_now());
}

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < NCONN; i++) state[i] = S_FREE;
  WiFi.persistent(false);
  hspi_slave_onData(on_frame);  // only the data-received callback: the others stay NULL (skipped)
  hspi_slave_begin(4, nullptr);
  set_status(ST_MAGIC);  // seq 0: the master never uses it
  WiFi.mode(WIFI_STA);
  WiFi.setSleepMode(WIFI_NONE_SLEEP);  // no modem sleep: lower and steadier latency
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.println("\nBRIDGE START");
}

static void loop_conn(int i) {
  WiFiClient &k = cl[i];
  uint8_t s = state[i];
  if (s == S_OPENING || s == S_OPEN) {
    // client -> ring
    int av = k.available();
    while (av > 0 && rq[i].space() > 0) {
      uint32_t h = rq[i].h, off = h & (RING - 1);
      uint32_t chunk = RING - off;  // contiguous room
      if (chunk > rq[i].space()) chunk = rq[i].space();
      if (chunk > (uint32_t)av) chunk = av;
      int got = k.read(rq[i].b + off, chunk);
      if (got <= 0) break;
      rq[i].h = h + got;  // publish after the copy
      av -= got;
    }
    if (!k.connected() && k.available() == 0) {
      noInterrupts();
      if (state[i] == S_OPEN || state[i] == S_OPENING) state[i] = S_CLOSE_REQ;
      interrupts();
    }
  }
  s = state[i];
  if (s == S_OPEN || s == S_CLOSE_REQ || s == S_MCLOSED) {
    // ring -> client
    while (tq[i].used()) {
      uint32_t t = tq[i].t, off = t & (RING - 1);
      uint32_t chunk = RING - off;
      if (chunk > tq[i].used()) chunk = tq[i].used();
      size_t w = k.write(tq[i].b + off, chunk);
      if (w == 0) break;
      tq[i].t = t + w;
    }
  }
  // free the slot: both sides done, or the ESP32 closed it and the client is already gone
  // (a gone client never drains tq: this used to leave the slot stuck forever)
  static uint32_t gone_since[NCONN];
  bool gone = !k.connected();
  if (!gone || s == S_FREE) gone_since[i] = 0;
  else if (!gone_since[i]) gone_since[i] = millis() | 1;
  bool stale = gone_since[i] && millis() - gone_since[i] > 5000;  // safety net for any other path
  if (s == S_CLOSE_SENT || (s == S_MCLOSED && (tq[i].used() == 0 || gone)) || stale) {
    gone_since[i] = 0;
    k.stop();
    noInterrupts();
    rq[i].reset();
    tq[i].reset();
    state[i] = S_FREE;
    interrupts();
  }
}

void loop() {
  static bool up = false;
  static uint32_t t_stat = 0;
  if (!up && WiFi.status() == WL_CONNECTED) {
    up = true;
    server.begin();
    server.setNoDelay(true);
    Serial.printf("BRIDGE READY ip=%s port=6379 rssi=%d\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
  }
  if (!up) {
    static uint32_t t_join = millis();
    if (millis() - t_join > 10000) {  // join stuck (e.g. router refusing a quick re-association): retry
      t_join = millis();
      Serial.printf("BRIDGE WiFi status=%d, retrying join\n", (int)WiFi.status());
      WiFi.disconnect();
      WiFi.begin(WIFI_SSID, WIFI_PASS);
    }
    return;
  }
  if (server.hasClient()) {
    int slot = -1;
    for (int i = 0; i < NCONN; i++)
      if (state[i] == S_FREE) {
        slot = i;
        break;
      }
    WiFiClient nc = server.accept();
    if (slot < 0) {
      nc.stop();  // all 4 connections in use
    } else {
      nc.setNoDelay(true);
      cl[slot] = nc;
      rq[slot].reset();
      tq[slot].reset();
      state[slot] = S_OPENING;  // the ISR announces it to the ESP32
    }
  }
  for (int i = 0; i < NCONN; i++)
    if (state[i] != S_FREE) loop_conn(i);
  if (millis() - t_stat > 10000) {
    t_stat = millis();
    Serial.printf("BRIDGE frames=%u crc_bad=%u repeats=%u overflow=%u heap=%u slots=%d%d%d%d\n", (unsigned)isr_frames,
                  (unsigned)isr_bad, (unsigned)isr_dup, (unsigned)overflow, ESP.getFreeHeap(), state[0], state[1],
                  state[2], state[3]);
  }
}
