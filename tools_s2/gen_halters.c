// gen_halters.c -- random 6-state 2-symbol machines (exactly one undefined transition) that halt
// from the blank tape after at least MIN steps (and at most MAX).  Used for soundness testing
// (PROBLEM.md's tools/tm.py soundset is not available in this repo).
// Output: "<machine> <halting step count>" per line.
//   gcc -O2 -o gen_halters gen_halters.c && ./gen_halters SEED COUNT MIN MAX
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static uint64_t s;
static uint64_t rnd(void) { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s; }

#define TAPE (1 << 22)
static unsigned char tape[TAPE];

int main(int argc, char **argv) {
    s = strtoull(argv[1], 0, 10) * 2654435761ULL + 88172645463325252ULL;
    long count = atol(argv[2]), mn = atol(argv[3]), mx = atol(argv[4]);
    int NS = 6;
    long found = 0;
    while (found < count) {
        int w[12], d[12], n[12];
        int halt = rnd() % 12;
        if (halt == 0) continue;  // A0 must not halt (trivial)
        for (int i = 0; i < 12; i++) { w[i] = rnd() % 2; d[i] = rnd() % 2; n[i] = rnd() % NS; }
        // touch all states a little: skip machines whose A0 goes to A (trivially simple)
        if (n[0] == 0) continue;
        long pos = TAPE / 2, lo = pos, hi = pos;
        int q = 0;
        long t = 0;
        int halted = 0;
        for (t = 0; t < mx; t++) {
            int i = 2 * q + tape[pos];
            if (i == halt) { halted = 1; break; }
            tape[pos] = w[i];
            pos += d[i] ? 1 : -1;
            q = n[i];
            if (pos < 1 || pos >= TAPE - 1) break;
            if (pos < lo) lo = pos;
            if (pos > hi) hi = pos;
        }
        memset(tape + lo, 0, hi - lo + 1);  // tape is all-0 again for the next candidate
        if (halted && t >= mn) {
            char buf[64]; int k = 0;
            for (int qq = 0; qq < NS; qq++) {
                for (int b = 0; b < 2; b++) {
                    int i = 2 * qq + b;
                    if (i == halt) { buf[k++] = '-'; buf[k++] = '-'; buf[k++] = '-'; }
                    else { buf[k++] = '0' + w[i]; buf[k++] = d[i] ? 'R' : 'L'; buf[k++] = 'A' + n[i]; }
                }
                if (qq < NS - 1) buf[k++] = '_';
            }
            buf[k] = 0;
            printf("%s %ld\n", buf, t + 1);
            found++;
        }
    }
    return 0;
}
