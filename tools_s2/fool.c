// fool.c -- search for FOOLING-SET lower bounds on regular closed-tape-language certificates
// (untrusted search; no claims; results are re-verified by check_fool.py).
//
// Argument (Myhill-Nerode / fooling set).  Let L be a set of configurations that contains every
// configuration reached at a step >= T0 (true for any closed language containing the configuration at
// T0), contains no configuration that halts, and is recognised as L = { u . r : some s in A(u) with
// (s, r) in R } where A is an automaton (DFA or NFA) reading the part u of the tape strictly LEFT of the
// head from its left end and r is the rest (head cell, right part, state, any extra bits).  For
// reachable configurations C_a = u_a . r_a and C_b = u_b . r_b (steps >= T0) take accepting choices
// s_a, s_b.  If s_a = s_b then u_b . r_a and u_a . r_b are in L, so they never halt.  Hence if, for
// every pair a != b of a set of n reachable configurations, at least one CROSSING (left part of one,
// head + right part + state of the other) halts, the s_a are pairwise distinct: A has >= n states.
// Side R: the same with the part strictly RIGHT of the head, read from its right end.
//
// For each machine: simulate to T0, sample M configurations (every D steps, or at record times of the
// head = new leftmost / rightmost cell), compute all crossings (T1 steps each), find a large clique of
// the "some crossing halts" graph (greedy with restarts) and print it with witnesses.
//   gcc -O2 -o fool fool.c && ./fool MACHINES T0 M D T1 MODE      (MODE 0: every D steps, 1: records)
// Output per machine and side: "id machine side S T0 .. n N times t1,t2,.. wit a:b:dir:steps ..."
// (dir 0: left part of t_a with the rest of t_b halts; dir 1: left part of t_b with the rest of t_a).
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TAPE (1 << 22)
#define MMAX 512
static unsigned char tape[TAPE], work[TAPE];
static int W[12], Dd[12], Nn[12], H[12];
static unsigned char *Ls[MMAX], *Rs[MMAX];  // left part (cells lo..pos-1), rest (pos..hi)
static long Ln[MMAX], Rn[MMAX], Tt[MMAX];
static int Qs[MMAX];
static long Hx[MMAX][MMAX];                  // halting steps of crossing (left a, rest b), -1 if none

static long run_tm(unsigned char *t, long pos, int q, long steps, long *lo, long *hi) {
    for (long s = 0; s < steps; s++) {
        int i = 2 * q + t[pos];
        if (H[i]) return s;
        t[pos] = W[i]; pos += Dd[i]; q = Nn[i];
        if (pos < *lo) *lo = pos;
        if (pos > *hi) *hi = pos;
        if (pos < 2 || pos > TAPE - 3) return -2;
    }
    if (H[2 * q + t[pos]]) return steps;
    return -1;
}

static long wlo = 1, whi = TAPE - 2;
// crossing: left part of a (cells strictly left of the head) + rest of b (head cell .. right end, state)
static long crossing(int a, int b, long T1) {
    long base = TAPE / 2;
    memset(work + wlo, 0, whi - wlo + 1);
    memcpy(work + base - Ln[a], Ls[a], Ln[a]);
    memcpy(work + base, Rs[b], Rn[b]);
    long l2 = base - Ln[a], h2 = base + Rn[b];
    long r = run_tm(work, base, Qs[b], T1, &l2, &h2);
    wlo = l2 - 1 < 1 ? 1 : l2 - 1;
    whi = h2 + 1 > TAPE - 2 ? TAPE - 2 : h2 + 1;
    return r;
}

static unsigned long long rs = 88172645463325252ULL;
static unsigned long long rnd(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }

static unsigned char ADJ[MMAX][MMAX];
static long g_nodes; static int g_exact, g_bestn, g_best[MMAX];
#define NODE_LIMIT 20000000L
// Tomita-style MCQ: cand[] in some order; greedy colouring gives an upper bound per vertex.
static void expand(int *R, int nr, int *cand, int nc) {
    if (++g_nodes > NODE_LIMIT) { g_exact = 0; return; }
    int col[MMAX], ord[MMAX], no = 0;
    // greedy sequential colouring of cand
    static int classes[MMAX][MMAX]; int csz[MMAX], ncol = 0;
    for (int i = 0; i < nc; i++) {
        int v = cand[i], c = 0;
        for (; c < ncol; c++) {
            int ok = 1;
            for (int j = 0; j < csz[c] && ok; j++) ok = !ADJ[v][classes[c][j]];
            if (ok) break;
        }
        if (c == ncol) { csz[ncol++] = 0; }
        classes[c][csz[c]++] = v;
    }
    for (int c = 0; c < ncol; c++) for (int j = 0; j < csz[c]; j++) { ord[no] = classes[c][j]; col[no] = c + 1; no++; }
    for (int i = no - 1; i >= 0; i--) {
        if (nr + col[i] <= g_bestn) return;
        int v = ord[i];
        R[nr] = v;
        int nc2 = 0, cand2[MMAX];
        for (int j = 0; j < i; j++) if (ADJ[v][ord[j]]) cand2[nc2++] = ord[j];
        if (nc2 == 0) {
            if (nr + 1 > g_bestn) { g_bestn = nr + 1; memcpy(g_best, R, (nr + 1) * sizeof(int)); }
        } else expand(R, nr + 1, cand2, nc2);
        if (g_nodes > NODE_LIMIT) return;
    }
}

