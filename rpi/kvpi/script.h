/* Lua scripting (v7): EVAL / EVALSHA / SCRIPT LOAD|EXISTS|FLUSH with Redis semantics, Lua 5.4.
 *  - one lua_State per worker thread; compiled functions cached per state by SHA1 of the source,
 *    sources shared through a process-wide cache (SCRIPT LOAD / EVALSHA work from any worker)
 *  - atomicity: the stripes of the declared KEYS are locked (sorted, so two scripts cannot deadlock)
 *    for the whole script; inner redis.call()s run through the normal dispatcher, and wr_lock / reads
 *    see those stripes as held by this thread (wal.h tl_held, store.h held()). A call that touches a
 *    key outside the declared KEYS' stripes is refused (Redis Cluster has the same rule), as are
 *    commands that would lock every stripe (FLUSHALL, DBSIZE, INFO, SAVE, ...) or nest scripts.
 *  - writes inside a script are logged as their own effects (wal.h), like Redis 7 effects replication.
 *  - conversions follow Redis: integer <-> number, bulk <-> string, nil bulk -> false, array <-> table,
 *    status -> {ok=...}, error -> raise (redis.call) or {err=...} (redis.pcall).
 * Included at the end of store.h. */
#pragma once
#include <lauxlib.h>
#include <lua.h>
#include <lualib.h>

/* ---------------------------------------------------------------- SHA1 (for script ids) */
static void sha1_hex(const char *data, size_t len, char out[41])
{
    uint32_t h[5] = {0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0};
    uint64_t bits = (uint64_t)len * 8;
    size_t total = ((len + 8) / 64 + 1) * 64;
    uint8_t *m = calloc(1, total);
    memcpy(m, data, len);
    m[len] = 0x80;
    for (int i = 0; i < 8; i++) m[total - 1 - i] = (uint8_t)(bits >> (8 * i));
    for (size_t off = 0; off < total; off += 64) {
        uint32_t w[80];
        for (int i = 0; i < 16; i++)
            w[i] = (uint32_t)m[off + 4 * i] << 24 | (uint32_t)m[off + 4 * i + 1] << 16 | (uint32_t)m[off + 4 * i + 2] << 8 |
                   m[off + 4 * i + 3];
        for (int i = 16; i < 80; i++) {
            uint32_t x = w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16];
            w[i] = x << 1 | x >> 31;
        }
        uint32_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4];
        for (int i = 0; i < 80; i++) {
            uint32_t f, k;
            if (i < 20) f = (b & c) | (~b & d), k = 0x5A827999;
            else if (i < 40) f = b ^ c ^ d, k = 0x6ED9EBA1;
            else if (i < 60) f = (b & c) | (b & d) | (c & d), k = 0x8F1BBCDC;
            else f = b ^ c ^ d, k = 0xCA62C1D6;
            uint32_t t = (a << 5 | a >> 27) + f + e + k + w[i];
            e = d, d = c, c = b << 30 | b >> 2, b = a, a = t;
        }
        h[0] += a, h[1] += b, h[2] += c, h[3] += d, h[4] += e;
    }
    free(m);
    for (int i = 0; i < 5; i++) sprintf(out + 8 * i, "%08x", h[i]);
}

/* ---------------------------------------------------------------- process-wide source cache */
typedef struct {
    char sha[41];
    char *src;
    size_t len;
} script_t;
static script_t *scripts;
static int nscripts, cscripts;
static pthread_mutex_t scripts_mu = PTHREAD_MUTEX_INITIALIZER;
static volatile uint32_t scripts_epoch; /* bumped by SCRIPT FLUSH: per-state caches drop their functions */

static void script_add(const char *src, size_t len, char sha[41])
{
    sha1_hex(src, len, sha);
    pthread_mutex_lock(&scripts_mu);
    for (int i = 0; i < nscripts; i++)
        if (!strcmp(scripts[i].sha, sha)) return (void)pthread_mutex_unlock(&scripts_mu);
    if (nscripts == cscripts) scripts = realloc(scripts, (cscripts = cscripts ? cscripts * 2 : 16) * sizeof *scripts);
    script_t *s = &scripts[nscripts++];
    memcpy(s->sha, sha, 41);
    s->src = malloc(len);
    memcpy(s->src, src, len);
    s->len = len;
    pthread_mutex_unlock(&scripts_mu);
}
/* copy of the source for sha (caller frees), NULL if unknown */
static char *script_get(const char *sha, size_t *len)
{
    char *r = NULL;
    pthread_mutex_lock(&scripts_mu);
    for (int i = 0; i < nscripts; i++)
        if (!strncasecmp(scripts[i].sha, sha, 40)) {
            r = malloc(scripts[i].len);
            memcpy(r, scripts[i].src, scripts[i].len);
            *len = scripts[i].len;
            break;
        }
    pthread_mutex_unlock(&scripts_mu);
    return r;
}

