// foolcut.c -- fooling-set lower bounds with CUTS (generalises fool.c and the pumping bounds of
// lbpump.c; untrusted search, results re-verified by check_fool.py, format ctl-fool-v2).
//
// Vertex = (reachable configuration C_i at a step >= T0, cut j): the cut lies j cells left of the head
// (j = 0: at the head; j = |W_i|: before the left word W_i = cells from the leftmost nonzero cell to
// the head).  Fix accepting runs; the state of a vertex is the run's state at its cut.  If two vertices
// have the same state, the splice "W_a up to its cut + W_b from its cut + rest of C_b" is accepted (run
// surgery, DFA or NFA).  For two cuts of the SAME configuration the splice is a removal or a
// duplication of the segment between them, and with equal states the segment can be repeated t times.
// So: a clique of vertices whose pairs all have a halting splice => the left automaton needs >= clique
// size states.  Side R: mirror machine.
//   gcc -O2 -o foolcut foolcut.c && ./foolcut MACHINES T0 M D T1 TMAX
// J (cut offsets) = {0,1,2,3,4,5,6,8,10,12,16,24,32,48,64,96,128,192,256} and |W|, capped at MAXV vertices.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TAPE (1 << 22)
#define MAXV 1024
#define MMAX 256
static unsigned char tape[TAPE], work[TAPE];
static int W[12], Dd[12], Nn[12], H[12];
static unsigned char *Ls[MMAX], *Rs[MMAX];
static long Ln[MMAX], Rn[MMAX], Tt[MMAX];
static int Qs[MMAX];
static int VC[MAXV]; static long VJ[MAXV];         // vertex: config index, cut offset
static long Hx[MAXV][MAXV];  static int Tx[MAXV][MAXV];
static unsigned char ADJ[MAXV][MAXV];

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
// splice: prefix of left word of config a up to cut ja (cells [0, Ln[a]-ja) of Ls[a]),
// then (rep-1) extra copies of the segment (same config only), then left word of b from its cut, rest of b.
static long splice(int a, long ja, int b, long jb, int rep, long T1) {
    long base = TAPE / 2;
    memset(work + wlo, 0, whi - wlo + 1);
    long pa = Ln[a] - ja;              // prefix length
    long sb = Ln[b] - jb;              // start index of b's suffix
    long segl = (a == b) ? (pa - sb) : 0;   // duplicated segment length (a == b, pa > sb)
    long extra = (rep > 1 && segl > 0) ? (rep - 1) * segl : 0;
    long left = pa + extra + jb;
    if (left + Rn[b] > TAPE / 2 - 8) return -3;
    unsigned char *p = work + base - left;
    memcpy(p, Ls[a], pa); p += pa;
    for (int r = 1; r < rep && segl > 0; r++) { memcpy(p, Ls[a] + sb, segl); p += segl; }
    memcpy(p, Ls[b] + sb, jb); p += jb;
    memcpy(work + base, Rs[b], Rn[b]);
    long l2 = base - left, h2 = base + Rn[b];
    long r = run_tm(work, base, Qs[b], T1, &l2, &h2);
    wlo = l2 - 1 < 1 ? 1 : l2 - 1;
    whi = h2 + 1 > TAPE - 2 ? TAPE - 2 : h2 + 1;
    return r;
}

static long g_nodes; static int g_exact, g_bestn, g_best[MAXV];
#define NODE_LIMIT 20000000L
static int classes[MAXV][MAXV];
static void expand(int *R, int nr, int *cand, int nc) {
    if (++g_nodes > NODE_LIMIT) { g_exact = 0; return; }
    int *col = malloc(sizeof(int) * nc), *ord = malloc(sizeof(int) * nc), no = 0;
    int *csz = malloc(sizeof(int) * (nc + 1)), ncol = 0;
    // greedy colouring (classes is static: only used before recursion)
    for (int i = 0; i < nc; i++) {
        int v = cand[i], c = 0;
        for (; c < ncol; c++) {
            int ok = 1;
            for (int j = 0; j < csz[c] && ok; j++) ok = !ADJ[v][classes[c][j]];
            if (ok) break;
        }
        if (c == ncol) csz[ncol++] = 0;
        classes[c][csz[c]++] = v;
    }
    for (int c = 0; c < ncol; c++) for (int j = 0; j < csz[c]; j++) { ord[no] = classes[c][j]; col[no] = c + 1; no++; }
    int *cand2 = malloc(sizeof(int) * nc);
    for (int i = no - 1; i >= 0; i--) {
        if (nr + col[i] <= g_bestn) break;
        int v = ord[i];
        R[nr] = v;
        int nc2 = 0;
        for (int j = 0; j < i; j++) if (ADJ[v][ord[j]]) cand2[nc2++] = ord[j];
        if (nc2 == 0) {
            if (nr + 1 > g_bestn) { g_bestn = nr + 1; memcpy(g_best, R, (nr + 1) * sizeof(int)); }
        } else expand(R, nr + 1, cand2, nc2);
        if (g_nodes > NODE_LIMIT) break;
    }
    free(col); free(ord); free(csz); free(cand2);
}

