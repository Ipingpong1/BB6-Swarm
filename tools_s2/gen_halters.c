// gen_halters.c -- random 6-state 2-symbol machines that halt from the blank tape after at least
// MIN steps.  Construction: simulate a random fully-defined machine for up to MAX steps, record the
// first-use time of each transition; replace the transition with the LATEST first use (if >= MIN)
// by a halt.  The run before that time never used it, so the new machine halts exactly then.
// (PROBLEM.md's tools/tm.py soundset is not available in this repo.)
// Output: "<machine> <number of steps executed before halting>" per line.
//   gcc -O2 -o gen_halters gen_halters.c && ./gen_halters SEED COUNT MIN MAX
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static uint64_t s;
static uint64_t rnd(void) { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s; }

#define TAPE (1 << 24)
static unsigned char tape[TAPE];

int main(int argc, char **argv) {
    s = strtoull(argv[1], 0, 10) * 2654435761ULL + 88172645463325252ULL;
    long count = atol(argv[2]), mn = atol(argv[3]), mx = atol(argv[4]);
    int NS = 6;
    long found = 0;
    while (found < count) {
        int w[12], d[12], n[12];
        long first[12];
        for (int i = 0; i < 12; i++) { w[i] = rnd() % 2; d[i] = rnd() % 2; n[i] = rnd() % NS; first[i] = -1; }
        long pos = TAPE / 2, lo = pos, hi = pos;
        int q = 0, used = 0;
        long t, last_new = 0;
        for (t = 0; t < mx && used < 12; t++) {
            int i = 2 * q + tape[pos];
            if (first[i] < 0) { first[i] = t; used++; last_new = t; }
            // throughput heuristic (only skips candidates, never affects correctness of output):
            if (t > 4 * last_new + 3000) break;
            tape[pos] = w[i];
            pos += d[i] ? 1 : -1;
            q = n[i];
            if (pos < 1 || pos >= TAPE - 1) break;
            if (pos < lo) lo = pos;
            if (pos > hi) hi = pos;
        }
        memset(tape + lo, 0, hi - lo + 1);
        int best = -1;
        for (int i = 0; i < 12; i++) if (first[i] >= 0 && (best < 0 || first[i] > first[best])) best = i;
        if (best < 0 || first[best] < mn) continue;
        char buf[64]; int k = 0;
        for (int qq = 0; qq < NS; qq++) {
            for (int b = 0; b < 2; b++) {
                int i = 2 * qq + b;
                if (i == best) { buf[k++] = '-'; buf[k++] = '-'; buf[k++] = '-'; }
                else { buf[k++] = '0' + w[i]; buf[k++] = d[i] ? 'R' : 'L'; buf[k++] = 'A' + n[i]; }
            }
            if (qq < NS - 1) buf[k++] = '_';
        }
        buf[k] = 0;
        printf("%s %ld\n", buf, first[best]);
        fflush(stdout);
        found++;
    }
    return 0;
}
