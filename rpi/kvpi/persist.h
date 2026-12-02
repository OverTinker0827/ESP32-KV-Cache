/* Persistence and replication (v7), built on the write-log records of wal.h.
 *
 * AOF   Each thread logs into its own buffer (wal.h). The log thread swaps every buffer each tick
 *       (1 ms while replicas are attached, 10 ms otherwise), appends it to that thread's file
 *       <dir>/aof.<gen>.<slot>.kvp and, with appendfsync everysec, fdatasync()s the files once a
 *       second; with "no" it leaves flushing to the kernel. No global lock on the request path.
 * Snapshot (SAVE / BGSAVE, no fork): each stripe is serialised under its own lock as records that
 *       recreate it (SET ... PXAT, RPUSH, HSET, SADD, ZADD, PEXPIREAT), stamped with the stripe's lsn,
 *       plus a base marker per stripe. Point-in-time per stripe (a stripe's keys are consistent with
 *       each other), not across stripes.
 * BGREWRITEAOF: the log thread starts a new generation, then a snapshot is written; when it is on
 *       disk, older generations are deleted (everything in them is in the snapshot).
 * Load  snapshot (if any), then the AOF records of generations >= the snapshot's, each stripe in lsn
 *       order, skipping lsn <= that stripe's snapshot base.
 * Replication: a replica connects to the primary's replication port and receives a full sync
 *       (the snapshot stream) followed by the live record stream. The replica applies each stripe in
 *       lsn order (records of one stripe can arrive out of order when different workers logged them in
 *       the same tick: a small reorder buffer per stripe fixes that). Replicas are read-only.
 * Included at the end of store.h. */
#pragma once
#include <dirent.h>
#include <fcntl.h>
#include <netdb.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <unistd.h>

static char data_dir[512] = ".";
static int aof_mode;              /* 0 off, 1 everysec, 2 no (kernel decides) */
static volatile uint32_t aof_gen = 1, snap_gen;
static volatile int rotate_req, rotate_done;
static volatile long long last_save_s;
static volatile int bgsave_running;
static int repl_port;             /* primary: replication listener port (0 = off) */
static char repl_host[256];       /* replica: primary host */
static int repl_primary_port;     /* replica: primary replication port */
static volatile int repl_link_up;
static volatile long long repl_applied;

/* ---------------------------------------------------------------- helpers */
static int write_all(int fd, const char *p, size_t n)
{
    while (n) {
        ssize_t w = write(fd, p, n);
        if (w < 0) {
            if (errno == EINTR) continue;
            return -1;
        }
        p += w, n -= (size_t)w;
    }
    return 0;
}
static int read_all(int fd, char *p, size_t n)
{
    while (n) {
        ssize_t r = read(fd, p, n);
        if (r <= 0) {
            if (r < 0 && errno == EINTR) continue;
            return -1;
        }
        p += r, n -= (size_t)r;
    }
    return 0;
}

/* run one RESP command (a record's payload) through the dispatcher without logging or READONLY */
static _Thread_local conn_t *tl_scratch;
static void apply_resp(const char *p, size_t n)
{
    if (!tl_scratch) tl_scratch = calloc(1, sizeof *tl_scratch);
    conn_t *c = tl_scratch;
    c->rb = (char *)p, c->rlen = n, c->roff = 0, c->rcap = n;
    int argc;
    char *argv[MAXARGS];
    size_t argl[MAXARGS];
    int saved_mute = log_mute;
    tl_repl_apply = 1;
    while (parse(c, &argc, argv, argl) == 1) exec_cmd(c, argc, argv, argl);
    tl_repl_apply = 0;
    log_mute = saved_mute;
    for (int i = 0; i < c->nseg; i++) kv_blob_unref(c->seg[i].blob);
    c->nseg = 0, c->wlen = 0, c->rb = NULL, c->rlen = c->rcap = 0;
}

