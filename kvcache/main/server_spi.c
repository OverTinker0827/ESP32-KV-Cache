/* SPI transport: the ESP8266 is the WiFi co-processor (it owns the radio, TCP and the clients);
 * this chip keeps its radio off and serves the cache. One loop on core 1 drives the link.
 *
 * Wiring (VSPI): MOSI 23, MISO 19, SCK 18, CS 5  <->  ESP8266 HSPI D7, D6, D5, D8.
 * Physical layer (measured, results/spilink_test*.log): SPI mode 1, 16 MHz, pin drive 1, CS idles
 * LOW (ESP8266 GPIO15 must be low when it boots) and is pulsed around each transaction, 20 us idle
 * gap after each transaction. Raw frames fail 2-10 % of the time, so every frame is protected:
 *
 * Exchange (master = this chip): write a 32-byte frame, poll the 32-bit status until it shows
 * this frame's sequence number, then read the slave's 32-byte reply frame.
 *   frame: [0] seq  [1] type | rx_full<<4  [2] conn  [3] len  [4..27] payload  [28..31] crc32
 *   type: 0 none, 1 data, 2 open (slave->master), 3 close
 *   rx_full (master->slave): bit per connection whose receive buffer is nearly full
 *   status: [7:0] seq of the last frame applied  bit 8 crc bad  bit 9 more pending
 *           [19:16] connections whose ESP8266->client buffer is nearly full  [31:24] 0xA5
 * Recovery: bad CRC or lost status -> write the same frame again (the slave ignores a repeated
 * seq and keeps its reply); bad reply CRC -> read again (the slave's buffer is unchanged).
 * The protocol is mirrored in spilink/esp8266_bridge/esp8266_bridge.ino. */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <inttypes.h>
#include "driver/spi_master.h"
#include "driver/gpio.h"
#include "esp_timer.h"
#include "esp_rom_sys.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "common.h"
#include "resp.h"
#include "cmd.h"
#include "kv.h"
#include "route.h"
#include "server.h"
#include <sys/select.h>

/* Owner-based build (CONFIG_KV_CORES_OWNER): this loop on core 1 owns half of the 8 shards; a
 * command for a key owned by core 0 is forwarded (lock-free ring + eventfd wake, route.c) to the
 * owner task on core 0. Big-value streaming touches the engine directly, so it is off when routed
 * (values then fit in grown buffers, as in Entry 7's owner server). */

#define PIN_MOSI 23
#define PIN_MISO 19
#define PIN_SCK 18
#define PIN_CS 5
#define NCONN 4
#define PAY 24
#define BIG_BUF (RESP_MAX_BULK + 1024)
enum { T_NONE = 0, T_DATA = 1, T_OPEN = 2, T_CLOSE = 3 };
#define ST_MAGIC 0xA5u
#define ST_BAD (1u << 8)
#define ST_MORE (1u << 9)

static const char *TAG = "srv_spi";
static spi_device_handle_t dev;

typedef struct {
    int open, closing;
    uint8_t *rx, *tx;
    size_t rlen, rcap, tlen, toff, tcap;
    /* big values stream through the normal buffers instead of growing them from the heap */
    kv_stream_t *st;       /* SET whose value is larger than the receive buffer */
    int streaming;
    size_t st_left;
    int gstream;           /* GET whose reply is larger than the transmit buffer */
    uint8_t gkey[256];
    size_t gkl, goff, gtotal;
} sconn_t;
static sconn_t C[NCONN];
static int g_excl = -1; /* connection streaming a big value: the others wait (no torn reads) */

/* link statistics (printed every 5 s while there is traffic) */
static uint32_t n_ex, n_rewrite, n_reread, n_fail, b_in, b_out;

static uint32_t crc32b(const uint8_t *p, size_t n)
{
    uint32_t c = 0xFFFFFFFF;
    while (n--) {
        c ^= *p++;
        for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320 & (0u - (c & 1)));
    }
    return ~c;
}

static inline void pulse(void)
{
    gpio_set_level(PIN_CS, 1);
    esp_rom_delay_us(2);
    gpio_set_level(PIN_CS, 0);
}

static void xfer(const uint8_t *tx, uint8_t *rx, int n)
{
    spi_transaction_t t = {.length = n * 8, .tx_buffer = tx, .rx_buffer = rx};
    pulse();
    spi_device_polling_transmit(dev, &t);
    pulse();
    esp_rom_delay_us(20);
}

