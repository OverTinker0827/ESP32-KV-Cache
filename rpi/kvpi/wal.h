/* Write log core (v7): every successful write appends a canonical record, while it still holds its
 * stripe lock, to the calling thread's own log buffer:
 *     [u32 stripe][u32 len (bit 31 = snapshot record)][u64 lsn][RESP command, len bytes]
 * lsn = the stripe's log sequence number, incremented only for logged writes, so a stripe's records are
 * numbered 1, 2, 3, ... in the exact order its writes happened, even when different workers made them.
 * Persistence (AOF), snapshots and replication (persist.h) all consume these records; replay applies
 * each stripe's records in lsn order, which is the per-key order.
 * Records are canonical (deterministic on replay): relative TTLs become absolute wall-clock PXAT /
 * PEXPIREAT, SPOP is logged as SREM of the member it removed, INCR / APPEND as SET of the result.
 * Included by store.h after the stripe definitions. */
#pragma once
#include <pthread.h>

#define LOG_SLOTS 18          /* workers (<= 16) + replica-apply thread + "other" */
#define LOG_SLOT_OTHER (LOG_SLOTS - 1)
#define REC_HDR 16
#define REC_SNAP 0x80000000u

typedef struct {
    pthread_mutex_t mu;
    char *buf;
    size_t len, cap;
    char pad[64];
} logbuf_t;
static logbuf_t logbufs[LOG_SLOTS];
static volatile int log_on;          /* AOF or replication active */
static _Thread_local int log_mute;   /* startup replay: do not log what we apply */
static _Thread_local int log_slot = LOG_SLOT_OTHER;

/* stripes this thread holds through a script (bit i = stripe i): wr_lock/unlock become no-ops for them */
static _Thread_local uint64_t tl_held;

static inline uint64_t wall_ms(void)
{
    struct timespec t;
    clock_gettime(CLOCK_REALTIME, &t);
    return (uint64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}
/* engine deadline (monotonic ms, see kv_now_ms) -> absolute wall-clock ms */
static inline uint64_t mono_to_wall(uint64_t exp) { return wall_ms() + (exp - kv_now_ms()); }

static void buf_put(char **b, size_t *len, size_t *cap, const void *p, size_t n)
{
    if (*len + n > *cap) {
        size_t c = *cap ? *cap : 65536;
        while (c < *len + n) c *= 2;
        *b = realloc(*b, c);
        *cap = c;
    }
    memcpy(*b + *len, p, n);
    *len += n;
}

/* format one record (header + RESP array) into a growable buffer */
static void rec_format(char **b, size_t *len, size_t *cap, uint32_t sid, uint64_t lsn, int snap, int argc,
                       const char *const *argv, const size_t *argl)
{
    size_t start = *len;
    char hdr[REC_HDR] = {0};
    buf_put(b, len, cap, hdr, REC_HDR);
    char t[32];
    int n = snprintf(t, sizeof t, "*%d\r\n", argc);
    buf_put(b, len, cap, t, n);
    for (int i = 0; i < argc; i++) {
        n = snprintf(t, sizeof t, "$%zu\r\n", argl[i]);
        buf_put(b, len, cap, t, n);
        buf_put(b, len, cap, argv[i], argl[i]);
        buf_put(b, len, cap, "\r\n", 2);
    }
    uint32_t rl = (uint32_t)(*len - start - REC_HDR) | (snap ? REC_SNAP : 0);
    memcpy(*b + start, &sid, 4);
    memcpy(*b + start + 4, &rl, 4);
    memcpy(*b + start + 8, &lsn, 8);
}

/* log a write on stripe st (called with st's lock held) */
static void log_argv(stripe_t *st, int argc, const char *const *argv, const size_t *argl)
{
    if (!log_on || log_mute) return;
    uint64_t lsn = ++st->lsn;
    logbuf_t *lb = &logbufs[log_slot];
    pthread_mutex_lock(&lb->mu);
    rec_format(&lb->buf, &lb->len, &lb->cap, (uint32_t)(st - stripes), lsn, 0, argc, argv, argl);
    pthread_mutex_unlock(&lb->mu);
}
#define LOGV(st, ...)                                                                   \
    do {                                                                                \
        const char *a_[] = {__VA_ARGS__};                                               \
        size_t l_[sizeof a_ / sizeof *a_];                                              \
        for (size_t i_ = 0; i_ < sizeof a_ / sizeof *a_; i_++) l_[i_] = strlen(a_[i_]); \
        log_argv(st, (int)(sizeof a_ / sizeof *a_), a_, l_);                            \
    } while (0)

/* SET key value [PXAT wall] reflecting the key's state after the write (lock held) */
static void log_state(stripe_t *st, const char *k, size_t kl, uint64_t h)
{
    if (!log_on || log_mute) return;
    kv_val_t v;
    if (!kv_lookup(st->kv, k, kl, h, &v) || v.type != KV_T_STR) return;
    char ts[24];
    const char *argv[5] = {"SET", k, (const char *)v.v, "PXAT", ts};
    size_t argl[5] = {3, kl, v.vl, 4, 0};
    int argc = 3;
    if (v.expire_ms) {
        argl[4] = (size_t)snprintf(ts, sizeof ts, "%llu", (unsigned long long)mono_to_wall(v.expire_ms));
        argc = 5;
    }
    log_argv(st, argc, argv, argl);
}
static void log_del(stripe_t *st, const char *k, size_t kl)
{
    const char *argv[2] = {"DEL", k};
    size_t argl[2] = {3, kl};
    log_argv(st, 2, argv, argl);
}
static void log_expireat(stripe_t *st, const char *k, size_t kl, uint64_t exp_mono)
{
    char ts[24];
    const char *argv[3] = {"PEXPIREAT", k, ts};
    size_t argl[3] = {9, kl, (size_t)snprintf(ts, sizeof ts, "%llu", (unsigned long long)mono_to_wall(exp_mono))};
    log_argv(st, 3, argv, argl);
}
static void log_flushstripe(stripe_t *st)
{
    char sid[16];
    const char *argv[2] = {"KVPI.FLUSHSTRIPE", sid};
    size_t argl[2] = {16, (size_t)snprintf(sid, sizeof sid, "%u", (unsigned)(st - stripes))};
    log_argv(st, 2, argv, argl);
}
