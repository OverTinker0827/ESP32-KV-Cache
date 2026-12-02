/* Cluster mode (v7): Redis Cluster's key -> slot mapping and client-visible behaviour, with a static
 * topology read from a file at start (no gossip, failover or live resharding):
 *   - slot = CRC16-XMODEM(key or its {hash tag}) mod 16384, as in Redis
 *   - a key whose slot another node owns -> "-MOVED <slot> <ip>:<port>"
 *   - a multi-key command whose keys span slots -> "-CROSSSLOT ..."
 *   - CLUSTER KEYSLOT / INFO / MYID / NODES / SLOTS / SHARDS, READONLY / READWRITE
 * Topology file, one node per line:  <40-hex id> <ip> <port> <first>-<last> [<first>-<last> ...] [myself]
 * Also: key positions of each command (used here and by scripts for the undeclared-key check).
 * Included by store.h before the dispatcher. */
#pragma once

static volatile int cluster_on;
typedef struct {
    char id[41], ip[64];
    int port;
} cnode_t;
static cnode_t cnodes[64];
static int ncnodes, cmyself = -1;
static uint8_t slot_owner[16384]; /* node index; 255 = unassigned */

static uint16_t crc16_tab[256];
static void crc16_init(void)
{
    for (int i = 0; i < 256; i++) {
        uint16_t c = (uint16_t)(i << 8);
        for (int b = 0; b < 8; b++) c = (c & 0x8000) ? (uint16_t)((c << 1) ^ 0x1021) : (uint16_t)(c << 1);
        crc16_tab[i] = c;
    }
}
static inline uint16_t key_slot(const char *k, size_t kl)
{
    size_t s = 0, e = kl; /* hash tag: the part between the first '{' and the next '}', if non-empty */
    for (size_t i = 0; i < kl; i++)
        if (k[i] == '{') {
            for (size_t j = i + 1; j < kl; j++)
                if (k[j] == '}') {
                    if (j > i + 1) s = i + 1, e = j;
                    break;
                }
            break;
        }
    uint16_t c = 0;
    for (size_t i = s; i < e; i++) c = (uint16_t)((c << 8) ^ crc16_tab[((c >> 8) ^ (uint8_t)k[i]) & 0xFF]);
    return c & 16383;
}
static inline int cluster_owns(const char *k, size_t kl) { return slot_owner[key_slot(k, kl)] == cmyself; }

static int cluster_load(const char *path)
{
    FILE *f = fopen(path, "r");
    if (!f) return -1;
    crc16_init();
    memset(slot_owner, 255, sizeof slot_owner);
    char line[4096];
    while (fgets(line, sizeof line, f) && ncnodes < 64) {
        char *tok = strtok(line, " \t\r\n");
        if (!tok || tok[0] == '#') continue;
        cnode_t *n = &cnodes[ncnodes];
        snprintf(n->id, sizeof n->id, "%s", tok);
        if (!(tok = strtok(NULL, " \t\r\n"))) continue;
        snprintf(n->ip, sizeof n->ip, "%s", tok);
        if (!(tok = strtok(NULL, " \t\r\n"))) continue;
        n->port = atoi(tok);
        while ((tok = strtok(NULL, " \t\r\n"))) {
            if (!strcmp(tok, "myself")) cmyself = ncnodes;
            else {
                int a = atoi(tok), b = a;
                char *d = strchr(tok, '-');
                if (d) b = atoi(d + 1);
                for (int s = a; s <= b && s < 16384; s++) slot_owner[s] = (uint8_t)ncnodes;
            }
        }
        ncnodes++;
    }
    fclose(f);
    if (cmyself < 0) return -2;
    cluster_on = 1;
    return 0;
}

/* key argument positions: first, step, end (exclusive); first = 0 if the command has no keys */
static void keys_of(uint64_t w, int argc, char **argv, size_t *argl, int *first, int *step, int *end)
{
    *first = 0, *step = 1, *end = 0;
    if (w == CW("del") || w == CW("unlink") || w == CW("exists") || w == CW("mget"))
        *first = 1, *end = argc;
    else if (w == CW("mset"))
        *first = 1, *step = 2, *end = argc;
    else if (w == CW("eval") || w == CW("evalsha")) {
        long long nk;
        if (argc >= 3 && parse_ll(argv[2], argl[2], &nk) && nk > 0 && 3 + nk <= argc) *first = 3, *end = 3 + (int)nk;
    } else if (w == CW("ping") || w == CW("echo") || w == CW("dbsize") || w == CW("flushall") || w == CW("flushdb") ||
               w == CW("info") || w == CW("config") || w == CW("command") || w == CW("client") || w == CW("select") ||
               w == CW("quit") || w == CW("cluster") || w == CW("script") || w == CW("save") || w == CW("bgsave") ||
               w == CW("bgrewriteaof") || w == CW("lastsave") || w == CW("role") || w == CW("readonly") ||
               w == CW("readwrite") || w == CW("replicaof") || w == CW("kvpi.flushstripe")) {
        /* no keys */
    } else if (argc >= 2)
        *first = 1, *end = 2;
}

static void cluster_cmd(conn_t *c, int argc, char **argv, size_t *argl);