static uint32_t read_status(void)
{
    uint8_t tx[5] = {0x04}, rx[5];
    xfer(tx, rx, 5);
    return rx[1] | rx[2] << 8 | rx[3] << 16 | (uint32_t)rx[4] << 24;
}

static void write_frame(const uint8_t *f)
{
    uint8_t tx[34] = {0x02, 0x00}, rx[34];
    memcpy(tx + 2, f, 32);
    xfer(tx, rx, 34);
}

static void read_frame(uint8_t *r)
{
    uint8_t tx[34] = {0x03, 0x00}, rx[34];
    xfer(tx, rx, 34);
    memcpy(r, rx + 2, 32);
}

/* one protected exchange; returns 0 and the status, or -1 if the slave does not answer */
static int exchange(const uint8_t *f, uint8_t *r, uint32_t *st)
{
    for (int w = 0; w < 8; w++) {
        if (w) n_rewrite++;
        write_frame(f);
        int64_t t0 = esp_timer_get_time();
        uint32_t s = 0;
        int got = 0;
        while (esp_timer_get_time() - t0 < 3000) {
            s = read_status();
            if ((s >> 24) == ST_MAGIC && (s & 0xFF) == f[0]) {
                got = 1;
                break;
            }
        }
        if (!got || (s & ST_BAD)) continue;
        for (int k = 0; k < 4; k++) {
            if (k) n_reread++;
            read_frame(r);
            uint32_t rc;
            memcpy(&rc, r + 28, 4);
            if (r[0] == f[0] && rc == crc32b(r, 28)) {
                *st = s;
                n_ex++;
                return 0;
            }
        }
    }
    n_fail++;
    return -1;
}

static void conn_free(sconn_t *c)
{
    if (c->st) {
        if (c->streaming) kv_stream_abort(c->st);
        free(c->st);
    }
    if (g_excl == (int)(c - C)) g_excl = -1;
    free(c->rx);
    free(c->tx);
    memset(c, 0, sizeof *c);
}

/* "*3\r\n$3\r\nSET\r\n$<kl>\r\n<key>\r\n$<vl>\r\n" complete at p? -> header length, else 0 */
static int set_stream_header(const uint8_t *p, size_t n, const uint8_t **key, size_t *kl, size_t *vl)
{
    if (n < 16 || memcmp(p, "*3\r\n$3\r\n", 8) != 0) return 0;
    if ((p[8] | 0x20) != 's' || (p[9] | 0x20) != 'e' || (p[10] | 0x20) != 't' || p[11] != '\r' || p[12] != '\n' ||
        p[13] != '$')
        return 0;
    size_t i = 14, v = 0;
    while (i < n && p[i] >= '0' && p[i] <= '9') v = v * 10 + (p[i++] - '0');
    if (i + 2 > n || p[i] != '\r' || p[i + 1] != '\n' || v == 0 || v > 255) return 0;
    i += 2;
    *key = p + i;
    *kl = v;
    i += v;
    if (i + 3 > n || p[i] != '\r' || p[i + 1] != '\n' || p[i + 2] != '$') return 0;
    i += 3;
    v = 0;
    while (i < n && p[i] >= '0' && p[i] <= '9') v = v * 10 + (p[i++] - '0');
    if (i + 2 > n || p[i] != '\r' || p[i + 1] != '\n') return 0;
    *vl = v;
    return i + 2;
}

/* streamed SET: move value bytes from rx into the store; on the last byte commit and reply */
static void stream_feed(sconn_t *c)
{
    size_t used = 0;
    if (c->st_left) {
        size_t take = c->rlen < c->st_left ? c->rlen : c->st_left;
        kv_stream_write(c->st, c->rx, take);
        c->st_left -= take;
        used = take;
    }
    if (!c->st_left && c->rlen - used >= 2) {
        used += 2; /* trailing CRLF of the bulk string */
        c->streaming = 0;
        g_excl = -1;
        int rc = kv_stream_commit(c->st);
        static const char ok[] = "+OK\r\n";
        static const char oom[] = "-OOM command not allowed when used memory > 'maxmemory'.\r\n";
        const char *m = rc == KV_OK ? ok : oom;
        size_t n = strlen(m);
        memcpy(c->tx, m, n); /* tx was empty when the stream began */
        c->tlen = n;
        c->toff = 0;
        g_stats[0].cmds++;
    }
    memmove(c->rx, c->rx + used, c->rlen - used);
    c->rlen -= used;
}