/* ---------------------------------------------------------------- snapshot */
typedef struct {
    char **b;
    size_t *len, *cap;
    uint32_t sid;
    uint64_t lsn;
} snapctx_t;
static void snap_rec(snapctx_t *x, int argc, const char *const *argv, const size_t *argl)
{
    rec_format(x->b, x->len, x->cap, x->sid, x->lsn, 1, argc, argv, argl);
}
typedef struct {
    snapctx_t *x;
    const uint8_t *k;
    size_t kl;
    const char *cmd;
    int n;
    const char *argv[2 + 2 * 128];
    size_t argl[2 + 2 * 128];
    char nums[128][40];
} chunk_t;
static void chunk_flush(chunk_t *ch)
{
    if (ch->n > 2) snap_rec(ch->x, ch->n, ch->argv, ch->argl);
    ch->n = 2;
}
static void chunk_add(chunk_t *ch, const char *a, size_t al)
{
    ch->argv[ch->n] = a, ch->argl[ch->n] = al, ch->n++;
    if (ch->n >= 2 + 2 * 128 - 1) chunk_flush(ch);
}
static void each_pair(void *arg, const str_t *k, const str_t *v)
{
    chunk_t *ch = arg;
    if (v && ch->n + 2 > 2 + 2 * 128) chunk_flush(ch);
    chunk_add(ch, k->d, k->len);
    if (v) chunk_add(ch, v->d, v->len);
}
static void each_zs(void *arg, const str_t *m, double s)
{
    chunk_t *ch = arg;
    if (ch->n + 2 > 2 + 2 * 128) chunk_flush(ch);
    int i = (ch->n - 2) / 2;
    int l = snprintf(ch->nums[i], sizeof ch->nums[i], "%.17g", s);
    chunk_add(ch, ch->nums[i], l);
    chunk_add(ch, m->d, m->len);
}
static void snap_entry(void *arg, const uint8_t *k, size_t kl, const kv_val_t *v)
{
    snapctx_t *x = arg;
    char ts[24];
    if (v->type == KV_T_STR) {
        const char *argv[5] = {"SET", (const char *)k, (const char *)v->v, "PXAT", ts};
        size_t argl[5] = {3, kl, v->vl, 4, 0};
        if (v->expire_ms) argl[4] = (size_t)snprintf(ts, sizeof ts, "%llu", (unsigned long long)mono_to_wall(v->expire_ms));
        snap_rec(x, v->expire_ms ? 5 : 3, argv, argl);
        return;
    }
    obj_t *o;
    memcpy(&o, v->v, sizeof o);
    static _Thread_local chunk_t ch;
    ch.x = x, ch.k = k, ch.kl = kl, ch.n = 2;
    ch.argv[1] = (const char *)k, ch.argl[1] = kl;
    int t = obj_type(o);
    if (t == OBJ_LIST) {
        ch.argv[0] = "RPUSH", ch.argl[0] = 5;
        for (long i = 0; i < (long)list_len(o); i++) {
            str_t *s = list_at(o, i);
            chunk_add(&ch, s->d, s->len);
        }
    } else if (t == OBJ_HASH || t == OBJ_SET) {
        ch.argv[0] = t == OBJ_HASH ? "HSET" : "SADD", ch.argl[0] = 4;
        dict_each(o, each_pair, &ch);
    } else {
        ch.argv[0] = "ZADD", ch.argl[0] = 4;
        zset_range(o, 0, (long)zset_len(o) - 1, each_zs, &ch);
    }
    chunk_flush(&ch);
    if (v->expire_ms) {
        const char *argv[3] = {"PEXPIREAT", (const char *)k, ts};
        size_t argl[3] = {9, kl, (size_t)snprintf(ts, sizeof ts, "%llu", (unsigned long long)mono_to_wall(v->expire_ms))};
        snap_rec(x, 3, argv, argl);
    }
}
/* serialise stripe i (its lock taken here) into b: a base marker (empty payload) + its contents */
static void snap_stripe(uint32_t i, char **b, size_t *len, size_t *cap)
{
    stripe_t *st = &stripes[i];
    wr_lock(st);
    snapctx_t x = {b, len, cap, i, st->lsn};
    rec_format(b, len, cap, i, st->lsn, 1, 0, NULL, NULL); /* base marker: lsn of this stripe's image */
    (*len) -= 4;                                            /* "*0\r\n" is not a payload */
    uint32_t zero = REC_SNAP;
    memcpy(*b + *len - REC_HDR + 4, &zero, 4);
    kv_foreach(st->kv, snap_entry, &x);
    wr_unlock(st);
}
static int snapshot_write(uint32_t gen)
{
    char tmp[600], fin[600];
    snprintf(tmp, sizeof tmp, "%s/snap.tmp", data_dir);
    snprintf(fin, sizeof fin, "%s/snap.kvp", data_dir);
    int fd = open(tmp, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) return -1;
    char hdr[16] = "KVPISNP1";
    memcpy(hdr + 8, &nstripes, 4);
    memcpy(hdr + 12, &gen, 4);
    int bad = write_all(fd, hdr, 16);
    char *b = NULL;
    size_t len = 0, cap = 0;
    for (uint32_t i = 0; i < nstripes && !bad; i++) {
        len = 0;
        snap_stripe(i, &b, &len, &cap);
        bad = write_all(fd, b, len);
    }
    free(b);
    if (!bad) bad = fdatasync(fd);
    close(fd);
    if (bad || rename(tmp, fin)) return -1;
    snap_gen = gen;
    last_save_s = (long long)(wall_ms() / 1000);
    return 0;
}
static void remove_old_aof(uint32_t below_gen)
{
    DIR *d = opendir(data_dir);
    if (!d) return;
    struct dirent *e;
    while ((e = readdir(d))) {
        unsigned g, s;
        if (sscanf(e->d_name, "aof.%u.%u.kvp", &g, &s) == 2 && g < below_gen) {
            char p[1024];
            snprintf(p, sizeof p, "%s/%s", data_dir, e->d_name);
            unlink(p);
        }
    }
    closedir(d);
}
static void *bgsave_thread(void *arg)
{
    int rewrite = (int)(intptr_t)arg;
    uint32_t gen = aof_gen;
    if (rewrite && aof_mode) { /* new generation first: every record from now on goes to it */
        rotate_done = 0;
        rotate_req = 1;
        while (!rotate_done) usleep(1000);
        gen = aof_gen;
    }
    if (snapshot_write(gen) == 0 && rewrite) remove_old_aof(gen);
    bgsave_running = 0;
    return NULL;
}

