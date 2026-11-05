# Best rigorous lower bounds per holdout and side (k = 1 statements)

Statement for an entry (machine, side, N): no closed language containing the reachable configuration named in the certificate (every certificate whose start is at or before that step) recognised with a left (right) automaton (DFA or NFA) of <= N states on that side, whatever the other side is; covers ctl-macro-v1 with k = 1 and MITM-DFA-style certificates (scanned cell part of the rest).  Re-checked: 7523 valid certificates, 0 invalid, 4730 block-size (k > 1) certificates reported separately below.

Side L: 564 machines with a bound; distribution of N: 1: 248, 2: 155, 3: 71, 4: 37, 5: 23, 6: 10, 7: 4, 8: 4, 9: 2, 10-14: 5, 15-19: 1, 20-29: 1, >=30: 3
Side R: 565 machines with a bound; distribution of N: 1: 215, 2: 194, 3: 59, 4: 38, 5: 23, 6: 13, 7: 8, 8: 3, 9: 2, 10-14: 6, 20-29: 2, >=30: 2

Machines with max(L, R) >= 10:

| id | machine | N left | N right | from |
|---|---|---|---|---|
| 31128 | `1RB0LC_0LA1RD_1LA0RE_1RE0RF_1LF---_1LB1RF` | 49 | 40 | ctl-fool-v2 |
| 82729 | `1RB1LE_1RC1RF_0RD0LB_1LD0RA_0LA0LE_0RC---` | 43 | 43 | ctl-fool-v2 |
| 133227 | `1RB0LE_0RC1RC_0RD1LA_1LD0LA_1LF1LC_---0LA` | 34 | 29 | ctl-fool-v2 |
| 43527 | `1RB---_1RC0LF_1RD1RD_1RE1RA_1LF0RC_1LC1LB` | 26 | 29 | ctl-fool-v2 |
| 173393 | `1RB0RC_1LC0RB_1LD0LD_1RA1LE_---0LF_1LB1LF` | 15 | 8 | ctl-fool-v2 |
| 40361 | `1RB1RF_1LC0RE_1RD0LC_0LB0RA_1LD1RD_1RB---` | 8 | 14 | ctl-fool-v2 |
| 151599 | `1RB1RE_1RC0LD_1LB---_1RA1LD_1RA0RF_1RE0LC` | 10 | 13 | ctl-fool-v2 |
| 72026 | `1RB0LE_0RC0RA_1RD1RB_0LA0RB_1LF---_1LD1LF` | 13 | 13 | ctl-fool-v2 |
| 27795 | `1RB1RF_1LC0RE_1LE1LD_1RE0LC_1RA1RA_1RD---` | 10 | 12 | ctl-fool-v2 |
| 12891 | `1RB0LD_0RC1RB_0RD0RA_1LE0RD_1LF---_0LA1LA` | 11 | 11 | ctl-fool-v2 |
| 100726 | `1RB0LE_1RC---_0RD0RE_1LE0RB_0LA0LF_0RC0LD` | 9 | 10 | ctl-fool-v1, ctl-fool-v2 |
| 163738 | `1RB0LD_0RC0RF_1LD0RB_1LE---_0LA0LB_0LE0RA` | 10 | 7 | ctl-fool-v2 |

## Block versions (ctl-macro-v1 with block size k; min over all k grid offsets)

k = 2, side L: 354 machines with a bound for every grid; distribution of N: 1: 216, 2: 92, 3: 26, 4: 13, 5: 5, 7: 1, 9: 1; max 9
k = 2, side R: 372 machines with a bound for every grid; distribution of N: 1: 215, 2: 107, 3: 29, 4: 11, 5: 3, 6: 4, 7: 1, 8: 2; max 8
k = 3, side L: 376 machines with a bound for every grid; distribution of N: 1: 234, 2: 98, 3: 26, 4: 10, 5: 5, 6: 1, 7: 1, 9: 1; max 9
k = 3, side R: 388 machines with a bound for every grid; distribution of N: 1: 249, 2: 88, 3: 35, 4: 7, 5: 6, 6: 1, 7: 1, 10: 1; max 10