/* 1 if it answered (MOVED / CROSSSLOT / CLUSTER ...), 0 to run the command normally */
static int cluster_check(conn_t *c, uint64_t w, int argc, char **argv, size_t *argl)
{
    if (w == CW("cluster")) return cluster_cmd(c, argc, argv, argl), 1;
    if (w == CW("readonly") || w == CW("readwrite")) return WLIT(c, "+OK\r\n"), 1;
    int first, step, end;
    keys_of(w, argc, argv, argl, &first, &step, &end);
    if (!first || first >= end) return 0;
    uint16_t slot = key_slot(argv[first], argl[first]);
    for (int i = first + step; i < end; i += step)
        if (key_slot(argv[i], argl[i]) != slot)
            return WLIT(c, "-CROSSSLOT Keys in request don't hash to the same slot\r\n"), 1;
    if (slot_owner[slot] == cmyself) return 0;
    if (slot_owner[slot] == 255) return WLIT(c, "-CLUSTERDOWN Hash slot not served\r\n"), 1;
    char b[128];
    cnode_t *n = &cnodes[slot_owner[slot]];
    int l = snprintf(b, sizeof b, "-MOVED %u %s:%d\r\n", slot, n->ip, n->port);
    wput(c, b, l);
    return 1;
}

/* slot ranges owned by node i: calls fn for each [a, b] */
static int node_ranges(int i, int (*out)[2], int max)
{
    int n = 0;
    for (int s = 0; s < 16384 && n < max; s++) {
        if (slot_owner[s] != i) continue;
        int a = s;
        while (s + 1 < 16384 && slot_owner[s + 1] == i) s++;
        out[n][0] = a, out[n][1] = s, n++;
    }
    return n;
}

static void cluster_cmd(conn_t *c, int argc, char **argv, size_t *argl)
{
    uint64_t sub = argc > 1 ? cmdword(argv[1], argl[1]) : 0;
    static int rng[64][2];
    char b[512];
    int l;
    if (sub == CW("keyslot") && argc == 3) {
        wint(c, ':', key_slot(argv[2], argl[2]));
    } else if (sub == CW("myid")) {
        wbulk(c, cnodes[cmyself].id, strlen(cnodes[cmyself].id));
    } else if (sub == CW("info")) {
        int assigned = 0;
        for (int s = 0; s < 16384; s++) assigned += slot_owner[s] != 255;
        l = snprintf(b, sizeof b,
                     "cluster_enabled:1\r\ncluster_state:%s\r\ncluster_slots_assigned:%d\r\ncluster_slots_ok:%d\r\n"
                     "cluster_known_nodes:%d\r\ncluster_size:%d\r\n",
                     assigned == 16384 ? "ok" : "fail", assigned, assigned, ncnodes, ncnodes);
        wbulk(c, b, l);
    } else if (sub == CW("nodes")) {
        char *out = NULL;
        size_t len = 0, cap = 0;
        for (int i = 0; i < ncnodes; i++) {
            l = snprintf(b, sizeof b, "%s %s:%d@%d %smaster - 0 0 %d connected", cnodes[i].id, cnodes[i].ip,
                         cnodes[i].port, cnodes[i].port + 10000, i == cmyself ? "myself," : "", i + 1);
            buf_put(&out, &len, &cap, b, l);
            int n = node_ranges(i, rng, 64);
            for (int r = 0; r < n; r++) {
                l = rng[r][0] == rng[r][1] ? snprintf(b, sizeof b, " %d", rng[r][0])
                                           : snprintf(b, sizeof b, " %d-%d", rng[r][0], rng[r][1]);
                buf_put(&out, &len, &cap, b, l);
            }
            buf_put(&out, &len, &cap, "\n", 1);
        }
        wbulk(c, out, len);
        free(out);
    } else if (sub == CW("slots")) {
        int total = 0;
        for (int i = 0; i < ncnodes; i++) total += node_ranges(i, rng, 64);
        wint(c, '*', total);
        for (int i = 0; i < ncnodes; i++) {
            int n = node_ranges(i, rng, 64);
            for (int r = 0; r < n; r++) {
                WLIT(c, "*3\r\n");
                wint(c, ':', rng[r][0]);
                wint(c, ':', rng[r][1]);
                WLIT(c, "*3\r\n");
                wbulk(c, cnodes[i].ip, strlen(cnodes[i].ip));
                wint(c, ':', cnodes[i].port);
                wbulk(c, cnodes[i].id, strlen(cnodes[i].id));
            }
        }
    } else if (sub == CW("shards")) {
        wint(c, '*', ncnodes);
        for (int i = 0; i < ncnodes; i++) {
            int n = node_ranges(i, rng, 64);
            WLIT(c, "*4\r\n$5\r\nslots\r\n");
            wint(c, '*', 2 * n);
            for (int r = 0; r < n; r++) wint(c, ':', rng[r][0]), wint(c, ':', rng[r][1]);
            WLIT(c, "$5\r\nnodes\r\n*1\r\n*8\r\n$2\r\nid\r\n");
            wbulk(c, cnodes[i].id, strlen(cnodes[i].id));
            WLIT(c, "$2\r\nip\r\n");
            wbulk(c, cnodes[i].ip, strlen(cnodes[i].ip));
            WLIT(c, "$4\r\nport\r\n");
            wint(c, ':', cnodes[i].port);
            WLIT(c, "$4\r\nrole\r\n$6\r\nmaster\r\n");
        }
    } else {
        WLIT(c, "-ERR unknown CLUSTER subcommand\r\n");
    }
}