/* ---------------------------------------------------------------- replication: primary side */
typedef struct replica {
    int fd;
    pthread_mutex_t mu;
    pthread_cond_t cv;
    char *q;
    size_t qlen, qcap;
    volatile int alive;
    struct replica *next;
} replica_t;
static replica_t *replicas;
static pthread_mutex_t replicas_mu = PTHREAD_MUTEX_INITIALIZER;
static volatile int nreplicas;

static void *replica_sender(void *arg)
{
    replica_t *r = arg;
    char *b = NULL;
    size_t len = 0, cap = 0;
    char hdr[16] = "KVPISYNC";
    memcpy(hdr + 8, &nstripes, 4);
    int bad = write_all(r->fd, hdr, 16);
    for (uint32_t i = 0; i < nstripes && !bad; i++) { /* full sync: the snapshot stream */
        len = 0;
        snap_stripe(i, &b, &len, &cap);
        bad = write_all(r->fd, b, len);
    }
    if (!bad) { /* end-of-snapshot marker */
        char end[REC_HDR] = {0};
        uint32_t sid = 0xFFFFFFFEu;
        memcpy(end, &sid, 4);
        bad = write_all(r->fd, end, REC_HDR);
    }
    while (!bad) { /* live stream */
        pthread_mutex_lock(&r->mu);
        while (!r->qlen) pthread_cond_wait(&r->cv, &r->mu);
        char *q = r->q; /* swap: the queue gets our (empty) buffer, we send its contents */
        size_t ql = r->qlen, qc = r->qcap;
        r->q = b, r->qcap = cap, r->qlen = 0;
        pthread_mutex_unlock(&r->mu);
        b = q, cap = qc;
        bad = write_all(r->fd, q, ql);
    }
    r->alive = 0;
    close(r->fd);
    return NULL;
}
static void *repl_listener(void *arg)
{
    int ls = socket(AF_INET, SOCK_STREAM, 0), one = 1;
    setsockopt(ls, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    struct sockaddr_in a = {.sin_family = AF_INET, .sin_port = htons(repl_port), .sin_addr.s_addr = htonl(INADDR_ANY)};
    if (bind(ls, (void *)&a, sizeof a) || listen(ls, 16)) {
        perror("replication listen");
        return NULL;
    }
    for (;;) {
        int fd = accept(ls, NULL, NULL);
        if (fd < 0) continue;
        setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one);
        replica_t *r = calloc(1, sizeof *r);
        r->fd = fd, r->alive = 1;
        pthread_mutex_init(&r->mu, NULL);
        pthread_cond_init(&r->cv, NULL);
        pthread_mutex_lock(&replicas_mu); /* registered before the snapshot: nothing logged after it is missed */
        r->next = replicas, replicas = r, nreplicas++;
        pthread_mutex_unlock(&replicas_mu);
        pthread_t t;
        pthread_create(&t, NULL, replica_sender, r);
        pthread_detach(t);
    }
    return arg;
}