/* streamed GET: refill the drained transmit buffer with the next piece of the reply */
static void gstream_fill(sconn_t *c)
{
    size_t total = 0;
    size_t n = kv_get_range(c->gkey, c->gkl, c->goff, c->tx, c->tcap, &total);
    if (!total || (c->gtotal && total != c->gtotal)) { /* deleted meanwhile (cannot happen: exclusive) */
        if (c->goff == 0) {
            memcpy(c->tx, "$-1\r\n", 5);
            n = 5;
        } else {
            c->closing = 1; /* reply already started: the only safe end is closing */
            n = 0;
        }
        c->gstream = 0;
    } else {
        c->gtotal = total;
        c->goff += n;
        if (c->goff >= total) c->gstream = 0;
    }
    c->tlen = n;
    c->toff = 0;
    if (!c->gstream) g_excl = -1;
}

static int conn_open(sconn_t *c)
{
    conn_free(c);
    c->rx = malloc(CONFIG_KV_RX_BUF);
    c->tx = malloc(CONFIG_KV_TX_BUF);
    if (!c->rx || !c->tx) {
        conn_free(c);
        return -1;
    }
    c->rcap = CONFIG_KV_RX_BUF;
    c->tcap = CONFIG_KV_TX_BUF;
    c->open = 1;
    g_stats[0].conns++;
    return 0;
}

static int grow(uint8_t **b, size_t *cap, size_t want)
{
    uint8_t *nb = realloc(*b, want);
    if (!nb) return -1;
    *b = nb;
    *cap = want;
    return 0;
}

static void put_err(sconn_t *c, obuf_t *o, const char *e)
{
    size_t n = strlen(e);
    if (o->cap - o->len >= n) {
        memcpy(o->buf + o->len, e, n);
        o->len += n;
    }
    c->closing = 1;
}

/* run every complete command in the receive buffer (only when the previous replies are sent) */
static void process(sconn_t *c)
{
    if (!c->open || c->closing || c->toff < c->tlen) return;
    if (g_excl >= 0 && g_excl != (int)(c - C)) return; /* another connection is streaming a big value */
    if (c->gstream) {
        gstream_fill(c);
        return;
    }
    if (c->streaming) {
        stream_feed(c);
        if (c->streaming || c->toff < c->tlen) return;
    }
    if (c->rlen == 0) return;
    if (c->tcap > CONFIG_KV_TX_BUF) grow(&c->tx, &c->tcap, CONFIG_KV_TX_BUF); /* shrink after a big reply */
    int64_t t0 = esp_timer_get_time();
    obuf_t o = {.buf = c->tx, .len = 0, .cap = c->tcap};
    arg_t argv[RESP_MAX_ARGS];
    size_t off = 0;
    uint32_t ncmd = 0, cyc = 0;
    while (off < c->rlen) {
        int argc;
        size_t need;
        int r = resp_parse(c->rx + off, c->rlen - off, argv, &argc, &need);
        if (r == 0) {
            if (need > c->rcap) {
                /* a SET whose value cannot fit the receive buffer: stream it into the store */
                const uint8_t *key;
                size_t kl, vl;
                int hl = set_stream_header(c->rx + off, c->rlen - off, &key, &kl, &vl);
                if (!KV_ROUTED && hl && o.len == 0 && (c->st || (c->st = malloc(sizeof(kv_stream_t))))) {
                    kv_stream_begin(c->st, key, kl, vl); /* on failure: inactive stream -> -OOM */
                    c->streaming = 1;
                    c->st_left = vl;
                    g_excl = (int)(c - C);
                    off += hl;
                    memmove(c->rx, c->rx + off, c->rlen - off);
                    c->rlen -= off;
                    off = 0;
                    stream_feed(c);
                    return; /* tx is empty here; the reply comes at commit */
                }
                if (hl && !KV_ROUTED) break; /* send the earlier replies first, then stream */
                if (off == 0 && (need > BIG_BUF || grow(&c->rx, &c->rcap, need + 64) < 0))
                    put_err(c, &o, "-ERR request too large\r\n"), off = c->rlen;
            }
            break;
        }
        if (r < 0) {
            put_err(c, &o, "-ERR Protocol error\r\n");
            off = c->rlen;
            break;
        }
        if (o.cap - o.len < CMD_MIN_ROOM) break; /* send these replies first */
        uint32_t c0 = ccount();
        int rc = cmd_exec(argc, argv, &o);
        if (rc == KV_ENOROOM) {
            if (o.len) break; /* flush first, run it again afterwards */
            if (!KV_ROUTED && argc == 2 && argv[0].n == 3 && (argv[0].p[0] | 0x20) == 'g' && (argv[0].p[1] | 0x20) == 'e' &&
                (argv[0].p[2] | 0x20) == 't' && argv[1].n <= sizeof c->gkey) {
                /* a GET reply larger than the transmit buffer: stream it in buffer-sized pieces */
                memcpy(c->gkey, argv[1].p, argv[1].n);
                c->gkl = argv[1].n;
                c->goff = c->gtotal = 0;
                c->gstream = 1;
                g_excl = (int)(c - C);
                off += r;
                ncmd++;
                memmove(c->rx, c->rx + off, c->rlen - off);
                c->rlen -= off;
                gstream_fill(c);
                g_stats[0].cmds += ncmd;
                return;
            }
            size_t cap = o.cap;
            while (rc == KV_ENOROOM && cap < BIG_BUF) { /* one reply larger than the buffer */
                cap = cap * 2 > BIG_BUF ? BIG_BUF : cap * 2;
                if (grow(&c->tx, &c->tcap, cap) < 0) break;
                o.buf = c->tx;
                o.cap = c->tcap;
                rc = cmd_exec(argc, argv, &o);
            }
            if (rc == KV_ENOROOM) {
                put_err(c, &o, "-ERR reply too large\r\n");
                off = c->rlen;
                break;
            }
        }
        cyc += ccount() - c0;
        off += r;
        ncmd++;
        if (rc == 1) { /* QUIT */
            c->closing = 1;
            break;
        }
    }
    memmove(c->rx, c->rx + off, c->rlen - off);
    c->rlen -= off;
    c->tlen = o.len;
    c->toff = 0;
    if (ncmd) {
        g_stats[0].cmds += ncmd;
        g_stats[0].batches++;
        g_stats[0].exec_cycles += cyc;
        hist_add(g_stats[0].svc_hist, (uint32_t)(esp_timer_get_time() - t0));
    }
}

