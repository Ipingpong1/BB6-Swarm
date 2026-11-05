// s1-triage macro-machine simulator with run-length tape and chain steps (block size k).
// Usage:
//   macrosim run <file "id machine"> <k> <log2 max steps>      -> per machine: status, steps, width, runs
//   macrosim check <file "id machine"> <k> <macro steps>        -> self-test against direct simulation
// Config: left stack (runs of k-bit blocks, top = nearest to head), right stack likewise, state, dir.
// dir = 1: head is at the left edge of the right stack's top block, moving right ("A>").
// dir = 0: head is at the right edge of the left stack's top block, moving left ("<A").
// A macro transition simulates the TM inside one block until the head leaves it. If the block is left in
// the same direction it was entered, in the same state, the whole run is processed at once (chain step).
// Steps are counted exactly; halting gives the exact number of transitions executed before the undefined
// transition (same convention as simfast.c).
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#define HALT 6
typedef struct { uint32_t blk; uint64_t cnt; } Run;
typedef struct { Run *r; long n, cap; } Stack;
typedef struct { uint8_t w, ns; int8_t d; } Tr;

static Tr T[12];
static int K;
// macro cache: [state][dir][block] -> packed result
typedef struct { uint32_t nb; uint8_t ns, exitdir, valid, halted; uint32_t steps; uint16_t use[12], lastoff[12]; } MRes;
static MRes *cache;
// per cache entry: how many times the macro transition was applied (chain steps count n) and the start time of
// its last application; per-transition use counts / last-use times are derived from these (tr_stats).
static uint64_t *ehits, *elast, *efirst;
static int hdef[12];   // 1 for the defined transition of a state that also holds a halting transition

static int parse(const char *s) {
  for (int st = 0; st < 6; st++)
    for (int r = 0; r < 2; r++) {
      const char *p = s + st * 7 + r * 3;
      Tr *t = &T[st * 2 + r];
      if (p[0] == '-' || p[2] < 'A' || p[2] > 'F') { t->w = 1; t->d = 1; t->ns = HALT; }
      else { t->w = p[0] - '0'; t->d = p[1] == 'R' ? 1 : -1; t->ns = p[2] - 'A'; }
    }
  for (int i = 0; i < 12; i++) hdef[i] = T[i].ns != HALT && T[i ^ 1].ns == HALT;
  return 0;
}

// bit i of block = cell i from the left
static MRes macro(int st, int dir, uint32_t blk) {
  MRes *c = &cache[((size_t)st * 2 + dir) << K | blk];
  if (c->valid) return *c;
  int pos = dir ? 0 : K - 1;
  uint32_t b = blk;
  uint32_t steps = 0;
  MRes res = {0};
  while (1) {
    int r = (b >> pos) & 1;
    Tr t = T[st * 2 + r];
    if (t.ns == HALT) { res.halted = 1; break; }
    res.use[st * 2 + r]++;
    res.lastoff[st * 2 + r] = (uint16_t)steps;
    if (t.w) b |= 1u << pos; else b &= ~(1u << pos);
    pos += t.d;
    st = t.ns;
    steps++;
    if (pos < 0) { res.exitdir = 0; break; }
    if (pos >= K) { res.exitdir = 1; break; }
    if (steps > (uint32_t)(K * 12 * 4 + 64)) { res.halted = 2; break; }  // loops inside block forever
  }
  res.nb = b; res.ns = st; res.steps = steps; res.valid = 1;
  *c = res;
  return res;
}

static void push(Stack *s, uint32_t blk, uint64_t cnt) {
  if (s->n && s->r[s->n - 1].blk == blk) { s->r[s->n - 1].cnt += cnt; return; }
  if (s->n == s->cap) { s->cap = s->cap ? s->cap * 2 : 1024; s->r = realloc(s->r, s->cap * sizeof(Run)); }
  s->r[s->n].blk = blk; s->r[s->n].cnt = cnt; s->n++;
}