/* ---------------------------------------------------------------- the log thread (AOF + feeding replicas) */
static void *log_thread(void *arg)
{
    int fds[LOG_SLOTS];
    uint32_t fd_gen = 0, opened_gen[LOG_SLOTS] = {0};
    for (int i = 0; i < LOG_SLOTS; i++) fds[i] = -1;
    char *spare[LOG_SLOTS] = {0};
    size_t spare_cap[LOG_SLOTS] = {0};
    uint64_t last_sync = wall_ms();
    int dirty = 0;
    for (;;) {
        usleep(nreplicas ? 1000 : 10000);
        if (aof_mode && fd_gen != aof_gen) fd_gen = aof_gen;
        for (int i = 0; i < LOG_SLOTS; i++) {
            logbuf_t *lb = &logbufs[i];
            pthread_mutex_lock(&lb->mu);
            char *b = lb->buf;
            size_t n = lb->len, cap = lb->cap;
            lb->buf = spare[i], lb->cap = spare_cap[i], lb->len = 0;
            pthread_mutex_unlock(&lb->mu);
            spare[i] = b, spare_cap[i] = cap;
            if (!n) continue;
            if (aof_mode) {
                if (fds[i] < 0 || opened_gen[i] != fd_gen) {
                    if (fds[i] >= 0) fdatasync(fds[i]), close(fds[i]);
                    char p[600];
                    snprintf(p, sizeof p, "%s/aof.%u.%d.kvp", data_dir, fd_gen, i);
                    fds[i] = open(p, O_WRONLY | O_CREAT | O_APPEND, 0644);
                    opened_gen[i] = fd_gen;
                }
                if (fds[i] >= 0) write_all(fds[i], b, n), dirty = 1;
            }
            if (nreplicas) {
                pthread_mutex_lock(&replicas_mu);
                for (replica_t *r = replicas; r; r = r->next) {
                    if (!r->alive) continue;
                    pthread_mutex_lock(&r->mu);
                    buf_put(&r->q, &r->qlen, &r->qcap, b, n);
                    pthread_cond_signal(&r->cv);
                    pthread_mutex_unlock(&r->mu);
                }
                pthread_mutex_unlock(&replicas_mu);
            }
        }
        if (rotate_req) { /* BGREWRITEAOF: everything so far is in the old generation; switch */
            for (int i = 0; i < LOG_SLOTS; i++)
                if (fds[i] >= 0) fdatasync(fds[i]), close(fds[i]), fds[i] = -1;
            aof_gen++;
            rotate_req = 0;
            rotate_done = 1;
        }
        uint64_t now = wall_ms();
        if (aof_mode == 1 && dirty && now - last_sync >= 1000) { /* appendfsync everysec */
            for (int i = 0; i < LOG_SLOTS; i++)
                if (fds[i] >= 0) fdatasync(fds[i]);
            dirty = 0;
            last_sync = now;
        }
    }
    return arg;
}

