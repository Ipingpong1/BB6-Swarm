// s1-triage fast feature simulator for 6-state 2-symbol TMs (bbchallenge text format).
// Usage: sim <machines_file> <log2_max_steps> [first_line] [last_line]
// machines_file lines: "<id> <machine>"  (machine like 1RB1RF_1LC1LB_..., '---' = undefined/halt)
// Emits one JSON object per machine on stdout with behavioural features.
// Plain direct simulation; nothing here is used as a proof of anything.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#define TAPE_BITS 26
#define TAPE_SIZE (1L << TAPE_BITS)
#define MARGIN 16
#define MAXREC (1 << 22)
#define MAXSIDERUNS (1 << 20)
#define HALT 6

typedef struct { uint8_t w; int8_t d; uint8_t ns; } Tr;

static uint8_t *tape;
static uint64_t *rec_t;     // record times (index = record number)
static uint8_t *rec_side;   // 0 = left, 1 = right
static uint32_t *side_runs; // run lengths of consecutive same-side records
static int side_first;
#define BHEAD 256
#define BRING 1024
typedef struct { uint64_t t0; uint32_t size; uint8_t side; } Burst;
static Burst bhead[BHEAD], bring[BRING];
static long nburst;
static Burst curb;
static uint64_t last_rec_t;
static void push_burst(void) {
  if (nburst < BHEAD) bhead[nburst] = curb;
  bring[nburst % BRING] = curb;
  nburst++;
}
static void on_record(uint64_t t, int side) {
  if (curb.size > 0 && (side != curb.side || t - last_rec_t > 16)) { push_burst(); curb.size = 0; }
  if (curb.size == 0) { curb.t0 = t; curb.side = side; }
  curb.size++;
  last_rec_t = t;
}

static int parse(const char *s, Tr T[12]) {
  if (strlen(s) < 41) return -1;
  for (int st = 0; st < 6; st++)
    for (int r = 0; r < 2; r++) {
      const char *p = s + st * 7 + r * 3;
      Tr *t = &T[st * 2 + r];
      if (p[0] == '-' || p[2] == 'Z' || p[2] == 'H') { t->w = 1; t->d = 1; t->ns = HALT; continue; }
      t->w = p[0] - '0';
      t->d = (p[1] == 'R') ? 1 : -1;
      t->ns = p[2] - 'A';
      if (t->ns > 5 || t->w > 1) return -1;
    }
  return 0;
}

static void emit_snapshot(FILE *o, const char *kind, uint64_t t, int st, long pos, long lmost, long rmost, long ones, int full) {
  // run-length encode tape[lmost..rmost]
  long width = rmost - lmost + 1;
  fprintf(o, "{\"kind\":\"%s\",\"t\":%llu,\"st\":%d,\"head\":%ld,\"width\":%ld,\"ones\":%ld,", kind,
          (unsigned long long)t, st, pos - lmost, width, ones);
  // count runs first
  long nruns = 0;
  uint8_t prev = 2;
  for (long i = lmost; i <= rmost; i++) { if (tape[i] != prev) { nruns++; prev = tape[i]; } }
  fprintf(o, "\"nruns\":%ld,\"first\":%d,\"runs\":[", nruns, tape[lmost]);
  const long KEEP = full ? 150000 : 0;
  long ri = 0, len = 0;
  prev = tape[lmost];
  int firstout = 1;
  int elided = 0;
  for (long i = lmost; i <= rmost + 1; i++) {
    int c = (i <= rmost) ? tape[i] : 3;
    if (c == prev) { len++; continue; }
    // finish run ri with length len
    if (!full) { ri++; len = 1; prev = c; continue; }
    if (nruns <= 2 * KEEP || ri < KEEP || ri >= nruns - KEEP) {
      fprintf(o, firstout ? "%ld" : ",%ld", len);
      firstout = 0;
    } else if (!elided) {
      fprintf(o, firstout ? "-1" : ",-1");  // -1 marks elided middle section
      firstout = 0;
      elided = 1;
    }
    ri++;
    len = 1;
    prev = c;
  }
  fprintf(o, "]}");
}