typedef struct {
  Stack L, R;
  int st, dir, status;   // status 0 running, 1 halted, 2 in-block loop
  uint64_t steps, macro_steps;
  uint64_t matL, matR;   // blocks materialised from the blank region on each side
  int halt_off;          // for halts: cell offset inside the block
} Sim;

static void sim_init(Sim *S) {
  memset(S, 0, sizeof *S);
  S->dir = 1;
}

// one macro step; returns 0 if running
static int sim_step(Sim *S, uint64_t step_limit) {
  Stack *front = S->dir ? &S->R : &S->L;
  Stack *back = S->dir ? &S->L : &S->R;
  uint32_t blk;
  uint64_t avail;
  if (front->n == 0) {
    blk = 0; avail = 1;
    if (S->dir) S->matR++; else S->matL++;
  } else {
    blk = front->r[front->n - 1].blk;
    avail = front->r[front->n - 1].cnt;
  }
  MRes m = macro(S->st, S->dir, blk);
  size_t ei = ((size_t)S->st * 2 + S->dir) << K | blk;
  S->macro_steps++;
  if (!ehits[ei]) efirst[ei] = S->steps;
  if (m.halted) { ehits[ei]++; elast[ei] = S->steps; S->status = m.halted; S->steps += m.steps; return 1; }
  if (m.ns == S->st && m.exitdir == S->dir && avail > 1 && front->n) {
    // chain step over the whole run (but not past step_limit by more than one run)
    uint64_t n = avail;
    ehits[ei] += n; elast[ei] = S->steps + (n - 1) * m.steps;
    front->n--;
    push(back, m.nb, n);
    S->steps += (uint64_t)m.steps * n;
    return 0;
  }
  // single block
  ehits[ei]++; elast[ei] = S->steps;
  if (front->n) { if (--front->r[front->n - 1].cnt == 0) front->n--; }
  if (m.exitdir == S->dir) push(back, m.nb, 1);   // passed through: block now behind the head
  else push(front, m.nb, 1);                       // bounced: block stays in front, head turns
  S->st = m.ns;
  S->dir = m.exitdir;
  S->steps += m.steps;
  (void)step_limit;
  return 0;
}

// expand configuration into a cell string centred at the head boundary: returns tape string and head index
static char *expand(Sim *S, long *headpos, long *len) {
  uint64_t nl = 0, nr = 0;
  for (long i = 0; i < S->L.n; i++) nl += S->L.r[i].cnt;
  for (long i = 0; i < S->R.n; i++) nr += S->R.r[i].cnt;
  long n = (long)(nl + nr) * K;
  char *s = malloc(n + 1);
  long o = 0;
  for (long i = 0; i < S->L.n; i++)  // bottom (far left) first
    for (uint64_t c = 0; c < S->L.r[i].cnt; c++)
      for (int b = 0; b < K; b++) s[o++] = '0' + ((S->L.r[i].blk >> b) & 1);
  long boundary = o;
  for (long i = S->R.n - 1; i >= 0; i--)
    for (uint64_t c = 0; c < S->R.r[i].cnt; c++)
      for (int b = 0; b < K; b++) s[o++] = '0' + ((S->R.r[i].blk >> b) & 1);
  s[o] = 0;
  *headpos = S->dir ? boundary : boundary - 1;
  *len = n;
  return s;
}