/* ---------------------------------------------------------------- RESP reply -> Lua value */
static const char *resp_to_lua(lua_State *L, const char *p, const char *end, int raise_errors, int *is_err)
{
    const char *nl = memchr(p, '\n', end - p);
    if (!nl) return lua_pushnil(L), end;
    const char *body = p + 1, *eol = nl - 1; /* before \r */
    switch (*p) {
    case '+':
        lua_newtable(L);
        lua_pushlstring(L, body, eol - body);
        lua_setfield(L, -2, "ok");
        return nl + 1;
    case '-':
        lua_newtable(L);
        lua_pushlstring(L, body, eol - body);
        lua_setfield(L, -2, "err");
        if (is_err) *is_err = 1;
        (void)raise_errors;
        return nl + 1;
    case ':':
        lua_pushinteger(L, strtoll(body, NULL, 10));
        return nl + 1;
    case '$': {
        long n = strtol(body, NULL, 10);
        if (n < 0) return lua_pushboolean(L, 0), nl + 1;
        lua_pushlstring(L, nl + 1, (size_t)n);
        return nl + 1 + n + 2;
    }
    case '*': {
        long n = strtol(body, NULL, 10);
        if (n < 0) return lua_pushboolean(L, 0), nl + 1;
        lua_createtable(L, (int)n, 0);
        const char *q = nl + 1;
        for (long i = 1; i <= n; i++) {
            q = resp_to_lua(L, q, end, 0, NULL);
            lua_rawseti(L, -2, i);
        }
        return q;
    }
    }
    lua_pushnil(L);
    return end;
}

/* ---------------------------------------------------------------- Lua value -> RESP reply */
static void lua_to_resp(lua_State *L, int idx, conn_t *c)
{
    switch (lua_type(L, idx)) {
    case LUA_TNUMBER:
        wint(c, ':', (long long)lua_tonumber(L, idx)); /* Redis truncates numbers to integers */
        break;
    case LUA_TSTRING: {
        size_t n;
        const char *s = lua_tolstring(L, idx, &n);
        wbulk(c, s, n);
        break;
    }
    case LUA_TBOOLEAN:
        if (lua_toboolean(L, idx)) WLIT(c, ":1\r\n");
        else WLIT(c, "$-1\r\n");
        break;
    case LUA_TTABLE: {
        int t = lua_absindex(L, idx);
        lua_getfield(L, t, "err");
        if (lua_isstring(L, -1)) {
            size_t n;
            const char *s = lua_tolstring(L, -1, &n);
            wput(c, "-", 1), wput(c, s, n), WLIT(c, "\r\n");
            lua_pop(L, 1);
            break;
        }
        lua_pop(L, 1);
        lua_getfield(L, t, "ok");
        if (lua_isstring(L, -1)) {
            size_t n;
            const char *s = lua_tolstring(L, -1, &n);
            wput(c, "+", 1), wput(c, s, n), WLIT(c, "\r\n");
            lua_pop(L, 1);
            break;
        }
        lua_pop(L, 1);
        long n = 0; /* array part up to the first nil, like Redis */
        while (lua_rawgeti(L, t, n + 1) != LUA_TNIL) lua_pop(L, 1), n++;
        lua_pop(L, 1);
        wint(c, '*', n);
        for (long i = 1; i <= n; i++) {
            lua_rawgeti(L, t, i);
            lua_to_resp(L, -1, c);
            lua_pop(L, 1);
        }
        break;
    }
    default:
        WLIT(c, "$-1\r\n");
    }
}

/* ---------------------------------------------------------------- redis.call / redis.pcall */
static _Thread_local lua_State *tl_L;
static _Thread_local uint32_t tl_L_epoch;
static _Thread_local conn_t *tl_lua_conn;