int main(int argc, char **argv) {
    FILE *f = fopen(argv[1], "r");
    long T0 = atol(argv[2]); int M = atoi(argv[3]); long D = atol(argv[4]); long T1 = atol(argv[5]);
    int TMAX = argc > 6 ? atoi(argv[6]) : 1;
    if (M > MMAX) M = MMAX;
    static const long JS[] = {0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256};
    int NJ = sizeof(JS) / sizeof(JS[0]);
    char id[64], m[64];
    while (fscanf(f, "%63s %63s", id, m) == 2) {
        for (int q = 0; q < 6; q++) for (int b = 0; b < 2; b++) {
            char *t = m + q * 7 + b * 3; int i = 2 * q + b;
            H[i] = (t[0] == '-');
            if (!H[i]) { W[i] = t[0] - '0'; Dd[i] = t[1] == 'R' ? 1 : -1; Nn[i] = t[2] - 'A'; }
        }
        for (int side = 0; side < 2; side++) {
            if (side == 1) for (int i = 0; i < 12; i++) Dd[i] = -Dd[i];
            memset(tape, 0, TAPE);
            long lo = TAPE / 2, hi = TAPE / 2, pos = TAPE / 2; int q = 0; long t = 0; int ok = 1, n = 0;
            while (n < M) {
                if (t >= T0 && (t - T0) % D == 0) {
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
                if (pos < 2 || pos > TAPE - 3) { ok = 0; break; }
            }
            if (!ok) { printf("%s %s side %c halts-or-tape\n", id, m, side ? 'R' : 'L'); if (side == 1) for (int i = 0; i < 12; i++) Dd[i] = -Dd[i]; continue; }
            int nv = 0;
            for (int c = 0; c < n && nv < MAXV; c++) {
                for (int k = 0; k < NJ && nv < MAXV; k++) if (JS[k] < Ln[c]) { VC[nv] = c; VJ[nv] = JS[k]; nv++; }
                if (nv < MAXV) { VC[nv] = c; VJ[nv] = Ln[c]; nv++; }
            }
            long ne = 0;
            for (int a = 0; a < nv; a++) for (int b = 0; b < nv; b++) {
                Hx[a][b] = -1; Tx[a][b] = 1;
                if (a == b) continue;
                Hx[a][b] = splice(VC[a], VJ[a], VC[b], VJ[b], 1, T1);
                // same configuration, duplication (a's cut right of b's cut, i.e. smaller j): t-fold repeats
                if (Hx[a][b] < 0 && VC[a] == VC[b] && VJ[a] < VJ[b])
                    for (int r = 2; r <= TMAX && Hx[a][b] < 0; r++) {
                        long h = splice(VC[a], VJ[a], VC[b], VJ[b], r, T1);
                        if (h >= 0) { Hx[a][b] = h; Tx[a][b] = r; }
                    }
                if (Hx[a][b] >= 0) ne++;
            }
            static int best[MAXV], cur[MAXV], cand[MAXV], deg[MAXV];
            for (int a = 0; a < nv; a++) { deg[a] = 0; for (int b = 0; b < nv; b++) { ADJ[a][b] = (a != b) && (Hx[a][b] >= 0 || Hx[b][a] >= 0); deg[a] += ADJ[a][b]; } }
            int nc = 0;
            for (int a = 0; a < nv; a++) cand[nc++] = a;
            for (int a = 1; a < nc; a++) { int x = cand[a], j = a; while (j > 0 && deg[cand[j - 1]] < deg[x]) { cand[j] = cand[j - 1]; j--; } cand[j] = x; }
            g_nodes = 0; g_exact = 1; g_bestn = 0;
            expand(cur, 0, cand, nc);
            int nb = g_bestn; memcpy(best, g_best, nb * sizeof(int));
            printf("%s %s side %c T0 %ld M %d D %ld T1 %ld TMAX %d V %d edges %ld of %ld n %d exact %d vert", id, m, side ? 'R' : 'L',
                   T0, n, D, T1, TMAX, nv, ne, (long)nv * (nv - 1), nb, g_exact);
            for (int c = 0; c < nb; c++) printf("%c%ld:%ld", c ? ',' : ' ', Tt[VC[best[c]]], VJ[best[c]]);
            printf(" wit");
            for (int x = 0; x < nb; x++) for (int y = x + 1; y < nb; y++) {
                int a = best[x], b = best[y];
                int useab = Hx[a][b] >= 0 && (Hx[b][a] < 0 || Hx[a][b] <= Hx[b][a]);
                if (useab) printf(" %d:%d:0:%ld:%d", x, y, Hx[a][b], Tx[a][b]);
                else printf(" %d:%d:1:%ld:%d", x, y, Hx[b][a], Tx[b][a]);
            }
            printf("\n");
            fflush(stdout);
            if (side == 1) for (int i = 0; i < 12; i++) Dd[i] = -Dd[i];
        }
    }
    return 0;
}