// optional snapshot dump (auto mode): env MACROSIM_SNAP=<file>, MACROSIM_SNAP_RUNS=<max runs per side, default 400>,
// MACROSIM_SNAP_FROM=<first log2 checkpoint, default 30>; a JSON line is written at every even power of two
// 2^c >= 2^FROM up to the run limit (at the first macro step boundary at or after it; t is exact).
// Tape order: "left" = far left ... next to the head, "right" = next to the head ... far right. Each run is
// [cells, count] where cells is the k-cell block as a 0/1 string. dir=1: head on the first cell of "right",
// moving right ("A>"); dir=0: head on the last cell of "left", moving left ("<A").
static FILE *snapf;
static void fprint_stats(FILE *f, int json);
static long snap_runs = 400;
static void dump_runs(FILE *f, Run *r, long n, long from, long to, int step) {
  int first = 1;
  for (long i = from; step > 0 ? i < to : i > to; i += step) {
    char b[40];
    for (int j = 0; j < K; j++) b[j] = '0' + ((r[i].blk >> j) & 1);
    b[K] = 0;
    fprintf(f, "%s[\"%s\",%llu]", first ? "" : ",", b, (unsigned long long)r[i].cnt);
    first = 0;
  }
  (void)n;
}
static void snapshot(Sim *S, const char *id, const char *m) {
  long nl = S->L.n, nr = S->R.n;
  long el = nl > snap_runs ? nl - snap_runs : 0, er = nr > snap_runs ? nr - snap_runs : 0;
  fprintf(snapf, "{\"id\":\"%s\",\"machine\":\"%s\",\"k\":%d,\"t\":%llu,\"state\":\"%c\",\"dir\":%d,\"status\":%d,"
          "\"elided_left_runs\":%ld,\"elided_right_runs\":%ld,\"left\":[", id, m, K, (unsigned long long)S->steps,
          "ABCDEFH"[S->st > 6 ? 6 : S->st], S->dir, S->status, el, er);
  dump_runs(snapf, S->L.r, nl, el, nl, 1);               // bottom (far left) .. top (next to head)
  fprintf(snapf, "],\"right\":[");
  dump_runs(snapf, S->R.r, nr, nr - 1, er - 1, -1);      // top (next to head) .. bottom (far right)
  fprintf(snapf, "]");
  fprint_stats(snapf, 1);
  fprintf(snapf, "}\n");
  fflush(snapf);
}

// exact per-transition use counts and 1-based index of the last use (0 = never used) for the run so far
static void tr_stats(uint64_t use[12], uint64_t last[12]) {
  memset(use, 0, 12 * sizeof(uint64_t)); memset(last, 0, 12 * sizeof(uint64_t));
  size_t ne = (size_t)12 << K;
  for (size_t e = 0; e < ne; e++) {
    if (!ehits[e]) continue;
    MRes *c = &cache[e];
    for (int i = 0; i < 12; i++)
      if (c->use[i]) {
        use[i] += ehits[e] * c->use[i];
        uint64_t l = elast[e] + c->lastoff[i] + 1;
        if (l > last[i]) last[i] = l;
      }
  }
}
static void fprint_stats(FILE *f, int json) {
  uint64_t use[12], last[12];
  tr_stats(use, last);
  fprintf(f, json ? ",\"use\":[" : " use=");
  for (int i = 0; i < 12; i++) fprintf(f, "%s%llu", i ? "," : "", (unsigned long long)use[i]);
  fprintf(f, json ? "],\"last\":[" : " last=");
  for (int i = 0; i < 12; i++) fprintf(f, "%s%llu", i ? "," : "", (unsigned long long)last[i]);
  if (json) {
    // block-level contexts of entries into a state holding a halting transition: macro transitions (entry state,
    // entry side, k-cell block) whose simulation uses that state's defined transition
    fprintf(f, "],\"hctx\":[");
    int first = 1;
    size_t ne = (size_t)12 << K;
    for (size_t e = 0; e < ne; e++) {
      if (!ehits[e]) continue;
      MRes *c = &cache[e];
      int u = 0;
      for (int i = 0; i < 12; i++) if (hdef[i] && c->use[i]) u += c->use[i];
      if (!u) continue;
      int st = (int)(e >> K) / 2, dir = (int)(e >> K) % 2;
      uint32_t blk = (uint32_t)(e & (((size_t)1 << K) - 1));
      char b[40];
      for (int j = 0; j < K; j++) b[j] = '0' + ((blk >> j) & 1);
      b[K] = 0;
      fprintf(f, "%s[\"%c\",%d,\"%s\",%d,%llu,%llu,%llu]", first ? "" : ",", "ABCDEF"[st], dir, b, u,
              (unsigned long long)ehits[e], (unsigned long long)efirst[e], (unsigned long long)elast[e]);
      first = 0;
    }
    fprintf(f, "]");
  }
}