int main(int argc, char **argv) {
  if (argc < 3) { fprintf(stderr, "usage: sim file log2steps [first last]\n"); return 1; }
  FILE *f = fopen(argv[1], "r");
  if (!f) { perror("open"); return 1; }
  int logmax = atoi(argv[2]);
  uint64_t maxsteps = 1ULL << logmax;
  int first = argc > 3 ? atoi(argv[3]) : 0, last = argc > 4 ? atoi(argv[4]) : 1 << 30;
  tape = malloc(TAPE_SIZE);
  rec_t = malloc(sizeof(uint64_t) * MAXREC);
  rec_side = malloc(MAXREC);
  side_runs = malloc(sizeof(uint32_t) * MAXSIDERUNS);
  char line[256], idbuf[64], mbuf[128];
  int lineno = -1;
  FILE *o = stdout;
  while (fgets(line, sizeof line, f)) {
    lineno++;
    if (lineno < first || lineno > last) continue;
    if (sscanf(line, "%63s %127s", idbuf, mbuf) != 2) continue;
    Tr T[12];
    if (parse(mbuf, T)) { fprintf(stderr, "bad machine %s\n", mbuf); continue; }
    memset(tape, 0, TAPE_SIZE);
    long pos = TAPE_SIZE / 2, lmost = pos, rmost = pos;
    int st = 0;
    uint64_t t = 0, use[12] = {0};
    uint64_t reversals = 0, sweeps = 0;
    int lastd = 0, lastedge = 0;
    long ones = 0;
    long nrec = 0, nleft = 0, nright = 0;
    long nsideruns = 0;
    int cur_side = -1;
    uint64_t next_cp = 1ULL << 10;
    int want_rec_snap = 0, full_rec = 0;
    int halted = 0, overflow = 0;
    nburst = 0; curb.size = 0; last_rec_t = 0;
    fprintf(o, "{\"id\":\"%s\",\"machine\":\"%s\",\"snaps\":[", idbuf, mbuf);
    int nsnap = 0;
    // checkpoint stats buffered
    char cpbuf[16384];
    int cpl = 0;
    cpl += snprintf(cpbuf + cpl, sizeof cpbuf - cpl, "[");
    int ncp = 0;
    while (1) {
      uint8_t r = tape[pos];
      int idx = st * 2 + r;
      Tr tr = T[idx];
      if (tr.ns == HALT) { halted = 1; break; }
      use[idx]++;
      tape[pos] = tr.w;
      ones += (long)tr.w - (long)r;
      if (tr.d != lastd) { reversals++; lastd = tr.d; }
      pos += tr.d;
      st = tr.ns;
      t++;
      int isrec = 0;
      if (pos < lmost) {
        lmost = pos; isrec = 1;
        if (nrec < MAXREC) { rec_t[nrec] = t; rec_side[nrec] = 0; }
        nrec++; nleft++; on_record(t, 0);
        if (cur_side != 0) { if (nsideruns < MAXSIDERUNS) side_runs[nsideruns] = 0; if (cur_side < 0) side_first = 0; nsideruns++; cur_side = 0; }
        if (nsideruns <= MAXSIDERUNS) side_runs[nsideruns - 1]++;
        if (pos < MARGIN) { overflow = 1; break; }
      } else if (pos > rmost) {
        rmost = pos; isrec = 1;
        if (nrec < MAXREC) { rec_t[nrec] = t; rec_side[nrec] = 1; }
        nrec++; nright++; on_record(t, 1);
        if (cur_side != 1) { if (nsideruns < MAXSIDERUNS) side_runs[nsideruns] = 0; if (cur_side < 0) side_first = 1; nsideruns++; cur_side = 1; }
        if (nsideruns <= MAXSIDERUNS) side_runs[nsideruns - 1]++;
        if (pos >= TAPE_SIZE - MARGIN) { overflow = 1; break; }
      }
      {
        long win = ((rmost - lmost) >> 5) + 1;
        if (pos - lmost <= win) { if (lastedge == 1) sweeps++; lastedge = -1; }
        else if (rmost - pos <= win) { if (lastedge == -1) sweeps++; lastedge = 1; }
      }
      if (isrec && want_rec_snap) {
        int sidebit = (pos == lmost) ? 1 : 2;
        if (want_rec_snap & sidebit) {
          want_rec_snap &= ~sidebit;
          if (rmost - lmost < (1L << 24)) {
            if (nsnap++) fputc(',', o);
            emit_snapshot(o, sidebit == 1 ? "recL" : "recR", t, st, pos, lmost, rmost, ones, full_rec);
          }
        }
      }
      if (t == next_cp) {
        want_rec_snap = (next_cp >= (1ULL << 14)) ? 3 : 0;
        full_rec = (next_cp >= (maxsteps >> 4));
        if (next_cp >= (1ULL << 14) && (rmost - lmost < (1L << 24))) {
          if (nsnap++) fputc(',', o);
          emit_snapshot(o, "cp", t, st, pos, lmost, rmost, ones, next_cp >= (maxsteps >> 2));
        }
        if (cpl < (int)sizeof cpbuf - 200)
          cpl += snprintf(cpbuf + cpl, sizeof cpbuf - cpl, "%s[%llu,%ld,%ld,%ld,%ld,%llu,%llu,%ld]", ncp ? "," : "",
                          (unsigned long long)t, rmost - lmost + 1, lmost - TAPE_SIZE / 2, rmost - TAPE_SIZE / 2,
                          ones, (unsigned long long)reversals, (unsigned long long)sweeps, nrec);
        ncp++;
        if (t >= maxsteps) break;
        next_cp <<= 1;
      }
    }
    if (nsnap++) fputc(',', o);
    emit_snapshot(o, "final", t, st, pos, lmost, rmost, ones, 1);
    cpl += snprintf(cpbuf + cpl, sizeof cpbuf - cpl, "]");
    fprintf(o, "],\"checkpoints\":%s", cpbuf);
    fprintf(o, ",\"steps\":%llu,\"halted\":%d,\"overflow\":%d,\"width\":%ld,\"lmost\":%ld,\"rmost\":%ld,\"head\":%ld,\"state\":%d,\"ones\":%ld",
            (unsigned long long)t, halted, overflow, rmost - lmost + 1, lmost - TAPE_SIZE / 2, rmost - TAPE_SIZE / 2,
            pos - TAPE_SIZE / 2, st, ones);
    fprintf(o, ",\"reversals\":%llu,\"sweeps\":%llu,\"nrec\":%ld,\"nleft\":%ld,\"nright\":%ld,\"nsideruns\":%ld,\"side_first\":%d",
            (unsigned long long)reversals, (unsigned long long)sweeps, nrec, nleft, nright, nsideruns, side_first);
    fprintf(o, ",\"use\":[");
    for (int i = 0; i < 12; i++) fprintf(o, i ? ",%llu" : "%llu", (unsigned long long)use[i]);
    fprintf(o, "]");
    // log-spaced record times: (n, t, side)
    fprintf(o, ",\"rec\":[");
    long lim = nrec < MAXREC ? nrec : MAXREC;
    int firstr = 1;
    double nx = 0;
    for (long n = 0; n < lim;) {
      fprintf(o, firstr ? "[%ld,%llu,%d]" : ",[%ld,%llu,%d]", n + 1, (unsigned long long)rec_t[n], rec_side[n]);
      firstr = 0;
      if (n < 256) n++;
      else { nx = n * 1.02; n = (long)nx > n ? (long)nx : n + 1; }
    }
    if (lim > 0 && lim - 1 > 256) fprintf(o, ",[%ld,%llu,%d]", lim, (unsigned long long)rec_t[lim - 1], rec_side[lim - 1]);
    fprintf(o, "]");
    // side runs: first 300 and last 300
    fprintf(o, ",\"side_runs_head\":[");
    long sr = nsideruns < MAXSIDERUNS ? nsideruns : MAXSIDERUNS;
    for (long i = 0; i < sr && i < 300; i++) fprintf(o, i ? ",%u" : "%u", side_runs[i]);
    fprintf(o, "],\"side_runs_tail\":[");
    long s0 = sr > 300 ? sr - 300 : 0;
    for (long i = s0; i < sr; i++) fprintf(o, i > s0 ? ",%u" : "%u", side_runs[i]);
    fprintf(o, "]");
    if (curb.size > 0) push_burst();
    fprintf(o, ",\"nburst\":%ld,\"bursts_head\":[", nburst);
    for (long i = 0; i < nburst && i < BHEAD; i++) fprintf(o, i ? ",[%d,%u,%llu]" : "[%d,%u,%llu]", bhead[i].side, bhead[i].size, (unsigned long long)bhead[i].t0);
    fprintf(o, "],\"bursts_tail\":[");
    long b0 = nburst > BRING ? nburst - BRING : 0;
    for (long i = b0; i < nburst; i++) { Burst *b = &bring[i % BRING]; fprintf(o, i > b0 ? ",[%d,%u,%llu]" : "[%d,%u,%llu]", b->side, b->size, (unsigned long long)b->t0); }
    fprintf(o, "]}\n");
    fflush(o);
  }
  return 0;
}
