// foolextk.c -- block version of foolext.c (ctl-fool-v3, ctl-macro-v1 with block size K): configurations
// at every D-th block crossing after T0 for each grid offset, left words of whole blocks, cuts counted
// in blocks, splices keep the block alignment.  Usage: ./foolextk MACHINES T0 M D T1 TMAX SMAX RELAX K
// Output lines carry "k K grid G" (G in the ORIGINAL orientation, also for side R).
// (derived from foolext.c:)
// foolext.c -- like foolcut.c (same splices, same output format, ctl-fool-v2), but cheaper: (1) exact
// maximum clique K of the CROSSING graph (cut 0) of M configurations, (2) the common neighbourhood S of
// K among all cuts of all configurations (tested against the members of K with early exit), (3) exact
// maximum clique Q of S (at most SMAX vertices of S are used); output K + Q (a clique: every vertex of S
// is adjacent to every member of K).  Untrusted search; re-verified by check_fool.py.
//   gcc -O2 -o foolext foolext.c && ./foolext MACHINES T0 M D T1 TMAX [SMAX [RELAX]]
// RELAX r > 0: S = pool vertices non-adjacent to at most r members of K; final clique over K + S.
// (derived from foolcut.c:)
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
#define MMAX 512
#define POOL 16384
static unsigned char tape[TAPE], work[TAPE];
static int W[12], Dd[12], Nn[12], H[12];
static unsigned char *Ls[MMAX], *Rs[MMAX];
static long Ln[MMAX], Rn[MMAX], Tt[MMAX], Ho[MMAX];
static long KB = 1;
static int Qs[MMAX];
static int VC[POOL]; static long VJ[POOL];         // vertex: config index, cut offset
static long Hx[MAXV][MAXV];  static int Tx[MAXV][MAXV];
static unsigned char ADJ[MAXV][MAXV];
static int VC2[MAXV]; static long VJ2[MAXV];
static int SMAX = 600, RELAX = 0;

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
    ja *= KB; jb *= KB;                // cuts are counted in blocks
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
    long r = run_tm(work, base + Ho[b], Qs[b], T1, &l2, &h2);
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
    if (argc > 7) SMAX = atoi(argv[7]);
    if (argc > 8) RELAX = atoi(argv[8]);
    if (argc > 9) KB = atol(argv[9]);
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
        for (int sg = 0; sg < 2 * KB; sg++) {
            int side = sg / KB; long gm = sg % KB;      // grid offset in the (possibly mirrored) frame
            long g0 = side ? ((1 - gm) % KB + KB) % KB : gm;
            if (side == 1 && gm == 0) for (int i = 0; i < 12; i++) Dd[i] = -Dd[i];
            memset(tape, 0, TAPE);
            long lo = TAPE / 2, hi = TAPE / 2, pos = TAPE / 2; int q = 0; long t = 0; int ok = 1, n = 0;
            long ncross = 0, prevb = 0;
            #define BLK(x) ((((x) - TAPE / 2 - gm) >= 0) ? (((x) - TAPE / 2 - gm) / KB) : -((-((x) - TAPE / 2 - gm) + KB - 1) / KB))
            prevb = BLK(pos);
            while (n < M) {
                long cb = BLK(pos);
                int cross = (t >= 1 && cb != prevb) || KB == 1;
                prevb = cb;
                if (t >= T0 && cross) {
                    if (ncross % D == 0) {
                        long hbs = TAPE / 2 + gm + KB * cb;
                        long l = lo, h = hi;
                        while (l < hbs && tape[l] == 0) l++;
                        long l0 = l < hbs ? TAPE / 2 + gm + KB * BLK(l) : hbs;
                        while (h > hbs + KB - 1 && tape[h] == 0) h--;
                        if (h < hbs + KB - 1) h = hbs + KB - 1;
                        Ln[n] = hbs - l0; Rn[n] = h - hbs + 1; Qs[n] = q; Tt[n] = t; Ho[n] = pos - hbs;
                        Ls[n] = realloc(Ls[n], Ln[n] + 1); Rs[n] = realloc(Rs[n], Rn[n] + 1);
                        memcpy(Ls[n], tape + l0, Ln[n]); memcpy(Rs[n], tape + hbs, Rn[n]);
                        n++;
                    }
                    ncross++;
                }
                int i = 2 * q + tape[pos];
                if (H[i]) { ok = 0; break; }
                tape[pos] = W[i]; pos += Dd[i]; q = Nn[i]; t++;
                if (pos < lo) lo = pos;
                if (pos > hi) hi = pos;
                if (pos < 2 * KB + 2 || pos > TAPE - 3 - 2 * KB) { ok = 0; break; }
            }
            if (!ok) { printf("%s %s side %c halts-or-tape\n", id, m, side ? 'R' : 'L'); if (side == 1 && gm == KB - 1) for (int i = 0; i < 12; i++) Dd[i] = -Dd[i]; continue; }
            // pool: all cuts of all configurations; vertices 0..n-1 are the cut-0 vertices (crossings)
            int nv = 0;
            for (int c = 0; c < n && nv < POOL; c++) { VC[nv] = c; VJ[nv] = 0; nv++; }
            for (int c = 0; c < n && nv < POOL; c++) {
                for (int k = 1; k < NJ && nv < POOL; k++) if (JS[k] * KB < Ln[c]) { VC[nv] = c; VJ[nv] = JS[k]; nv++; }
                if (nv < POOL && Ln[c] > 0) { VC[nv] = c; VJ[nv] = Ln[c] / KB; nv++; }
            }
            // (1) crossing graph on the first n vertices
            long ne = 0;
            int nn = n < MAXV ? n : MAXV;
            for (int a = 0; a < nn; a++) for (int b = 0; b < nn; b++) {
                Hx[a][b] = -1; Tx[a][b] = 1;
                if (a != b) Hx[a][b] = splice(VC[a], VJ[a], VC[b], VJ[b], 1, T1);
                if (Hx[a][b] >= 0) ne++;
            }
            static int best[MAXV], cur[MAXV], cand[MAXV], deg[MAXV];
            for (int a = 0; a < nn; a++) { deg[a] = 0; for (int b = 0; b < nn; b++) { ADJ[a][b] = (a != b) && (Hx[a][b] >= 0 || Hx[b][a] >= 0); deg[a] += ADJ[a][b]; } }
            int nc = 0;
            for (int a = 0; a < nn; a++) cand[nc++] = a;
            for (int a = 1; a < nc; a++) { int x = cand[a], j = a; while (j > 0 && deg[cand[j - 1]] < deg[x]) { cand[j] = cand[j - 1]; j--; } cand[j] = x; }
            g_nodes = 0; g_exact = 1; g_bestn = 0;
            expand(cur, 0, cand, nc);
            int nk = g_bestn; static int K[MAXV]; memcpy(K, g_best, nk * sizeof(int));
            int exact1 = g_exact;
            // (2) common neighbourhood of K among the other pool vertices (pool indices)
            static int Sv[POOL]; int ns = 0;
            static int inK[POOL]; memset(inK, 0, sizeof(int) * nv);
            for (int x = 0; x < nk; x++) inK[K[x]] = 1;
            for (int v = 0; v < nv && ns < SMAX; v++) {
                if (inK[v]) continue;
                int okv = 1, miss = 0;
                for (int x = 0; x < nk && okv; x++) {
                    int k = K[x];
                    long h1 = splice(VC[v], VJ[v], VC[k], VJ[k], 1, T1);
                    long h2 = h1 >= 0 ? 0 : splice(VC[k], VJ[k], VC[v], VJ[v], 1, T1);
                    if (h1 < 0 && h2 < 0 && VC[v] == VC[k]) {   // same configuration: t-fold duplications
                        for (int r = 2; r <= TMAX && h1 < 0 && h2 < 0; r++) {
                            if (VJ[v] < VJ[k]) h1 = splice(VC[v], VJ[v], VC[k], VJ[k], r, T1);
                            else h2 = splice(VC[k], VJ[k], VC[v], VJ[v], r, T1);
                        }
                    }
                    if (h1 < 0 && h2 < 0) miss++;
                    okv = miss <= RELAX;
                }
                if (okv) Sv[ns++] = v;
            }
            // (3) final vertex list: K first, then S (capped so that the total fits MAXV); all pairs recomputed
            int total = nk + ns; if (total > MAXV) total = MAXV;
            static int VL[MAXV];
            for (int x = 0; x < nk; x++) VL[x] = K[x];
            for (int x = nk; x < total; x++) VL[x] = Sv[x - nk];
            for (int a = 0; a < total; a++) for (int b = 0; b < total; b++) {
                Hx[a][b] = -1; Tx[a][b] = 1;
                if (a == b) continue;
                int va = VL[a], vb = VL[b];
                Hx[a][b] = splice(VC[va], VJ[va], VC[vb], VJ[vb], 1, T1);
                if (Hx[a][b] < 0 && VC[va] == VC[vb] && VJ[va] < VJ[vb])
                    for (int r = 2; r <= TMAX && Hx[a][b] < 0; r++) {
                        long h = splice(VC[va], VJ[va], VC[vb], VJ[vb], r, T1);
                        if (h >= 0) { Hx[a][b] = h; Tx[a][b] = r; }
                    }
            }
            for (int a = 0; a < total; a++) { deg[a] = 0; for (int b = 0; b < total; b++) { ADJ[a][b] = (a != b) && (Hx[a][b] >= 0 || Hx[b][a] >= 0); deg[a] += ADJ[a][b]; } }
            // exact maximum clique of K + S (K is not forced when RELAX > 0)
            nc = 0;
            for (int a = 0; a < total; a++) cand[nc++] = a;
            for (int a = 1; a < nc; a++) { int x = cand[a], j = a; while (j > 0 && deg[cand[j - 1]] < deg[x]) { cand[j] = cand[j - 1]; j--; } cand[j] = x; }
            g_nodes = 0; g_exact = 1; g_bestn = 0;
            expand(cur, 0, cand, nc);
            int nb = g_bestn;
            memcpy(best, g_best, nb * sizeof(int));
            for (int x = 0; x < nb; x++) for (int y = x + 1; y < nb; y++)
                if (!ADJ[best[x]][best[y]]) { fprintf(stderr, "BUG: not a clique\n"); exit(1); }
            g_exact = exact1 && g_exact;
            nv = total;
            for (int x = 0; x < total; x++) { VJ2[x] = VJ[VL[x]]; VC2[x] = VC[VL[x]]; }
            printf("%s %s side %c k %ld grid %ld T0 %ld M %d D %ld T1 %ld TMAX %d V %d edges %ld of %ld n %d exact %d vert", id, m, side ? 'R' : 'L', KB, g0,
                   T0, n, D, T1, TMAX, nv, ne, (long)nv * (nv - 1), nb, g_exact);
            for (int c = 0; c < nb; c++) printf("%c%ld:%ld", c ? ',' : ' ', Tt[VC2[best[c]]], VJ2[best[c]]);
            printf(" wit");
            for (int x = 0; x < nb; x++) for (int y = x + 1; y < nb; y++) {
                int a = best[x], b = best[y];
                int useab = Hx[a][b] >= 0 && (Hx[b][a] < 0 || Hx[a][b] <= Hx[b][a]);
                if (useab) printf(" %d:%d:0:%ld:%d", x, y, Hx[a][b], Tx[a][b]);
                else printf(" %d:%d:1:%ld:%d", x, y, Hx[b][a], Tx[b][a]);
            }
            printf("\n");
            fflush(stdout);
            if (side == 1 && gm == KB - 1) for (int i = 0; i < 12; i++) Dd[i] = -Dd[i];
        }
    }
    return 0;
}