// optional phase-event trace (auto mode): env MACROSIM_PHASE=<file>, MACROSIM_PHASE_FROM=<log2 first step, default 22>,
// MACROSIM_PHASE_MAXEV=<max events, default 20000>, MACROSIM_PHASE_MAXMB=<output budget per machine, default 64>. Same JSON as tools_s1/trace.c with TRACE_SHAPECHANGE=1:
// {"id","machine","anchor":-1,"k":K,"events":[[t,side,state,head_off,"tokens"],...],"steps":N}. An event is a macro-step
// boundary at which the head is at the edge of the materialised tape (front stack empty) on side -1/+1, having been
// >= 4 cells away from that edge since the last event on that side; it is emitted only if its shape (side, state,
// runs with counts >= 4 replaced by n) is not among the last 4 shapes emitted on that side. Tokens are the k-cell
// blocks as 0/1 strings with run counts ("011011^5"), adjacent equal blocks merged. Events with > 20000 runs skipped.
static FILE *phasef;
#define PRING 4
typedef struct {
  int away[2], ringst[2][PRING], ringpos[2];
  char *ring[2][PRING];
  long nev, maxev;
  int compact;                  // MACROSIM_PHASE_COMPACT=1: W, run count and the 3 largest runs instead of the tape
  uint64_t bytes, maxbytes;     // output budget per machine (MACROSIM_PHASE_MAXMB, default 64 MB)
  uint64_t from;
  char *buf, *shp;
  size_t cap;
} Phase;
static void tok_append(char **o, uint32_t blk, uint64_t cnt, int abstract) {
  for (int j = 0; j < K; j++) *(*o)++ = '0' + ((blk >> j) & 1);
  if (abstract && cnt >= 4) *o += sprintf(*o, "^n ");
  else *o += sprintf(*o, "^%llu ", (unsigned long long)cnt);
}
static void phase_event(Sim *S, Phase *P) {
  int a = S->dir ? 1 : 0;           // side index: 1 = right edge, 0 = left edge
  Stack *front = S->dir ? &S->R : &S->L;
  // away-from-edge bookkeeping for both sides
  for (int sd = 0; sd < 2; sd++) {
    Stack *f = sd ? &S->R : &S->L;
    uint64_t cells = 0;
    for (long i = 0; i < f->n && cells < 4; i++) cells += f->r[i].cnt * (uint64_t)K;
    if (cells >= 4) P->away[sd] = 1;
  }
  if (front->n != 0 || !P->away[a] || S->steps < P->from || P->nev >= P->maxev || P->bytes >= P->maxbytes) return;
  P->away[a] = 0;
  long nr = S->L.n + S->R.n;
  if (nr > (P->compact ? 2000000 : 20000)) return;
  size_t need = (size_t)nr * (K + 24) + 64;
  if (need > P->cap) { P->cap = need * 2; P->buf = realloc(P->buf, P->cap); P->shp = realloc(P->shp, P->cap); }
  // merged run list, far left .. far right
  char *o = P->buf, *q = P->shp;
  uint32_t pb = 0; uint64_t pc = 0; int have = 0;
  for (long i = 0; i < nr; i++) {
    Run r = i < S->L.n ? S->L.r[i] : S->R.r[S->R.n - 1 - (i - S->L.n)];
    if (have && r.blk == pb) { pc += r.cnt; continue; }
    if (have) { tok_append(&o, pb, pc, 0); tok_append(&q, pb, pc, 1); }
    pb = r.blk; pc = r.cnt; have = 1;
  }
  if (have) { tok_append(&o, pb, pc, 0); tok_append(&q, pb, pc, 1); }
  if (o > P->buf) o--;
  *o = 0;
  *q = 0;
  for (int i = 0; i < PRING; i++)
    if (P->ringst[a][i] == S->st && P->ring[a][i] && strcmp(P->ring[a][i], P->shp) == 0) return;
  free(P->ring[a][P->ringpos[a]]);
  P->ring[a][P->ringpos[a]] = strdup(P->shp);
  P->ringst[a][P->ringpos[a]] = S->st;
  P->ringpos[a] = (P->ringpos[a] + 1) % PRING;
  uint64_t nl = 0;
  for (long i = 0; i < S->L.n; i++) nl += S->L.r[i].cnt;
  long head_off = (long)nl * K - (S->dir ? 0 : 1);
  if (P->compact) {
    // MACROSIM_PHASE_COMPACT=1: [steps, side, state, W cells, merged runs, "3 largest merged runs blk^cnt@index"]
    uint64_t W = 0, tc[3] = {0, 0, 0}, pc2 = 0;
    uint32_t tb[3] = {0, 0, 0}, pb2 = 0;
    long ti[3] = {-1, -1, -1}, nm = 0;
    int hv = 0;
    for (long i = 0; i <= nr; i++) {
      Run r = {0, 0};
      if (i < nr) { r = i < S->L.n ? S->L.r[i] : S->R.r[S->R.n - 1 - (i - S->L.n)]; W += r.cnt * (uint64_t)K; }
      if (i < nr && hv && r.blk == pb2) { pc2 += r.cnt; continue; }
      if (hv) {
        for (int j = 0; j < 3; j++) if (pc2 > tc[j]) {
          for (int m = 2; m > j; m--) { tc[m] = tc[m - 1]; tb[m] = tb[m - 1]; ti[m] = ti[m - 1]; }
          tc[j] = pc2; tb[j] = pb2; ti[j] = nm; break;
        }
        nm++;
      }
      if (i < nr) { pb2 = r.blk; pc2 = r.cnt; hv = 1; }
    }
    char cb[3 * 64 + 96], *c = cb;
    for (int j = 0; j < 3 && ti[j] >= 0; j++) {
      for (int b = 0; b < K; b++) *c++ = '0' + ((tb[j] >> b) & 1);
      c += sprintf(c, "^%llu@%ld ", (unsigned long long)tc[j], ti[j]);
    }
    if (c > cb) c--;
    *c = 0;
    P->bytes += (uint64_t)(c - cb) + 48;
    fprintf(phasef, "%s[%llu,%d,%d,%llu,%ld,\"%s\"]", P->nev ? "," : "", (unsigned long long)S->steps, S->dir ? 1 : -1, S->st,
            (unsigned long long)W, nm, cb);
    P->nev++;
    return;
  }
  P->bytes += (uint64_t)(o - P->buf) + 40;
  fprintf(phasef, "%s[%llu,%d,%d,%ld,\"%s\"]", P->nev ? "," : "", (unsigned long long)S->steps, S->dir ? 1 : -1, S->st, head_off, P->buf);
  P->nev++;
}

