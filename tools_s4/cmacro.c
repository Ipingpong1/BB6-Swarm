// s4 cmacro: fast block-macro simulator with chain steps, for pushing the "no halt below N steps"
// frontier of holdouts that the rule prover does not accelerate. Exact unsigned 128-bit step count.
// Usage: cmacro K OFF MAXSTEPS_LOG10 SECONDS < machines   (one machine per line, first token)
//   OFF: grid offset; initial phase: direct simulation until >= 64 steps and head at a block boundary.
// Output per machine: "<machine> HALT <steps> | RUN <steps_reached> <loops> | OVERFLOW"
// Design: Marxen-Buntrock macro machine (blocks of K cells, memoised in-block transitions),
// RLE stacks, chain steps across whole runs. Own implementation.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>
typedef unsigned __int128 u128;
#define MAXK 16
#define MAXSTACK (1<<22)
static int K, NS;
static int tw[8][2], tmv[8][2], tnx[8][2];
// memo: index (q*2+d)*2^K + b -> packed result
static int32_t *memo_nb, *memo_q, *memo_d, *memo_st; // memo_q = -1 unknown, -2 halt, -3 loop
typedef struct { uint32_t sym; uint64_t cnt; } blk; // cnt == UINT64_MAX means infinite
static blk L[MAXSTACK], R[MAXSTACK];
static int nl, nr;
static void prs(const char *m) {
  NS = (strlen(m) + 1) / 7;
  for (int s = 0; s < NS; s++) for (int b = 0; b < 2; b++) {
    const char *t = m + s * 7 + b * 3;
    if (t[0] == '-' || t[2] == 'Z' || t[2] == '-') { tnx[s][b] = -1; tw[s][b] = 1; tmv[s][b] = 1; }
    else { tw[s][b] = t[0] - '0'; tmv[s][b] = t[1] == 'R' ? 1 : -1; tnx[s][b] = t[2] - 'A'; }
  }
}
static void trans(int q, int d, uint32_t b, int *nb, int *nq, int *nd, int *st) {
  size_t idx = ((size_t)(q * 2 + (d > 0)) << K) + b;
  if (memo_q[idx] != -1 || memo_st[idx] != -1) { *nb = memo_nb[idx]; *nq = memo_q[idx]; *nd = memo_d[idx]; *st = memo_st[idx]; return; }
  int p = d > 0 ? 0 : K - 1; int steps = 0; uint32_t c = b; int bound = 2 * K * NS * (1 << K) + 10;
  while (p >= 0 && p < K) {
    int s = (c >> p) & 1;
    steps++;
    if (tnx[q][s] < 0) { c |= (1u << p); memo_nb[idx] = c; memo_q[idx] = -2; memo_d[idx] = 0; memo_st[idx] = steps; *nb = c; *nq = -2; *nd = 0; *st = steps; return; }
    if (tw[q][s]) c |= (1u << p); else c &= ~(1u << p);
    p += tmv[q][s]; q = tnx[q][s];
    if (steps > bound) { memo_q[idx] = -3; memo_st[idx] = 0; *nq = -3; return; }
  }
  memo_nb[idx] = c; memo_q[idx] = q; memo_d[idx] = p >= K ? 1 : -1; memo_st[idx] = steps;
  *nb = c; *nq = q; *nd = memo_d[idx]; *st = steps;
}
static int ovf = 0;
#define CNTMAX (((uint64_t)1) << 60)
static void push(blk *S, int *n, uint32_t sym, uint64_t c) {
  if (S[*n - 1].sym == sym) { if (S[*n - 1].cnt != UINT64_MAX) { S[*n - 1].cnt += c; if (S[*n - 1].cnt > CNTMAX) ovf = 1; } }
  else { S[*n].sym = sym; S[*n].cnt = c; (*n)++; if (c > CNTMAX && c != UINT64_MAX) ovf = 1; }
}
static void pr128(u128 v, char *buf) {
  char tmp[64]; int i = 0; if (v == 0) { strcpy(buf, "0"); return; }
  while (v) { tmp[i++] = '0' + (int)(v % 10); v /= 10; }
  for (int j = 0; j < i; j++) buf[j] = tmp[i - 1 - j]; buf[i] = 0;
}
int main(int argc, char **argv) {
  K = atoi(argv[1]); int OFF = atoi(argv[2]); double maxlog = atof(argv[3]); double secs = atof(argv[4]);
  u128 maxsteps = 1; for (int i = 0; i < (int)maxlog; i++) maxsteps *= 10;
  size_t msz = (size_t)16 << K;
  memo_nb = malloc(msz * 4); memo_q = malloc(msz * 4); memo_d = malloc(msz * 4); memo_st = malloc(msz * 4);
  char line[256];
  static uint8_t tape[1 << 16];
  while (fgets(line, sizeof line, stdin)) {
    char m[128]; if (sscanf(line, "%127s", m) != 1) continue;
    prs(m);
    for (size_t i = 0; i < msz; i++) { memo_q[i] = -1; memo_st[i] = -1; }
    // initial direct phase
    memset(tape, 0, sizeof tape);
    int pos = 1 << 15, origin = pos, q = 0, lo = pos, hi = pos, mv = 1; u128 steps = 0; int halted = 0;
    while (1) {
      int s = tape[pos];
      if (tnx[q][s] < 0) { steps++; halted = 1; break; }
      tape[pos] = tw[q][s]; mv = tmv[q][s]; pos += mv; q = tnx[q][s]; steps++;
      if (pos < lo) lo = pos; if (pos > hi) hi = pos;
      if (steps >= 64) { int rel = ((pos - origin - OFF) % K + K) % K; if ((mv > 0 && rel == 0) || (mv < 0 && rel == K - 1)) break; }
    }
    char buf[64];
    if (halted) { pr128(steps, buf); printf("%s HALT %s direct\n", m, buf); fflush(stdout); continue; }
    int fr = mv > 0 ? pos : pos + 1;
    nl = 1; nr = 1; L[0].sym = 0; L[0].cnt = UINT64_MAX; R[0].sym = 0; R[0].cnt = UINT64_MAX;
    // right blocks
    { uint32_t rb[4096]; int n = 0; for (int p = fr; p <= hi + K; p += K) { uint32_t b = 0; for (int i = 0; i < K; i++) b |= (uint32_t)tape[p + i] << i; rb[n++] = b; }
      while (n && rb[n - 1] == 0) n--; for (int i = n - 1; i >= 0; i--) push(R, &nr, rb[i], 1); }
    { uint32_t lb[4096]; int n = 0; for (int p = fr - K; p + K - 1 >= lo - K; p -= K) { uint32_t b = 0; for (int i = 0; i < K; i++) b |= (uint32_t)tape[p + i] << i; lb[n++] = b; }
      while (n && lb[n - 1] == 0) n--; for (int i = n - 1; i >= 0; i--) push(L, &nl, lb[i], 1); }
    ovf = 0;
    int d = mv; uint64_t loops = 0; int status = 0; // 0 run, 1 halt, 2 inf, 3 overflow, 4 loop
    clock_t t0 = clock(); double lim = secs * CLOCKS_PER_SEC;
    while (1) {
      blk *rd = d > 0 ? R : L; int *nrd = d > 0 ? &nr : &nl;
      blk *wr = d > 0 ? L : R; int *nwr = d > 0 ? &nl : &nr;
      blk *top = &rd[*nrd - 1];
      int nb, nq, nd, st;
      trans(q, d, top->sym, &nb, &nq, &nd, &st);
      loops++;
      if (nq == -2) { steps += st; status = 1; break; }
      if (nq == -3) { status = 4; break; }
      if (nq == q && nd == d) {
        uint64_t c = top->cnt;
        if (c == UINT64_MAX) { status = 2; break; }
        (*nrd)--; push(wr, nwr, nb, c); steps += (u128)c * st;
      } else {
        if (top->cnt != UINT64_MAX) { if (top->cnt == 1) (*nrd)--; else top->cnt--; }
        if (nd == d) push(wr, nwr, nb, 1); else push(rd, nrd, nb, 1);
        q = nq; d = nd; steps += st;
      }
      if (nl >= MAXSTACK - 2 || nr >= MAXSTACK - 2) { status = 3; break; }
      if (ovf || (steps >> 120)) { status = 3; break; }
      if ((loops & 0xFFFFF) == 0) { if (clock() - t0 > lim || steps > maxsteps) break; }
    }
    pr128(steps, buf);
    if (status == 1) printf("%s HALT %s loops %lu\n", m, buf, (unsigned long)loops);
    else if (status == 2) printf("%s INF_SWEEP %s\n", m, buf);
    else if (status == 3) printf("%s OVERFLOW %s\n", m, buf);
    else if (status == 4) printf("%s INBLOCK_LOOP %s\n", m, buf);
    else printf("%s RUN %s loops %lu blocks %d\n", m, buf, (unsigned long)loops, nl + nr);
    fflush(stdout);
  }
}
