// s1-triage tracer: emit macro-compressed tape snapshots at "sweep end" events.
// Usage: trace <file of "id machine" [anchor]> <log2 max steps> <max events> [log2 start]
// If a line has a third field (transition index 0..11 = state*2+read symbol), events are emitted each time
// that transition fires (instead of at sweep ends): "rare transition anchors". Third field -2 = record
// anchor: an event at every new tape cell (useful for counters, where each record is an overflow).
// An event is emitted when the head stands on the leftmost (rightmost) visited cell after having been
// >= 4 cells away from that edge since the previous event at that edge, after step 2^start.
// Output per machine: one JSON line {"id","machine","events":[[t,side,state,head_off,"tokens"],...]}
// tokens: space separated "BLOCK^COUNT" items from greedy block compression (block len 1..8).
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#define TAPE_BITS 25
#define TAPE_SIZE (1L << TAPE_BITS)
#define HALT 6
typedef struct { uint8_t w; int8_t d; uint8_t ns; } Tr;
static uint8_t *tape;
static char *obuf;
static long obuf_cap = 1L << 26;

static int parse(const char *s, Tr T[12]) {
  for (int st = 0; st < 6; st++)
    for (int r = 0; r < 2; r++) {
      const char *p = s + st * 7 + r * 3;
      Tr *t = &T[st * 2 + r];
      if (p[0] == '-') { t->w = 1; t->d = 1; t->ns = HALT; continue; }
      t->w = p[0] - '0'; t->d = (p[1] == 'R') ? 1 : -1; t->ns = p[2] - 'A';
    }
  return 0;
}

// greedy block compression of tape[a..b] into out; returns length written
static long compress(long a, long b, char *out, long cap) {
  long i = a, o = 0;
  while (i <= b && o < cap - 64) {
    long best_cov = 1, best_k = 1, best_c = 1;
    for (int k = 1; k <= 8; k++) {
      if (i + 2 * k - 1 > b) break;
      long c = 1;
      long j = i + k;
      while (j + k - 1 <= b && memcmp(tape + i, tape + j, k) == 0) { c++; j += k; }
      if (c >= 2 && c * k > best_cov) { best_cov = c * k; best_k = k; best_c = c; }
    }
    if (best_c < 2) { best_k = 1; best_c = 1; }
    if (o) out[o++] = ' ';
    for (int q = 0; q < best_k; q++) out[o++] = '0' + tape[i + q];
    o += snprintf(out + o, cap - o, "^%ld", best_c);
    i += best_k * best_c;
  }
  out[o] = 0;
  return o;
}

int main(int argc, char **argv) {
  FILE *f = fopen(argv[1], "r");
  int logmax = atoi(argv[2]);
  long maxev = atol(argv[3]);
  long long logstart = argc > 4 ? atoll(argv[4]) : 16;
  uint64_t maxsteps = 1ULL << logmax;
  uint64_t start = logstart > 64 ? (uint64_t)logstart : (1ULL << logstart);  // >64 = absolute step
  tape = malloc(TAPE_SIZE);
  obuf = malloc(obuf_cap);
  char line[256], idbuf[64], mbuf[128];
  while (fgets(line, sizeof line, f)) {
    int anchor = -1;
    int nf = sscanf(line, "%63s %127s %d", idbuf, mbuf, &anchor);
    if (nf < 2) continue;
    if (nf < 3) anchor = -1;
    if (anchor < -2) anchor = -1;
    Tr T[12];
    parse(mbuf, T);
    memset(tape, 0, TAPE_SIZE);
    long pos = TAPE_SIZE / 2, lmost = pos, rmost = pos;
    int st = 0;
    int awayL = 1, awayR = 1;
    uint64_t t = 0;
    long nev = 0;
    long budget = 1L << 25;  // max chars of token output per machine
    printf("{\"id\":\"%s\",\"machine\":\"%s\",\"anchor\":%d,\"events\":[", idbuf, mbuf, anchor);
    while (t < maxsteps && nev < maxev && budget > 0) {
      uint8_t r = tape[pos];
      int tidx = st * 2 + r;
      Tr tr = T[tidx];
      if (tr.ns == HALT) break;
      tape[pos] = tr.w;
      pos += tr.d;
      st = tr.ns;
      t++;
      int isrec = 0;
      if (pos < lmost) { lmost = pos; isrec = -1; }
      if (pos > rmost) { rmost = pos; isrec = 1; }
      if (pos < 2 || pos > TAPE_SIZE - 3) break;
      if (pos - lmost >= 4) awayL = 1;
      if (rmost - pos >= 4) awayR = 1;
      int side = 0;
      if (anchor >= 0) {
        if (tidx == anchor) side = 2;
      } else if (anchor == -2) {
        side = isrec;  // record anchor: every new cell
      } else if (pos == lmost && awayL) { side = -1; awayL = 0; }
      else if (pos == rmost && awayR) { side = 1; awayR = 0; }
      if (side) {
        if (t >= start && rmost - lmost < 4000000) {
          long n = compress(lmost, rmost, obuf, obuf_cap);
          budget -= n;
          printf("%s[%llu,%d,%d,%ld,\"%s\"]", nev ? "," : "", (unsigned long long)t, side, st, pos - lmost, obuf);
          nev++;
        }
      }
    }
    printf("],\"steps\":%llu}\n", (unsigned long long)t);
    fflush(stdout);
  }
  return 0;
}