static void reset_cache(void) {
  size_t ne = (size_t)12 << K;
  memset(cache, 0, sizeof(MRes) * ne);
  memset(ehits, 0, sizeof(uint64_t) * ne);
  memset(elast, 0, sizeof(uint64_t) * ne);
  memset(efirst, 0, sizeof(uint64_t) * ne);
}

static void read_machines(const char *fn, char ids[][64], char ms[][128], int *nm) {
  FILE *f = fopen(fn, "r");
  char line[256];
  *nm = 0;
  while (fgets(line, sizeof line, f) && *nm < 1000)
    if (sscanf(line, "%63s %127s", ids[*nm], ms[*nm]) == 2) (*nm)++;
  fclose(f);
}

static char ids[1000][64], ms[1000][128];

int main(int argc, char **argv) {
  if (argc < 5) { fprintf(stderr, "usage: macrosim run|check file k N\n"); return 1; }
  int nm;
  read_machines(argv[2], ids, ms, &nm);
  int autok = strcmp(argv[1], "auto") == 0;
  K = autok ? 12 : atoi(argv[3]);
  cache = malloc(sizeof(MRes) * 12 * ((size_t)1 << 12));
  ehits = malloc(sizeof(uint64_t) * 12 * ((size_t)1 << 12));
  elast = malloc(sizeof(uint64_t) * 12 * ((size_t)1 << 12));
  efirst = malloc(sizeof(uint64_t) * 12 * ((size_t)1 << 12));
  int check = strcmp(argv[1], "check") == 0;
  if (autok) {
    // usage: macrosim auto file <log2 probe steps> <log2 max steps>
    int ks[] = {1, 2, 3, 4, 5, 6, 8, 10, 12};
    int snap_from = 30;
    if (getenv("MACROSIM_PHASE")) phasef = fopen(getenv("MACROSIM_PHASE"), "w");   // do not combine with MACROSIM_SNAP
    if (getenv("MACROSIM_SNAP")) {
      snapf = fopen(getenv("MACROSIM_SNAP"), "w");
      if (getenv("MACROSIM_SNAP_RUNS")) snap_runs = atol(getenv("MACROSIM_SNAP_RUNS"));
      if (getenv("MACROSIM_SNAP_FROM")) snap_from = atoi(getenv("MACROSIM_SNAP_FROM"));
    }
    uint64_t probe = 1ULL << atoi(argv[3]), lim = 1ULL << atoi(argv[4]);
    for (int mi = 0; mi < nm; mi++) {
      parse(ms[mi]);
      int bestk = 1; uint64_t bestm = ~0ULL;
      for (unsigned q = 0; q < sizeof ks / sizeof ks[0]; q++) {
        K = ks[q];
        reset_cache();
        Sim S; sim_init(&S);
        while (S.steps < probe && !sim_step(&S, probe)) {}
        uint64_t score = S.status ? 0 : S.macro_steps;
        if (score < bestm) { bestm = score; bestk = K; }
        free(S.L.r); free(S.R.r);
        if (S.status) break;
      }
      K = bestk;
      if (getenv("MACROSIM_K")) K = atoi(getenv("MACROSIM_K"));   // force the block size (e.g. 1 for cell-exact phase totals)
      reset_cache();
      Sim S; sim_init(&S);
      if (snapf) {
        int c = snap_from;
        while (c <= atoi(argv[4]) && !S.status) {
          uint64_t cp = 1ULL << c;
          while (S.steps < cp && !sim_step(&S, cp)) {}
          snapshot(&S, ids[mi], ms[mi]);
          c += 2;
        }
      }
      if (phasef) {
        Phase P; memset(&P, 0, sizeof P);
        for (int a = 0; a < 2; a++) for (int i = 0; i < PRING; i++) P.ringst[a][i] = -1;
        P.from = 1ULL << (getenv("MACROSIM_PHASE_FROM") ? atoi(getenv("MACROSIM_PHASE_FROM")) : 22);
        P.maxev = getenv("MACROSIM_PHASE_MAXEV") ? atol(getenv("MACROSIM_PHASE_MAXEV")) : 20000;
        P.maxbytes = (uint64_t)(getenv("MACROSIM_PHASE_MAXMB") ? atol(getenv("MACROSIM_PHASE_MAXMB")) : 64) << 20;
        P.compact = getenv("MACROSIM_PHASE_COMPACT") && atoi(getenv("MACROSIM_PHASE_COMPACT"));
        fprintf(phasef, "{\"id\":\"%s\",\"machine\":\"%s\",\"anchor\":-1,\"k\":%d,\"events\":[", ids[mi], ms[mi], K);
        while (S.steps < lim && !sim_step(&S, lim)) phase_event(&S, &P);
        fprintf(phasef, "],\"steps\":%llu}\n", (unsigned long long)S.steps);
        fflush(phasef);
        for (int a = 0; a < 2; a++) for (int i = 0; i < PRING; i++) free(P.ring[a][i]);
        free(P.buf); free(P.shp);
      }
      while (S.steps < lim && !sim_step(&S, lim)) {}
      printf("%s %s k=%d status=%d steps=%llu macro_steps=%llu width_cells=%llu lmat=%llu rmat=%llu runs=%ld", ids[mi], ms[mi], K,
             S.status, (unsigned long long)S.steps, (unsigned long long)S.macro_steps,
             (unsigned long long)((S.matL + S.matR) * K), (unsigned long long)S.matL * K, (unsigned long long)S.matR * K, S.L.n + S.R.n);
      if (getenv("MACROSIM_STATS")) { fflush(stdout); fprint_stats(stdout, 0); }
      printf("\n");
      free(S.L.r); free(S.R.r);
      fflush(stdout);
    }
    return 0;
  }
  for (int mi = 0; mi < nm; mi++) {
    parse(ms[mi]);
    reset_cache();
    Sim S;
    sim_init(&S);
    if (!check) {
      uint64_t lim = 1ULL << atoi(argv[4]);
      while (S.steps < lim && !sim_step(&S, lim)) {}
      printf("%s %s k=%d status=%d steps=%llu macro_steps=%llu width_cells=%llu runs=%ld\n", ids[mi], ms[mi], K, S.status,
             (unsigned long long)S.steps, (unsigned long long)S.macro_steps,
             (unsigned long long)((S.matL + S.matR) * K), S.L.n + S.R.n);
    } else {
      uint64_t nmac = strtoull(argv[4], 0, 10);
      while (S.macro_steps < nmac && !sim_step(&S, ~0ULL)) {}
      // direct simulation for exactly S.steps steps
      long TS = 1L << 24;
      uint8_t *tape = calloc(TS, 1);
      long pos = TS / 2;
      int st = 0, halted = 0;
      uint64_t t = 0;
      while (t < S.steps) {
        Tr tr = T[st * 2 + tape[pos]];
        if (tr.ns == HALT) { halted = 1; break; }
        tape[pos] = tr.w; pos += tr.d; st = tr.ns; t++;
        if (pos < 1 || pos > TS - 2) { halted = 3; break; }
      }
      int ok = 1;
      if (S.status == 0) {
        long hp, len;
        char *s = expand(&S, &hp, &len);
        // align: macro tape cell 0 corresponds to direct cell (TS/2 - matL*K)
        long base = TS / 2 - (long)S.matL * K;
        for (long i = 0; i < len; i++) if (tape[base + i] != s[i] - '0') { ok = 0; break; }
        // cells outside the macro region must be 0 on the direct tape
        for (long i = base - 64; i < base && ok; i++) if (i >= 0 && tape[i]) ok = 0;
        for (long i = base + len; i < base + len + 64 && ok; i++) if (i < TS && tape[i]) ok = 0;
        if (base + hp != pos) ok = 0;
        if (st != S.st) ok = 0;
        free(s);
      } else if (S.status == 1) {
        // macro halted: direct sim must have run exactly S.steps transitions and the next one is undefined
        if (!halted && t == S.steps && T[st * 2 + tape[pos]].ns == HALT) halted = 1;
        if (!(halted == 1 && t == S.steps)) ok = 0;
      }
      printf("%s k=%d macro_steps=%llu steps=%llu status=%d %s\n", ids[mi], K, (unsigned long long)S.macro_steps,
             (unsigned long long)S.steps, S.status, ok ? "OK" : "MISMATCH");
      free(tape);
    }
    free(S.L.r); free(S.R.r);
    fflush(stdout);
  }
  return 0;
}