static void spi_task(void *arg)
{
    uint8_t seq = 1;
    uint32_t st = 0;
    int rr = 0, idle = 0;
    int64_t t_stat = esp_timer_get_time();
    ESP_LOGI(TAG, "SPI link loop on core %d", xPortGetCoreID());
    for (;;) {
        uint8_t f[32] = {0}, r[32];
        f[0] = seq;
        uint8_t rx_full = 0;
        for (int i = 0; i < NCONN; i++)
            if (C[i].open && C[i].rcap - C[i].rlen < 2 * PAY) rx_full |= 1 << i; /* slave holds its data */
        /* what to send: a close whose replies are out, else data (round robin, not to a full slave buffer) */
        int sent_conn = -1, sent_len = 0, sent_close = 0;
        for (int k = 0; k < NCONN && sent_conn < 0; k++) {
            int i = (rr + k) % NCONN;
            sconn_t *c = &C[i];
            if (!c->open) continue;
            if (c->toff < c->tlen && !(st & (1u << (16 + i)))) {
                sent_len = c->tlen - c->toff > PAY ? PAY : (int)(c->tlen - c->toff);
                f[1] = T_DATA;
                f[2] = i;
                f[3] = sent_len;
                memcpy(f + 4, c->tx + c->toff, sent_len);
                sent_conn = i;
            } else if (c->closing && c->toff >= c->tlen) {
                f[1] = T_CLOSE;
                f[2] = i;
                sent_conn = i;
                sent_close = 1;
            }
        }
        rr = (rr + 1) % NCONN;
        f[1] |= rx_full << 4;
        uint32_t crc = crc32b(f, 28);
        memcpy(f + 28, &crc, 4);
        if (exchange(f, r, &st) < 0) {
            vTaskDelay(pdMS_TO_TICKS(10)); /* slave not answering (resetting?): retry the same frame */
            continue;
        }
        seq = seq == 255 ? 1 : seq + 1;
        if (sent_conn >= 0) {
            sconn_t *c = &C[sent_conn];
            if (sent_close) conn_free(c);
            else {
                c->toff += sent_len;
                b_out += sent_len;
            }
        }
        int t = r[1] & 15, ci = r[2], len = r[3];
        if (ci < NCONN && len <= PAY) {
            sconn_t *c = &C[ci];
            if (t == T_OPEN) {
                if (conn_open(c) < 0) ESP_LOGW(TAG, "no memory for connection %d", ci);
            } else if (t == T_CLOSE) {
                conn_free(c);
            } else if (t == T_DATA && c->open && len) {
                if (c->rcap - c->rlen < (size_t)len) { /* cannot happen: rx_full holds the slave back */
                    ESP_LOGW(TAG, "connection %d: receive buffer overflow", ci);
                } else {
                    memcpy(c->rx + c->rlen, r + 4, len);
                    c->rlen += len;
                    b_in += len;
                }
            }
        }
        /* run whatever is ready: new commands, the next piece of a streamed value, waiting connections */
        for (int i = 0; i < NCONN; i++)
            if (C[i].open) process(&C[i]);
        if (sent_conn >= 0 || t != T_NONE || (st & ST_MORE)) {
            idle = 0;
        } else if (++idle > 50) { /* quiet link: poll gently, sweep expired keys, let other work run */
#if CONFIG_KV_CORES_OWNER
            kv_active_expire_mask(64, 0xAA); /* only the shards this core owns */
#else
            kv_active_expire(64);
#endif
            vTaskDelay(1);
            idle = 40;
        }
        int64_t now = esp_timer_get_time();
        if (now - t_stat > 5000000) {
            if (b_in || b_out)
                printf("SPISTAT exchanges/s=%" PRIu32 " in_B/s=%" PRIu32 " out_B/s=%" PRIu32 " rewrites=%" PRIu32
                       " rereads=%" PRIu32 " failed=%" PRIu32 "\n",
                       n_ex / 5, b_in / 5, b_out / 5, n_rewrite, n_reread, n_fail);
            n_ex = b_in = b_out = 0;
            t_stat = now;
        }
    }
}