static int lua_redis_cmd(lua_State *L, int raise)
{
    int argc = lua_gettop(L);
    if (argc < 1 || argc > MAXARGS) return luaL_error(L, "wrong number of arguments for redis.call");
    char *argv[MAXARGS];
    size_t argl[MAXARGS];
    for (int i = 1; i <= argc; i++) {
        if (!lua_isstring(L, i)) return luaL_error(L, "Lua redis lib command arguments must be strings or integers");
        argv[i - 1] = (char *)lua_tolstring(L, i, &argl[i - 1]);
    }
    uint64_t w = cmdword(argv[0], argl[0]);
    const char *refuse = NULL;
    if (w == CW("eval") || w == CW("evalsha") || w == CW("script") || w == CW("flushall") || w == CW("flushdb") ||
        w == CW("dbsize") || w == CW("info") || w == CW("save") || w == CW("bgsave") || w == CW("bgrewriteaof") ||
        w == CW("quit") || w == CW("cluster"))
        refuse = "This Redis command is not allowed from script";
    else {
        int first, step, end;
        keys_of(w, argc, argv, argl, &first, &step, &end);
        for (int i = first; first && i < end; i += step)
            if (!held(stripe_of(kv_hash(argv[i], argl[i])))) {
                refuse = "Script attempted to access a key not declared in KEYS";
                break;
            }
    }
    if (refuse) {
        if (raise) return luaL_error(L, "%s", refuse);
        lua_newtable(L);
        lua_pushstring(L, refuse);
        lua_setfield(L, -2, "err");
        return 1;
    }
    if (!tl_lua_conn) tl_lua_conn = calloc(1, sizeof *tl_lua_conn);
    conn_t *c = tl_lua_conn;
    c->wlen = 0;
    exec_cmd(c, argc, argv, argl);
    int is_err = 0;
    resp_to_lua(L, c->wb, c->wb + c->wlen, raise, &is_err);
    if (is_err && raise) { /* redis.call raises the error table (message in .err) */
        lua_getfield(L, -1, "err");
        return lua_error(L);
    }
    return 1;
}
static int l_call(lua_State *L) { return lua_redis_cmd(L, 1); }
static int l_pcall(lua_State *L) { return lua_redis_cmd(L, 0); }
static int l_status_reply(lua_State *L)
{
    lua_newtable(L);
    lua_pushvalue(L, 1);
    lua_setfield(L, -2, "ok");
    return 1;
}
static int l_error_reply(lua_State *L)
{
    lua_newtable(L);
    lua_pushvalue(L, 1);
    lua_setfield(L, -2, "err");
    return 1;
}
static int l_sha1hex(lua_State *L)
{
    size_t n;
    const char *s = luaL_checklstring(L, 1, &n);
    char h[41];
    sha1_hex(s, n, h);
    lua_pushstring(L, h);
    return 1;
}

static lua_State *lua_state(void)
{
    if (tl_L && tl_L_epoch == scripts_epoch) return tl_L;
    if (tl_L) lua_close(tl_L); /* SCRIPT FLUSH: drop compiled functions */
    lua_State *L = luaL_newstate();
    luaL_requiref(L, "_G", luaopen_base, 1), luaL_requiref(L, LUA_TABLIBNAME, luaopen_table, 1);
    luaL_requiref(L, LUA_STRLIBNAME, luaopen_string, 1), luaL_requiref(L, LUA_MATHLIBNAME, luaopen_math, 1);
    lua_pop(L, 4);
    lua_newtable(L);
    lua_pushcfunction(L, l_call), lua_setfield(L, -2, "call");
    lua_pushcfunction(L, l_pcall), lua_setfield(L, -2, "pcall");
    lua_pushcfunction(L, l_status_reply), lua_setfield(L, -2, "status_reply");
    lua_pushcfunction(L, l_error_reply), lua_setfield(L, -2, "error_reply");
    lua_pushcfunction(L, l_sha1hex), lua_setfield(L, -2, "sha1hex");
    lua_setglobal(L, "redis");
    lua_newtable(L);
    lua_setfield(L, LUA_REGISTRYINDEX, "kvpi_fns");
    tl_L = L, tl_L_epoch = scripts_epoch;
    return L;
}

static int cmp_u32(const void *a, const void *b) { return *(const uint32_t *)a < *(const uint32_t *)b ? -1 : *(const uint32_t *)a > *(const uint32_t *)b; }

