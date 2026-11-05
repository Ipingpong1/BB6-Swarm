// s1-triage merge check for same-table groups: do two machines' runs reach the same configuration?
// A configuration = (state, non-blank tape content, head position relative to the leftmost 1). Two runs that
// share one configuration (up to translation) are identical from then on (determinism), so one halts iff the
// other does (with a fixed step offset). We compare configurations at intrinsic events: the head stands
// exactly one cell outside the non-blank span (left or right). Hashes are 64-bit; every hash match is then
// verified by re-simulating both machines to the two times and comparing the configurations exactly.
// Every member is simulated as the group's REFERENCE table started in the member's own start state (state
// names and directions are then comparable; a mirrored member's run is the mirror image, same halting).
// Usage: merge <file of "group id reference_table start_state"> <log2 steps per machine>
// Output per pair with a verified common configuration: MERGE group idA tA idB tB (verified=1)
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#define TB 26
#define TS (1L << TB)
#define HALT 6
typedef struct { uint8_t w; int8_t d; uint8_t ns; } Tr;
static void parse(const char *s, Tr T[12]) {
  for (int st = 0; st < 6; st++)
    for (int r = 0; r < 2; r++) {
      const char *p = s + st * 7 + r * 3;
      Tr *t = &T[st * 2 + r];
      if (p[0] == '-' || p[2] < 'A' || p[2] > 'F') { t->w = 1; t->d = 1; t->ns = HALT; continue; }
      t->w = p[0] - '0'; t->d = p[1] == 'R' ? 1 : -1; t->ns = p[2] - 'A';
    }
}
typedef struct { uint64_t h; uint64_t t; } Ev;
static uint8_t *tape;
// simulate; collect events (or stop at time stop_t and leave the configuration in tape/pos/st)
static long run(Tr T[12], int st0, uint64_t maxt, Ev *ev, long maxev, uint64_t stop_t, long *opos, int *ost, long *olo1, long *ohi1) {
  memset(tape, 0, TS);
  long pos = TS / 2, lo1 = -1, hi1 = -1;  // span of 1s (extended on writes of 1, shrunk when an edge 1 is erased)
  int st = st0; long nev = 0; uint64_t t = 0;
  while (t < maxt) {
    if (t == stop_t) break;
    uint8_t r = tape[pos]; Tr tr = T[st * 2 + r];
    if (tr.ns == HALT) break;
    tape[pos] = tr.w;
    if (tr.w) { if (lo1 < 0 || pos < lo1) lo1 = pos; if (pos > hi1) hi1 = pos; }
    else if (r) {  // erased a 1 at an edge: shrink
      if (pos == lo1) { while (lo1 <= hi1 && !tape[lo1]) lo1++; if (lo1 > hi1) lo1 = hi1 = -1; }
      else if (pos == hi1) { while (hi1 >= lo1 && !tape[hi1]) hi1--; if (hi1 < lo1) lo1 = hi1 = -1; }
    }
    pos += tr.d; st = tr.ns; t++;
    if (pos < 2 || pos > TS - 3) break;
    if (ev && lo1 >= 0 && (pos == lo1 - 1 || pos == hi1 + 1) && nev < maxev) {
      uint64_t h = 1469598103934665603ULL ^ (uint64_t)st ^ ((uint64_t)(pos - lo1 + 8) << 8);
      for (long i = lo1; i <= hi1; i++) { h ^= tape[i] + 0x9e3779b97f4a7c15ULL; h *= 1099511628211ULL; }
      h ^= (uint64_t)(hi1 - lo1) * 0x100000001b3ULL;
      ev[nev].h = h; ev[nev].t = t; nev++;
    }
  }
  if (opos) { *opos = pos; *ost = st; *olo1 = lo1; *ohi1 = hi1; }
  return ev ? nev : (long)t;
}
static int cmpev(const void *a, const void *b) {
  const Ev *x = a, *y = b; return x->h < y->h ? -1 : x->h > y->h ? 1 : (x->t < y->t ? -1 : x->t > y->t);
}
int main(int argc, char **argv) {
  FILE *f = fopen(argv[1], "r");
  int logmax = atoi(argv[2]);
  uint64_t maxt = 1ULL << logmax;
  tape = malloc(TS);
  uint8_t *snap = malloc(TS);
  char line[256], g[64], id[64], m[128];
  char gs[64][64], ids[64][64], ms[64][128], sts[64][8], sb[8];
  int n = 0;
  long maxev = 1L << 22;
  Ev *evA = malloc(sizeof(Ev) * maxev), *evB = malloc(sizeof(Ev) * maxev);
  char cur[64] = "";
  int done = 0;
  while (!done) {
    int got = fgets(line, sizeof line, f) && sscanf(line, "%63s %63s %127s %7s", g, id, m, sb) == 4;
    if (!got || (n && strcmp(g, cur))) {
      // process group gs[0..n-1]: compare every member with the first one
      Tr TA[12]; parse(ms[0], TA);
      int s0 = sts[0][0] - 'A';
      long na = run(TA, s0, maxt, evA, maxev, ~0ULL, 0, 0, 0, 0);
      qsort(evA, na, sizeof(Ev), cmpev);
      for (int j = 1; j < n; j++) {
        Tr TBt[12]; parse(ms[j], TBt);
        int s1 = sts[j][0] - 'A';
        long nb = run(TBt, s1, maxt, evB, maxev, ~0ULL, 0, 0, 0, 0);
        int found = 0;
        for (long q = 0; q < nb && !found; q++) {   // events of B in time order: first B event matching any A event
          long lo = 0, hi = na;
          while (lo < hi) { long mid = (lo + hi) / 2; if (evA[mid].h < evB[q].h) lo = mid + 1; else hi = mid; }
          if (lo < na && evA[lo].h == evB[q].h) {
            // verify exactly
            long pa, pb, la, ha, lb, hb; int sa, sb2;
            run(TA, s0, maxt + 1, 0, 0, evA[lo].t, &pa, &sa, &la, &ha);
            memcpy(snap, tape, TS);
            run(TBt, s1, maxt + 1, 0, 0, evB[q].t, &pb, &sb2, &lb, &hb);
            int ok = sa == sb2 && (ha - la) == (hb - lb) && (pa - la) == (pb - lb) && la >= 0 && lb >= 0 &&
                     memcmp(snap + la, tape + lb, ha - la + 1) == 0;
            printf("%s %s %s tA=%llu %s tB=%llu verified=%d\n", ok ? "MERGE" : "HASHONLY", gs[0], ids[0],
                   (unsigned long long)evA[lo].t, ids[j], (unsigned long long)evB[q].t, ok);
            if (ok) found = 1;
          }
        }
        if (!found) printf("NOMERGE %s %s %s events=%ld/%ld\n", gs[0], ids[0], ids[j], na, nb);
        fflush(stdout);
      }
      n = 0;
    }
    if (!got) { done = 1; break; }
    strcpy(cur, g); strcpy(gs[n], g); strcpy(ids[n], id); strcpy(ms[n], m); strcpy(sts[n], sb); n++;
  }
  return 0;
}