#if CONFIG_KV_CORES_OWNER
/* core 0's half of the data: execute calls forwarded by the SPI loop, sweep expired keys when idle */
static void owner0_task(void *arg)
{
    int fd = route_wake_fd(0);
    for (;;) {
        fd_set rs;
        FD_ZERO(&rs);
        FD_SET(fd, &rs);
        struct timeval tv = {.tv_sec = 0, .tv_usec = 20000};
        int n = select(fd + 1, &rs, NULL, NULL, &tv);
        if (n > 0) route_wake_clear(0);
        route_service(0);
        if (n == 0) kv_active_expire_mask(64, 0x55);
    }
}
#endif

void server_start(void)
{
    gpio_reset_pin(PIN_CS);
    gpio_set_direction(PIN_CS, GPIO_MODE_OUTPUT);
    gpio_set_level(PIN_CS, 0);
    spi_bus_config_t bc = {.mosi_io_num = PIN_MOSI, .miso_io_num = PIN_MISO, .sclk_io_num = PIN_SCK,
                           .quadwp_io_num = -1, .quadhd_io_num = -1, .max_transfer_sz = 64};
    ESP_ERROR_CHECK(spi_bus_initialize(SPI3_HOST, &bc, SPI_DMA_DISABLED));
    spi_device_interface_config_t dc = {
        .mode = 1, .clock_speed_hz = CONFIG_KV_SPI_HZ, .spics_io_num = -1, .queue_size = 1};
    ESP_ERROR_CHECK(spi_bus_add_device(SPI3_HOST, &dc, &dev));
    gpio_set_drive_capability(PIN_SCK, GPIO_DRIVE_CAP_1);
    gpio_set_drive_capability(PIN_MOSI, GPIO_DRIVE_CAP_1);
    gpio_set_drive_capability(PIN_CS, GPIO_DRIVE_CAP_1);
#if KV_ROUTED
    route_start();
#endif
#if CONFIG_KV_CORES_OWNER
    xTaskCreatePinnedToCore(owner0_task, "kv_owner0", 4096, NULL, 5, NULL, 0);
#endif
    xTaskCreatePinnedToCore(spi_task, "kv_spi", 8192, NULL, 5, NULL, 1);
    ESP_LOGI(TAG, "SPI bridge master at %d Hz (WiFi on the ESP8266)", CONFIG_KV_SPI_HZ);
}