/* run the script with this sha (source given, or looked up) */
static void script_run(conn_t *c, const char *sha, const char *src, size_t srclen, int argc, char **argv, size_t *argl)
{
    long long nk;
    if (!parse_ll(argv[2], argl[2], &nk) || nk < 0) return (void)WLIT(c, "-ERR Number of keys can't be negative\r\n");
    if (3 + nk > argc) return (void)WLIT(c, "-ERR Number of keys can't be greater than number of args\r\n");
    lua_State *L = lua_state();
    lua_getfield(L, LUA_REGISTRYINDEX, "kvpi_fns");
    lua_getfield(L, -1, sha);
    if (!lua_isfunction(L, -1)) {
        lua_pop(L, 1);
        char *own = NULL;
        size_t ownlen = 0;
        if (!src) {
            src = own = script_get(sha, &ownlen);
            srclen = ownlen;
        }
        if (!src) {
            lua_pop(L, 1);
            return (void)WLIT(c, "-NOSCRIPT No matching script. Please use EVAL.\r\n");
        }
        char name[64];
        snprintf(name, sizeof name, "@user_script:%.12s", sha);
        int bad = luaL_loadbuffer(L, src, srclen, name);
        free(own);
        if (bad) {
            size_t n;
            const char *m = lua_tolstring(L, -1, &n);
            WLIT(c, "-ERR Error compiling script "), wput(c, m, n), WLIT(c, "\r\n");
            lua_pop(L, 2);
            return;
        }
        lua_pushvalue(L, -1);
        lua_setfield(L, -3, sha);
    }
    lua_remove(L, -2); /* the function stays on the stack */
    /* KEYS / ARGV */
    lua_createtable(L, (int)nk, 0);
    for (int i = 0; i < nk; i++) lua_pushlstring(L, argv[3 + i], argl[3 + i]), lua_rawseti(L, -2, i + 1);
    lua_setglobal(L, "KEYS");
    lua_createtable(L, argc - 3 - (int)nk, 0);
    for (int i = 3 + (int)nk; i < argc; i++) lua_pushlstring(L, argv[i], argl[i]), lua_rawseti(L, -2, i - 2 - (int)nk);
    lua_setglobal(L, "ARGV");
    /* lock the declared keys' stripes in ascending order (no deadlock between scripts) */
    uint32_t sids[MAXARGS];
    int ns = 0;
    for (int i = 0; i < nk; i++) sids[ns++] = (uint32_t)(stripe_of(kv_hash(argv[3 + i], argl[3 + i])) - stripes);
    qsort(sids, ns, sizeof *sids, cmp_u32);
    uint64_t mask = 0;
    for (int i = 0; i < ns; i++) {
        if ((mask >> sids[i]) & 1) continue;
        wr_lock(&stripes[sids[i]]);
        mask |= 1ull << sids[i];
    }
    tl_held = mask;
    int rc = lua_pcall(L, 0, 1, 0);
    tl_held = 0;
    for (int i = ns - 1; i >= 0; i--)
        if ((mask >> sids[i]) & 1) wr_unlock(&stripes[sids[i]]), mask &= ~(1ull << sids[i]);
    if (rc != LUA_OK) {
        size_t n = 0;
        const char *m = lua_tolstring(L, -1, &n);
        WLIT(c, "-ERR Error running script: ");
        if (m) wput(c, m, n);
        WLIT(c, "\r\n");
    } else {
        lua_to_resp(L, -1, c);
    }
    lua_settop(L, 0);
}

static int script_cmd(conn_t *c, uint64_t w, int argc, char **argv, size_t *argl)
{
    if (w == CW("eval") || w == CW("evalsha")) {
        if (argc < 3) return WLIT(c, ERR_ARGS), 1;
        if (nstripes > 64) return WLIT(c, "-ERR scripts need <= 64 stripes\r\n"), 1;
        char sha[41];
        if (w == CW("eval")) {
            script_add(argv[1], argl[1], sha);
            script_run(c, sha, argv[1], argl[1], argc, argv, argl);
        } else {
            if (argl[1] != 40) return WLIT(c, "-NOSCRIPT No matching script. Please use EVAL.\r\n"), 1;
            for (int i = 0; i < 40; i++) sha[i] = (char)(argv[1][i] | 0x20);
            sha[40] = 0;
            script_run(c, sha, NULL, 0, argc, argv, argl);
        }
        return 1;
    }
    if (w != CW("script")) return 0;
    uint64_t sub = argc > 1 ? cmdword(argv[1], argl[1]) : 0;
    if (sub == CW("load") && argc == 3) {
        char sha[41];
        script_add(argv[2], argl[2], sha);
        wbulk(c, sha, 40);
    } else if (sub == CW("exists")) {
        wint(c, '*', argc - 2);
        for (int i = 2; i < argc; i++) {
            size_t n;
            char *s = argl[i] == 40 ? script_get(argv[i], &n) : NULL;
            wint(c, ':', s != NULL);
            free(s);
        }
    } else if (sub == CW("flush")) {
        pthread_mutex_lock(&scripts_mu);
        for (int i = 0; i < nscripts; i++) free(scripts[i].src);
        nscripts = 0;
        scripts_epoch++;
        pthread_mutex_unlock(&scripts_mu);
        WLIT(c, "+OK\r\n");
    } else {
        WLIT(c, "-ERR unknown SCRIPT subcommand\r\n");
    }
    return 1;
}
