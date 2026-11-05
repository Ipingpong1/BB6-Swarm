// lbpumpk.c -- block-size-k version of lbpump.c (for ctl-macro-v1 with k > 1).  For each grid offset g
// (block boundaries at positions = g mod k, relative to the start cell) the configuration is taken at the
// first step >= T0 at which the head crosses a block boundary (a macro boundary for every certificate
// with that grid and start <= that step).  Runs must lie in full blocks strictly outside the head block;
// pumps are by multiples of lambda = lcm(|w|, k) cells; N <= f = number of complete lambda-periods of
// full blocks inside the run.  Output: one line per grid.  Checked by check_lb.py (fields k, grid).
//
// Original header of lbpump.c:
// lbpump.c -- search for size LOWER BOUNDS on regular closed-tape-language certificates (no claims;
// untrusted search; results are re-verified by check_lb.py).
//
// Pumping argument.  Let C = (tape, head, state) be reachable (simulate T0 steps from blank) and let the
// part of the tape strictly left of the head read  p w^e s  (a run of a word w, e copies).  Let L be any
// set of configurations that contains C, is closed under the step relation and contains no halting
// configuration, and suppose L is recognised by a left automaton A (DFA or NFA, n states, reading the
// left part from its left end) together with ANY right-side information (as in FAR / MITM-DFA /
// ctl-macro-v1 with k = 1).  Among the n+1 (sets of) states after reading p w^0 .. p w^n two coincide:
// state(p w^i) = state(p w^(i+d)) with 0 <= i < i+d <= n.  If e >= n then state(p w^(e+d)) and
// state(p w^(e-d)) equal state(p w^e), so the configurations C+d and C-d (run pumped to e+d / e-d, the
// rest unchanged) are in L as well, and so is everything they reach.  Hence: if e >= N and for EVERY
// d in 1..N at least one of C+d, C-d halts, then no such certificate has a left automaton with <= N
// states.  The same holds for runs right of the head and the right automaton (reading from the right).
//
// Repeating the loop t times also puts C+t*d in L (t >= 1), so d is covered by ANY halting pump +t*d;
// removal is only used once (C-d), which keeps the argument valid for NFAs as well.
// For every machine: simulate T0 steps, find maximal runs (period <= PMAX, >= EMIN copies) not
// containing the head; for runs where some pump in +-1..3 halts, compute all pumps +1..DMAX and
// -1..-min(e,DMAX) (T1 steps each) and the largest N <= e such that every d <= N is covered.
// Prints the best run per side with its witnesses "d+steps*t" / "d-steps*1".
//   gcc -O2 -o lbpump lbpump.c && ./lbpump MACHINES T0 T1 [DMAX]
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TAPE (1 << 23)
#define PMAX 8
#define EMIN 4
static unsigned char tape[TAPE], work[TAPE];
static int W[12], D[12], N[12], H[12];

static long run_tm(unsigned char *t, long pos, int q, long steps, long *lo, long *hi, int *qout, long *posout) {
    for (long s = 0; s < steps; s++) {
        int i = 2 * q + t[pos];
        if (H[i]) { if (qout) *qout = q; if (posout) *posout = pos; return s; }
        t[pos] = W[i]; pos += D[i]; q = N[i];
        if (pos < *lo) *lo = pos;
        if (pos > *hi) *hi = pos;
        if (pos < 2 || pos > TAPE - 3) return -2;
    }
    if (qout) *qout = q;
    if (posout) *posout = pos;
    return -1;
}

static long wlo = 1, whi = TAPE - 2;  // region of work[] that may be dirty

// pumped configuration: run [start, start+len) of period p, add copies (may be negative); simulate.
static long pumped(long lo, long hi, long pos, int q, long start, long len, int p, long add, long T1) {
    long addc = add * p;
    long span = hi - lo + 1 + addc;
    long base = TAPE / 4;
    if (span > TAPE / 2) return -3;
    memset(work + wlo, 0, whi - wlo + 1);
    long a = start + len - lo;
    if (addc >= 0) {
        memcpy(work + base, tape + lo, a);
        for (long c = 0; c < addc; c++) work[base + a + c] = tape[start + (c % p)];
        memcpy(work + base + a + addc, tape + start + len, hi - (start + len) + 1);
    } else {
        memcpy(work + base, tape + lo, a + addc);
        memcpy(work + base + a + addc, tape + start + len, hi - (start + len) + 1);
    }
    long npos = base + (pos - lo) + (pos >= start + len ? addc : 0);
    long l2 = base, h2 = base + span - 1;
    long r = run_tm(work, npos, q, T1, &l2, &h2, NULL, NULL);
    wlo = l2 - 1 < 1 ? 1 : l2 - 1;
    whi = h2 + 1 > TAPE - 2 ? TAPE - 2 : h2 + 1;
    return r;
}

static long gcdl(long a, long b) { while (b) { long t = a % b; a = b; b = t; } return a; }
static long fdiv(long a, long b) { return a >= 0 ? a / b : -((-a + b - 1) / b); }

