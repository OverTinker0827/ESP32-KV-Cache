// Background load for the "other cores busy" benchmark (Entry P12).
// One process per busy core (pinned with taskset). Each loop: ~1 ms of integer work, then a 16 MiB
// memcpy, so the core is 100 % busy and the process also competes for the shared L3 and DRAM,
// like a real background application. Runs until killed; prints its loop rate every 5 s if -v.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec * 1e-9;
}

int main(int argc, char **argv) {
    int verbose = 0, cpu_only = 0;          /* -c: integer work only, no memcpy (no cache/DRAM pressure) */
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "-v")) verbose = 1;
        if (!strcmp(argv[i], "-c")) cpu_only = 1;
    }
    size_t n = 16u << 20;
    char *a = malloc(n), *b = malloc(n);
    memset(a, 1, n);
    memset(b, 2, n);
    volatile uint64_t sink = 0;
    uint64_t x = 88172645463325252ull, loops = 0;
    double t0 = now();
    for (;;) {
        double s = now();
        while (now() - s < 0.001) {
            for (int i = 0; i < 256; i++) { x ^= x << 13; x ^= x >> 7; x ^= x << 17; }
        }
        if (!cpu_only) memcpy(loops & 1 ? a : b, loops & 1 ? b : a, n);
        sink += x + (uint8_t)a[loops % n];
        loops++;
        if (verbose && now() - t0 > 5) {
            printf("hog: %.1f loops/s\n", loops / (now() - t0));
            fflush(stdout);
            loops = 0;
            t0 = now();
        }
    }
}