int main(int argc, char **argv) {
    FILE *f = fopen(argv[1], "r");
    long T0 = atol(argv[2]); int M = atoi(argv[3]); long D = atol(argv[4]); long T1 = atol(argv[5]);
    int mode = atoi(argv[6]);
    if (M > MMAX) M = MMAX;
    char id[64], m[64];
    while (fscanf(f, "%63s %63s", id, m) == 2) {
        for (int q = 0; q < 6; q++) for (int b = 0; b < 2; b++) {
            char *t = m + q * 7 + b * 3; int i = 2 * q + b;
            H[i] = (t[0] == '-');
            if (!H[i]) { W[i] = t[0] - '0'; Dd[i] = t[1] == 'R' ? 1 : -1; Nn[i] = t[2] - 'A'; }
        }
        for (int side = 0; side < 2; side++) {
            // side 1 = mirror machine (right part becomes left part)
            if (side == 1) for (int i = 0; i < 12; i++) Dd[i] = -Dd[i];
            memset(tape, 0, TAPE);
            long lo = TAPE / 2, hi = TAPE / 2, pos = TAPE / 2; int q = 0; long t = 0; int ok = 1;
            int n = 0;
            long rlo = pos, rhi = pos;
            while (n < M && ok) {
                int take = 0;
                if (t >= T0) {
                    if (mode == 0) take = ((t - T0) % D == 0);
                    else take = (pos < rlo || pos > rhi);
                }
                if (pos < rlo) rlo = pos;
                if (pos > rhi) rhi = pos;
                if (take) {
                    long l = lo, h = hi;
                    while (l < pos && tape[l] == 0) l++;
                    while (h > pos && tape[h] == 0) h--;
                    Ln[n] = pos - l; Rn[n] = h - pos + 1; Qs[n] = q; Tt[n] = t;
                    Ls[n] = realloc(Ls[n], Ln[n] + 1); Rs[n] = realloc(Rs[n], Rn[n] + 1);
                    memcpy(Ls[n], tape + l, Ln[n]); memcpy(Rs[n], tape + pos, Rn[n]);
                    n++;
                }
                int i = 2 * q + tape[pos];
                if (H[i]) { ok = 0; break; }
                tape[pos] = W[i]; pos += Dd[i]; q = Nn[i]; t++;
                if (pos < lo) lo = pos;
                if (pos > hi) hi = pos;
                if (pos < 2 || pos > TAPE - 3 || t > T0 + (long)M * D * 50) break;
            }
            if (!ok) { printf("%s %s side %c halts\n", id, m, side ? 'R' : 'L'); continue; }
            long ne = 0;
            for (int a = 0; a < n; a++) for (int b = 0; b < n; b++) {
                Hx[a][b] = a == b ? -1 : crossing(a, b, T1);
                if (Hx[a][b] >= 0) ne++;
            }
            // greedy clique with restarts, then exact branch and bound (MCQ-style colour bound, node limit)
            static int best[MMAX], cur[MMAX], order[MMAX], deg[MMAX];
            int nb = 0;
            for (int a = 0; a < n; a++) { deg[a] = 0; for (int b = 0; b < n; b++) { ADJ[a][b] = (a != b) && (Hx[a][b] >= 0 || Hx[b][a] >= 0); deg[a] += ADJ[a][b]; } }
            for (int rep = 0; rep < 400; rep++) {
                for (int a = 0; a < n; a++) order[a] = a;
                for (int a = n - 1; a > 0; a--) { int j = rnd() % (a + 1); int x = order[a]; order[a] = order[j]; order[j] = x; }
                if (rep % 2 == 0)  // degree-biased order
                    for (int a = 1; a < n; a++) { int x = order[a], j = a; while (j > 0 && deg[order[j - 1]] < deg[x]) { order[j] = order[j - 1]; j--; } order[j] = x; }
                int nc = 0;
                for (int k = 0; k < n; k++) {
                    int v = order[k], okv = 1;
                    for (int c = 0; c < nc && okv; c++) okv = ADJ[v][cur[c]];
                    if (okv) cur[nc++] = v;
                }
                if (nc > nb) { nb = nc; memcpy(best, cur, nc * sizeof(int)); }
            }
            {
                int cand[MMAX], nc = 0;
                for (int a = 0; a < n; a++) cand[nc++] = a;
                // sort candidates by degree (descending) for a better initial colouring
                for (int a = 1; a < nc; a++) { int x = cand[a], j = a; while (j > 0 && deg[cand[j - 1]] < deg[x]) { cand[j] = cand[j - 1]; j--; } cand[j] = x; }
                g_nodes = 0; g_exact = 1; g_bestn = nb; memcpy(g_best, best, nb * sizeof(int));
                expand(cur, 0, cand, nc);
                if (g_bestn > nb) { nb = g_bestn; memcpy(best, g_best, nb * sizeof(int)); }
            }
            printf("%s %s side %c T0 %ld M %d D %ld T1 %ld mode %d edges %ld of %ld n %d exact %d times", id, m, side ? 'R' : 'L',
                   T0, n, D, T1, mode, ne, (long)n * (n - 1), nb, g_exact);
            for (int c = 0; c < nb; c++) printf("%c%ld", c ? ',' : ' ', Tt[best[c]]);
            printf(" wit");
            for (int x = 0; x < nb; x++) for (int y = x + 1; y < nb; y++) {
                int a = best[x], b = best[y];
                // the direction with the shorter halting run (cheaper to check)
                if (Hx[a][b] >= 0 && (Hx[b][a] < 0 || Hx[a][b] <= Hx[b][a])) printf(" %d:%d:0:%ld", x, y, Hx[a][b]);
                else printf(" %d:%d:1:%ld", x, y, Hx[b][a]);
            }
            printf("\n");
            fflush(stdout);
            if (side == 1) for (int i = 0; i < 12; i++) Dd[i] = -Dd[i];
        }
    }
    return 0;
}