int main(int argc, char **argv) {
    FILE *f = fopen(argv[1], "r");
    long T0 = atol(argv[2]), T1 = atol(argv[3]);
    long DMAX = atol(argv[4]);
    long K = atol(argv[5]);
    char id[64], m[64];
    memset(work, 0, TAPE);
    while (fscanf(f, "%63s %63s", id, m) == 2) {
        for (int q = 0; q < 6; q++) for (int b = 0; b < 2; b++) {
            char *t = m + q * 7 + b * 3; int i = 2 * q + b;
            H[i] = (t[0] == '-');
            if (!H[i]) { W[i] = t[0] - '0'; D[i] = t[1] == 'R' ? 1 : -1; N[i] = t[2] - 'A'; }
        }
        for (long g = 0; g < K; g++) {
            memset(tape, 0, TAPE);
            long O = TAPE / 2;
            long lo = O, hi = O, pos;
            int q;
            long r = run_tm(tape, O, 0, T0, &lo, &hi, &q, &pos);
            if (r != -1) { printf("%s %s base-run-ended %ld\n", id, m, r); break; }
            long T = T0;
            // advance to the first crossing at step >= T0 (if T0 itself is a crossing, keep it)
            int crossed = 0;
            if (T0 > 0) {
                // was step T0 a crossing?  recompute by stepping back is impossible; re-simulate T0-1 steps
                static unsigned char tmp[TAPE];
                memset(tmp, 0, TAPE);
                long l3 = O, h3 = O, p3; int q3;
                run_tm(tmp, O, 0, T0 - 1, &l3, &h3, &q3, &p3);
                if (fdiv(p3 - O - g, K) != fdiv(pos - O - g, K)) crossed = 1;
            }
            while (!crossed) {
                long pprev = pos;
                long rr = run_tm(tape, pos, q, 1, &lo, &hi, &q, &pos);
                if (rr != -1) break;
                T++;
                if (fdiv(pprev - O - g, K) != fdiv(pos - O - g, K)) crossed = 1;
                if (T > T0 + 10000000) break;
            }
            if (!crossed) { printf("%s %s k %ld grid %ld no-crossing\n", id, m, K, g); continue; }
            long hbs = O + g + K * fdiv(pos - O - g, K);  // head block start
            long bestN[2] = {0, 0};
            char best[2][4096]; best[0][0] = best[1][0] = 0;
            long i = lo;
            while (i <= hi) {
                int bp = 0; long be = 0;
                for (int p = 1; p <= PMAX; p++) {
                    long e = 1;
                    while (i + (e + 1) * p - 1 <= hi && memcmp(tape + i, tape + i + e * p, p) == 0) e++;
                    if (e >= EMIN && e * p > be * bp) { bp = p; be = e; }
                }
                if (!bp) { i++; continue; }
                long start = i, len = be * bp, end = start + len;
                i = end;
                int side;
                if (end <= hbs) side = 0; else if (start >= hbs + K) side = 1; else continue;
                long lam = bp / gcdl(bp, K) * K;
                long a2 = O + g + K * fdiv(start - O - g + K - 1, K);   // first full block start
                long b2 = O + g + K * fdiv(end - O - g, K);             // last full block end
                long fper = b2 > a2 ? (b2 - a2) / lam : 0;
                if (fper < 1) continue;
                long cp = lam / bp;   // copies per period
                long DM = DMAX > 1024 ? 1024 : DMAX;
                // cheap filter
                int any = 0;
                for (long d = 1; d <= 3 && !any; d++) {
                    if (pumped(lo, hi, pos, q, start, len, bp, d * cp, T1) >= 0) any = 1;
                    else if (d <= fper && pumped(lo, hi, pos, q, start, len, bp, -d * cp, T1) >= 0) any = 1;
                }
                if (!any) continue;
                static long Hp[1025], Hm[1025];
                for (long d = 1; d <= DM; d++) {
                    Hp[d] = pumped(lo, hi, pos, q, start, len, bp, d * cp, T1);
                    Hm[d] = d <= fper ? pumped(lo, hi, pos, q, start, len, bp, -d * cp, T1) : -1;
                }
                long Nrun = 0;
                char wit[4096]; int wl = 0; wit[0] = 0;
                for (long d = 1; d <= fper && d <= DM; d++) {
                    long t = 0;
                    for (long tt = 1; tt * d <= DM; tt++) if (Hp[tt * d] >= 0) { t = tt; break; }
                    if (t) {
                        if (wl < 3900) wl += snprintf(wit + wl, 4096 - wl, " %ld+%ld*%ld", d, Hp[t * d], t);
                    } else if (Hm[d] >= 0) {
                        if (wl < 3900) wl += snprintf(wit + wl, 4096 - wl, " %ld-%ld*1", d, Hm[d]);
                    } else break;
                    Nrun = d;
                }
                if (Nrun > bestN[side]) {
                    bestN[side] = Nrun;
                    char w[16]; for (int c = 0; c < bp; c++) w[c] = '0' + tape[start + c]; w[bp] = 0;
                    snprintf(best[side], 4096, "run_start %ld w %s e %ld N %ld wit%s", start - pos, w, be, Nrun, wit);
                }
            }
            printf("%s %s T0 %ld T1 %ld k %ld grid %ld | L %ld %s | R %ld %s\n", id, m, T, T1, K, g, bestN[0], best[0], bestN[1], best[1]);
            fflush(stdout);
        }
    }
    return 0;
}
