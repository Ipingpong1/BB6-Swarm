// Fast direct simulator for 2-symbol TMs (s6/s7 sessions).
// Usage: fastsim halt LIMIT < machines   -> prints "<machine> <halt_step|-1> <cells visited>"
//   halt_step counts the final (undefined) transition as a step (standard convention).
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

typedef struct { int w[8][2], mv[8][2], nx[8][2], def[8][2]; int n; } TM;

static int parse(const char *s, TM *tm) {
    int n = 0; const char *p = s;
    while (*p && *p != '\n' && *p != ' ') {
        for (int b = 0; b < 2; b++) {
            if (p[0] == '-' || p[2] == '-' || p[2] == 'Z' || p[2] == 'H') { tm->def[n][b] = 0; }
            else {
                tm->def[n][b] = 1; tm->w[n][b] = p[0] - '0';
                tm->mv[n][b] = (p[1] == 'R') ? 1 : -1; tm->nx[n][b] = p[2] - 'A';
            }
            p += 3;
        }
        n++;
        if (*p == '_') p++;
    }
    tm->n = n;
    for (int s = 0; s < n; s++) for (int b = 0; b < 2; b++)
        if (tm->def[s][b] && (tm->nx[s][b] < 0 || tm->nx[s][b] >= n)) tm->def[s][b] = 0;
    return n;
}

static long long run_halt(TM *tm, long long limit, long long *width) {
    size_t cap = 1 << 16; uint8_t *tape = calloc(cap, 1); long long off = cap / 2;
    long long pos = 0, lo = 0, hi = 0; int st = 0;
    for (long long t = 0; t < limit; t++) {
        long long i = pos + off;
        if (i < 0 || i >= (long long)cap) {
            size_t nc = cap * 2; uint8_t *nt = calloc(nc, 1);
            memcpy(nt + cap / 2, tape, cap); free(tape); tape = nt; off += cap / 2; cap = nc; i = pos + off;
        }
        int b = tape[i];
        if (!tm->def[st][b]) { free(tape); *width = hi - lo + 1; return t + 1; }
        tape[i] = tm->w[st][b]; pos += tm->mv[st][b]; st = tm->nx[st][b];
        if (pos < lo) lo = pos; if (pos > hi) hi = pos;
    }
    free(tape); *width = hi - lo + 1; return -1;
}

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: fastsim halt LIMIT < machines\n"); return 1; }
    long long limit = atoll(argv[2]);
    char line[512];
    while (fgets(line, sizeof line, stdin)) {
        char *m = line; while (*m == ' ') m++;
        // allow "<id> <machine>" lines: take last token
        char *sp = strrchr(m, ' '); if (sp && sp[1] && sp[1] != '\n') m = sp + 1;
        m[strcspn(m, "\r\n")] = 0; if (!*m) continue;
        TM tm; memset(&tm, 0, sizeof tm); parse(m, &tm);
        long long w; long long h = run_halt(&tm, limit, &w);
        printf("%s %lld %lld\n", m, h, w);
    }
    return 0;
}