/* ---------------------------------------------------------------- loading (startup, before workers) */
typedef struct {
    uint32_t sid;
    uint64_t lsn;
    const char *p;
    uint32_t len;
    uint32_t seq; /* file order, to keep the sort stable */
} rec_t;
static int rec_cmp(const void *a, const void *b)
{
    const rec_t *x = a, *y = b;
    if (x->sid != y->sid) return x->sid < y->sid ? -1 : 1;
    if (x->lsn != y->lsn) return x->lsn < y->lsn ? -1 : 1;
    return x->seq < y->seq ? -1 : x->seq > y->seq;
}
static char *slurp(const char *path, size_t *n)
{
    int fd = open(path, O_RDONLY);
    if (fd < 0) return NULL;
    struct stat sb;
    fstat(fd, &sb);
    char *b = malloc(sb.st_size + 1);
    *n = read_all(fd, b, sb.st_size) ? 0 : (size_t)sb.st_size;
    close(fd);
    return b;
}
static long long persist_load(int with_aof)
{
    long long applied = 0;
    uint64_t *base = calloc(nstripes, sizeof *base);
    log_mute = 1;
    char p[600];
    snprintf(p, sizeof p, "%s/snap.kvp", data_dir);
    size_t n = 0;
    char *b = slurp(p, &n);
    uint32_t from_gen = 0;
    if (b && n >= 16 && !memcmp(b, "KVPISNP1", 8)) {
        uint32_t ns, g;
        memcpy(&ns, b + 8, 4), memcpy(&g, b + 12, 4);
        if (ns != nstripes) {
            fprintf(stderr, "snapshot has %u stripes, server %u: start with -s %u\n", ns, nstripes, ns);
            exit(1);
        }
        from_gen = snap_gen = g;
        for (size_t o = 16; o + REC_HDR <= n;) {
            uint32_t sid, rl;
            uint64_t lsn;
            memcpy(&sid, b + o, 4), memcpy(&rl, b + o + 4, 4), memcpy(&lsn, b + o + 8, 8);
            uint32_t len = rl & ~REC_SNAP;
            if (o + REC_HDR + len > n || sid >= nstripes) break;
            base[sid] = lsn;
            if (len) apply_resp(b + o + REC_HDR, len), applied++;
            o += REC_HDR + len;
        }
    }
    free(b);
    /* AOF files of generations >= the snapshot's (only when AOF is on: stale logs in the directory
       must not be replayed into a server started without it) */
    rec_t *recs = NULL;
    size_t nr = 0, cr = 0;
    char **bufs = NULL;
    int nb = 0;
    uint32_t max_gen = from_gen;
    DIR *d = with_aof ? opendir(data_dir) : NULL;
    struct dirent *e;
    while (d && (e = readdir(d))) {
        unsigned g, s;
        if (sscanf(e->d_name, "aof.%u.%u.kvp", &g, &s) != 2 || g < from_gen) continue;
        if (g > max_gen) max_gen = g;
        snprintf(p, sizeof p, "%s/%s", data_dir, e->d_name);
        char *fb = slurp(p, &n);
        if (!fb) continue;
        bufs = realloc(bufs, (nb + 1) * sizeof *bufs), bufs[nb++] = fb;
        for (size_t o = 0; o + REC_HDR <= n;) {
            uint32_t sid, rl;
            uint64_t lsn;
            memcpy(&sid, fb + o, 4), memcpy(&rl, fb + o + 4, 4), memcpy(&lsn, fb + o + 8, 8);
            uint32_t len = rl & ~REC_SNAP;
            if (o + REC_HDR + len > n || sid >= nstripes) break; /* torn tail after a crash: stop there */
            if (nr == cr) recs = realloc(recs, (cr = cr ? cr * 2 : 4096) * sizeof *recs);
            recs[nr] = (rec_t){sid, lsn, fb + o + REC_HDR, len, (uint32_t)nr};
            nr++;
            o += REC_HDR + len;
        }
    }
    if (d) closedir(d);
    qsort(recs, nr, sizeof *recs, rec_cmp);
    for (size_t i = 0; i < nr; i++) {
        if (recs[i].lsn <= base[recs[i].sid]) continue; /* already in the snapshot */
        apply_resp(recs[i].p, recs[i].len), applied++;
        base[recs[i].sid] = recs[i].lsn;
    }
    for (uint32_t i = 0; i < nstripes; i++) stripes[i].lsn = base[i];
    aof_gen = max_gen ? max_gen + 1 : 1; /* never append to a file that may end in a torn record */
    for (int i = 0; i < nb; i++) free(bufs[i]);
    free(bufs), free(recs), free(base);
    log_mute = 0;
    return applied;
}

