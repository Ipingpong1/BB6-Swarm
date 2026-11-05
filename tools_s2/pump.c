// pump.c -- "pumping robustness" diagnostic for closed-tape-language search (no claims).
// Simulate the machine T0 steps from blank; find maximal runs w^e (|w| <= 4, e >= EMIN) on the tape;
// for each run and each p in PUMPS, build the configuration with w^(e+p) (head position shifted if
// the run lies left of the head) and simulate it for T1 steps.  A halting pumped configuration means:
// any closed language containing it cannot be a non-halting certificate.  Regular languages cannot
// separate w^e from w^(e+p*t) for suitable p (pumping lemma), so machines whose pumped configurations
// halt are poor candidates for (macro) regular CTLs; robust machines are the good candidates.
// Output per machine: id runs pumped halted min_halt_steps  [details of first few halting pumps]
//   gcc -O2 -o pump pump.c && ./pump HOLDOUT_FILE T0 T1
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TAPE (1 << 23)
static unsigned char tape[TAPE], work[TAPE];
static int W[12], D[12], N[12], H[12];

static long run_tm(unsigned char *t, long pos, int q, long steps, long *lo, long *hi, int *qout, long *posout) {
    for (long s = 0; s < steps; s++) {
        int i = 2 * q + t[pos];
        if (H[i]) { if (qout) *qout = q; if (posout) *posout = pos; return s; }  // halts after s steps
        t[pos] = W[i]; pos += D[i]; q = N[i];
        if (pos < *lo) *lo = pos;
        if (pos > *hi) *hi = pos;
        if (pos < 2 || pos > TAPE - 3) return -2;  // out of tape
    }
    if (qout) *qout = q;
    if (posout) *posout = pos;
    return -1;
}

int main(int argc, char **argv) {
    FILE *f = fopen(argv[1], "r");
    long T0 = atol(argv[2]), T1 = atol(argv[3]);
    int absmode = argc > 4 && argv[4][0] == 'a';  // 'a': set exponents to 1..12 instead of e +- p
    const int EMIN = 4;
    int PUMPS[] = {0, 1, 2, 3, 4, 6, 12, 60, -1, -2, -3, -4, -6, -12};
    int NP = 14;
    long selftest_fail = 0, selftests = 0;
    char id[64], m[64];
    while (fscanf(f, "%63s %63s", id, m) == 2) {
        for (int q = 0; q < 6; q++) for (int b = 0; b < 2; b++) {
            char *t = m + q * 7 + b * 3; int i = 2 * q + b;
            H[i] = (t[0] == '-');
            if (!H[i]) { W[i] = t[0] - '0'; D[i] = t[1] == 'R' ? 1 : -1; N[i] = t[2] - 'A'; }
        }
        memset(tape, 0, TAPE);
        long lo = TAPE / 2, hi = TAPE / 2, pos;
        int q;
        long r = run_tm(tape, TAPE / 2, 0, T0, &lo, &hi, &q, &pos);
        if (r != -1) { printf("%s %s base-run-ended %ld\n", id, m, r); continue; }
        // reference continuation of the real run (for the p = 0 self-test)
        static unsigned char ref[TAPE];
        memcpy(ref, tape, TAPE);
        long rlo = lo, rhi = hi; int rq; long rpos;
        long rr = run_tm(ref, pos, q, T1, &rlo, &rhi, &rq, &rpos);
        // find maximal runs of period p<=4 with >= EMIN repetitions, greedy left to right
        int runs = 0, pumped = 0, halted = 0; long minh = -1;
        char details[2048]; details[0] = 0; int dl = 0;
        long i = lo;
        while (i <= hi) {
            int bestp = 0; long beste = 0;
            for (int p = 1; p <= 4; p++) {
                long e = 1;
                while (i + (e + 1) * p - 1 <= hi && memcmp(tape + i, tape + i + e * p, p) == 0) e++;
                if (e >= EMIN && e * p > beste * bestp) { bestp = p; beste = e; }
            }
            if (!bestp) { i++; continue; }
            runs++;
            long start = i, len = beste * bestp;
            for (int k = 0; k < NP; k++) {
                int pk = absmode ? (k == 0 ? 0 : (int)(k - beste)) : PUMPS[k];  // absmode: target exponent k (1..13)
                if (absmode && k > 0 && k == beste) continue;
                long add = (long)pk * bestp;
                if (beste + pk < 1) continue;
                // build pumped tape in work: [lo, start+len) + w^PUMPS[k] + [start+len, hi]
                long span = hi - lo + 1 + add;
                if (span > TAPE / 2) continue;
                long base = TAPE / 4;
                memset(work + base - 4, 0, span + 8);
                long a = start + len - lo;  // cells before the insertion point (end of the run)
                if (add >= 0) {
                    memcpy(work + base, tape + lo, a);
                    for (long c = 0; c < add; c++) work[base + a + c] = tape[start + (c % bestp)];
                    memcpy(work + base + a + add, tape + start + len, hi - (start + len) + 1);
                } else {  // delete -add cells (whole copies of w) at the end of the run
                    memcpy(work + base, tape + lo, a + add);
                    memcpy(work + base + a + add, tape + start + len, hi - (start + len) + 1);
                }
                if (add < 0 && pos >= start + len + add && pos < start + len) continue;  // head in deleted part
                long npos = base + (pos - lo) + (pos >= start + len ? add : 0);
                long l2 = base, h2 = base + span - 1;
                memset(work, 0, base - 4 > 0 ? 0 : 0);
                // clear outside region used by previous pumps
                memset(work + 1, 0, base - 5);
                memset(work + base + span + 4, 0, TAPE - (base + span + 4) - 1);
                long hr;
                if (pk == 0) {  // self-test: must reproduce the reference continuation exactly
                    int q0; long p0;
                    hr = run_tm(work, npos, q, T1, &l2, &h2, &q0, &p0);
                    selftests++;
                    int same = (hr == rr) && (q0 == rq) && (p0 - npos == rpos - pos);
                    for (long c = rlo; same && c <= rhi; c++) if (ref[c] != work[c - pos + npos]) same = 0;
                    if (!same) selftest_fail++;
                    continue;
                }
                pumped++;
                hr = run_tm(work, npos, q, T1, &l2, &h2, NULL, NULL);
                if (hr >= 0) {
                    halted++;
                    if (minh < 0 || hr < minh) minh = hr;
                    if (dl < 1800) dl += snprintf(details + dl, 2048 - dl, absmode ? " [run@%ld p%d e%ld =%d halts@%ld]" : " [run@%ld p%d e%ld %+d halts@%ld]", start - pos, bestp, beste, absmode ? k : pk, hr);
                }
            }
            i = start + len;
        }
        printf("%s %s runs %d pumped %d halted %d minhalt %ld selftest_fail %ld/%ld%s\n", id, m, runs, pumped, halted, minh, selftest_fail, selftests, details);
        fflush(stdout);
    }
    return 0;
}
