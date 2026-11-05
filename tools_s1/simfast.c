// s1-triage lean simulator: halting check + width at power-of-two checkpoints only.
// Usage: simfast <file of "id machine"> <log2 max steps>
// Output per machine: id machine status(0 running,1 halted,2 tape overflow) steps width lmost rmost [w@2^k ...]
// steps = number of transitions executed before reaching an undefined/halting transition (add 1 for the
// bbchallenge convention that counts the halting transition itself).
// Tape is a byte array of 2^28 cells; stops with status 2 if the head leaves it.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

#define TB 28
#define TS (1L << TB)

int main(int argc, char **argv) {
  FILE *f = fopen(argv[1], "r");
  int logmax = atoi(argv[2]);
  uint8_t *tape = malloc(TS);
  char line[256], id[64], m[128];
  while (fgets(line, sizeof line, f)) {
    if (sscanf(line, "%63s %127s", id, m) != 2) continue;
    // transition table: index st*2+r -> packed (w | d<<1 | ns<<2), ns 6 = halt
    uint8_t W[14], NS[14];
    int8_t D[14];
    for (int s = 0; s < 6; s++)
      for (int r = 0; r < 2; r++) {
        const char *p = m + s * 7 + r * 3;
        int i = s * 2 + r;
        if (p[0] == '-' || p[2] < 'A' || p[2] > 'F') { W[i] = 1; D[i] = 1; NS[i] = 6; }  // '---', 'Z', 'H' = halt
        else { W[i] = p[0] - '0'; D[i] = p[1] == 'R' ? 1 : -1; NS[i] = p[2] - 'A'; }
      }
    memset(tape, 0, TS);
    long pos = TS / 2, lo = pos, hi = pos;
    int st = 0, status = 0;
    uint64_t t = 0, cp = 1ULL << 20, maxs = 1ULL << logmax;
    printf("%s %s", id, m);
    char buf[4096]; int bl = 0; buf[0] = 0;
    while (t < maxs) {
      // run in chunks until next checkpoint without per-step checkpoint compare
      uint64_t lim = cp < maxs ? cp : maxs;
      while (t < lim) {
        int i = st * 2 + tape[pos];
        int ns = NS[i];
        if (ns == 6) { status = 1; goto done; }
        tape[pos] = W[i];
        pos += D[i];
        st = ns;
        t++;
        if (pos < lo) { lo = pos; if (lo < 1) { status = 2; goto done; } }
        else if (pos > hi) { hi = pos; if (hi > TS - 2) { status = 2; goto done; } }
      }
      bl += snprintf(buf + bl, sizeof buf - bl, " %ld", hi - lo + 1);
      cp <<= 1;
    }
  done:
    printf(" status=%d steps=%llu width=%ld lmost=%ld rmost=%ld state=%c widths:%s\n", status, (unsigned long long)t,
           hi - lo + 1, lo - TS / 2, hi - TS / 2, "ABCDEFH"[status == 1 ? 6 : st], buf);
    fflush(stdout);
  }
  return 0;
}