/* ---------------------------------------------------------------- replication: replica side */
typedef struct {
    uint64_t lsn;
    char *p;
    uint32_t len;
} pend_t;
static void *replica_thread(void *arg)
{
    int wid = (int)(intptr_t)arg; /* QSBR slot: it writes shared data like a worker */
    qs_wid = wid;
    ws = &wstats[15];
    log_slot = LOG_SLOTS - 2;
    uint64_t *next = calloc(nstripes, sizeof *next);
    pend_t **pend = calloc(nstripes, sizeof *pend);
    int *npend = calloc(nstripes, sizeof *npend), *cpend = calloc(nstripes, sizeof *cpend);
    char *buf = NULL;
    size_t cap = 0;
    for (;;) {
        repl_link_up = 0;
        struct addrinfo hints = {.ai_family = AF_INET, .ai_socktype = SOCK_STREAM}, *ai;
        char ps[16];
        snprintf(ps, sizeof ps, "%d", repl_primary_port);
        if (getaddrinfo(repl_host, ps, &hints, &ai)) {
            sleep(1);
            continue;
        }
        int fd = socket(AF_INET, SOCK_STREAM, 0), one = 1;
        if (connect(fd, ai->ai_addr, ai->ai_addrlen)) {
            freeaddrinfo(ai), close(fd), sleep(1);
            continue;
        }
        freeaddrinfo(ai);
        setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one);
        char hdr[16];
        uint32_t ns = 0;
        if (read_all(fd, hdr, 16) || memcmp(hdr, "KVPISYNC", 8) || (memcpy(&ns, hdr + 8, 4), ns != nstripes)) {
            fprintf(stderr, "replica: bad sync header (primary stripes %u, here %u)\n", ns, nstripes);
            close(fd), sleep(1);
            continue;
        }
        qs_quiescent(wid);
        for (uint32_t i = 0; i < nstripes; i++) { /* full sync: start from an empty dataset */
            stripe_t *st = &stripes[i];
            wr_lock(st);
            kv_flush(st->kv);
            wr_unlock(st);
            next[i] = 1, npend[i] = 0;
        }
        repl_link_up = 1;
        int snapping = 1;
        for (;;) {
            char h[REC_HDR];
            qs_offline(wid); /* blocking read: holds nothing */
            if (read_all(fd, h, REC_HDR)) break;
            qs_quiescent(wid);
            uint32_t sid, rl;
            uint64_t lsn;
            memcpy(&sid, h, 4), memcpy(&rl, h + 4, 4), memcpy(&lsn, h + 8, 8);
            if (sid == 0xFFFFFFFEu) {
                snapping = 0;
                continue;
            }
            uint32_t len = rl & ~REC_SNAP;
            if (len > cap) buf = realloc(buf, cap = len);
            if (read_all(fd, buf, len) || sid >= nstripes) break;
            if (rl & REC_SNAP) { /* full-sync image */
                if (!len) next[sid] = lsn + 1; /* base marker */
                else apply_resp(buf, len), repl_applied++;
                continue;
            }
            (void)snapping;
            if (lsn < next[sid]) continue; /* already in the image */
            if (lsn > next[sid]) {          /* early: hold it until the gap is filled */
                if (npend[sid] == cpend[sid]) pend[sid] = realloc(pend[sid], (cpend[sid] = cpend[sid] ? cpend[sid] * 2 : 16) * sizeof **pend);
                char *cp = malloc(len);
                memcpy(cp, buf, len);
                pend[sid][npend[sid]++] = (pend_t){lsn, cp, len};
                continue;
            }
            apply_resp(buf, len), repl_applied++, next[sid]++;
            for (int again = 1; again;) { /* drain held records that are now in order */
                again = 0;
                for (int i = 0; i < npend[sid]; i++)
                    if (pend[sid][i].lsn == next[sid]) {
                        apply_resp(pend[sid][i].p, pend[sid][i].len), repl_applied++, next[sid]++;
                        free(pend[sid][i].p);
                        pend[sid][i--] = pend[sid][--npend[sid]];
                        again = 1;
                    }
            }
        }
        close(fd);
        qs_offline(wid);
        sleep(1); /* link lost: reconnect and full-sync again */
    }
    return NULL;
}

/* ---------------------------------------------------------------- startup and commands */
static void persist_start(int nw)
{
    for (int i = 0; i < LOG_SLOTS; i++) pthread_mutex_init(&logbufs[i].mu, NULL);
    if (aof_mode || repl_port) log_on = 1;
    if (aof_mode) mkdir(data_dir, 0755);
    {
        ws = &wstats[14];
        long long n = persist_load(aof_mode != 0); /* the snapshot is always loaded if present (like dump.rdb) */
        if (n) fprintf(stderr, "loaded %lld records from %s\n", n, data_dir);
        ws = NULL;
    }
    pthread_t t;
    if (log_on) pthread_create(&t, NULL, log_thread, NULL), pthread_detach(t);
    if (repl_port) pthread_create(&t, NULL, repl_listener, NULL), pthread_detach(t);
    if (repl_host[0]) {
        repl_readonly = 1;
        pthread_create(&t, NULL, replica_thread, (void *)(intptr_t)nw), pthread_detach(t);
    }
}

static int persist_cmd(conn_t *c, uint64_t w, int argc, char **argv, size_t *argl)
{
    if (w == CW("save")) {
        if (snapshot_write(aof_gen) == 0) WLIT(c, "+OK\r\n");
        else WLIT(c, "-ERR snapshot failed\r\n");
    } else if (w == CW("bgsave") || w == CW("bgrewriteaof")) {
        if (__sync_lock_test_and_set(&bgsave_running, 1)) return WLIT(c, "-ERR Background save already in progress\r\n"), 1;
        pthread_t t;
        pthread_create(&t, NULL, bgsave_thread, (void *)(intptr_t)(w == CW("bgrewriteaof")));
        pthread_detach(t);
        if (w == CW("bgsave")) WLIT(c, "+Background saving started\r\n");
        else WLIT(c, "+Background append only file rewriting started\r\n");
    } else if (w == CW("lastsave")) {
        wint(c, ':', last_save_s);
    } else if (w == CW("role")) {
        if (repl_host[0]) {
            WLIT(c, "*5\r\n$5\r\nslave\r\n");
            wbulk(c, repl_host, strlen(repl_host));
            wint(c, ':', repl_primary_port);
            if (repl_link_up) WLIT(c, "$9\r\nconnected\r\n");
            else WLIT(c, "$7\r\nconnect\r\n");
            wint(c, ':', repl_applied);
        } else {
            WLIT(c, "*3\r\n$6\r\nmaster\r\n");
            uint64_t s = 0;
            for (uint32_t i = 0; i < nstripes; i++) s += stripes[i].lsn;
            wint(c, ':', (long long)s);
            wint(c, '*', 0);
        }
    } else if (w == CW("kvpi.flushstripe") && argc == 2 && tl_repl_apply) {
        long long sid;
        if (parse_ll(argv[1], argl[1], &sid) && sid >= 0 && sid < nstripes) {
            wr_lock(&stripes[sid]);
            kv_flush(stripes[sid].kv);
            log_flushstripe(&stripes[sid]);
            wr_unlock(&stripes[sid]);
        }
        WLIT(c, "+OK\r\n");
    } else {
        return 0;
    }
    return 1;
}
