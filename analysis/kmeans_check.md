# k-means cross-check of the behaviour families (s1-triage)

k-means (k=8, 20 restarts) on standardised features (growth exponent, one-sidedness, density, reversal rate, runs/width, literal fraction, block coverage, #big exponents, #exponent classes, sweep exponent, power-of-two fraction, transfer ratio, dynamics one-hots). Adjusted Rand index vs. families: **0.499** (1 = identical partitions, 0 = chance).

| k-means cluster | size | F1 | F2 | F3 | F4 | F5 | F6 | F7 | F8 | example ids |
|---|---|---|---|---|---|---|---|---|---|---|
| K0 | 128 | 0 | 0 | 2 | 0 | 4 | 1 | 121 | 0 | 21561 49413 87823 30773 144929 83770 |
| K1 | 94 | 2 | 3 | 78 | 2 | 1 | 0 | 2 | 6 | 130321 128426 22247 132322 82928 139516 |
| K2 | 57 | 0 | 0 | 0 | 2 | 21 | 2 | 29 | 3 | 19442 29687 21494 10753 25624 169745 |
| K3 | 104 | 19 | 85 | 0 | 0 | 0 | 0 | 0 | 0 | 82614 111805 168752 99408 21328 108865 |
| K4 | 90 | 0 | 4 | 8 | 1 | 2 | 1 | 50 | 24 | 55079 24506 50114 2968 69753 45336 |
| K5 | 33 | 18 | 2 | 0 | 3 | 5 | 0 | 5 | 0 | 15414 7846 164904 13743 20053 100296 |
| K6 | 63 | 0 | 5 | 1 | 0 | 12 | 45 | 0 | 0 | 67879 130302 165799 35717 91503 25358 |
| K7 | 39 | 39 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 17454 70770 68492 78977 34517 48788 |

Families that are split across many k-means clusters are behaviourally heterogeneous in these features; k-means clusters that mix families point at machines whose rule-based family may be debatable.


## Structural-only variant

**Structural features only** (first 11; no dynamics labels / transfer ratio, so this is not circular w.r.t. the family rules).

k-means (k=8, 20 restarts) on standardised features (growth exponent, one-sidedness, density, reversal rate, runs/width, literal fraction, block coverage, #big exponents, #exponent classes, sweep exponent, power-of-two fraction). Adjusted Rand index vs. families: **0.172** (1 = identical partitions, 0 = chance).

| k-means cluster | size | F1 | F2 | F3 | F4 | F5 | F6 | F7 | F8 | example ids |
|---|---|---|---|---|---|---|---|---|---|---|
| K0 | 106 | 25 | 11 | 0 | 1 | 6 | 9 | 54 | 0 | 21561 49413 82614 21328 83770 35717 |
| K1 | 85 | 4 | 26 | 1 | 0 | 1 | 12 | 41 | 0 | 29687 67879 87823 130302 165799 108865 |
| K2 | 21 | 0 | 0 | 0 | 1 | 0 | 6 | 14 | 0 | 21494 136111 23154 142609 125786 157503 |
| K3 | 56 | 1 | 15 | 0 | 0 | 21 | 4 | 9 | 6 | 111805 10753 97059 25624 77933 169745 |
| K4 | 81 | 1 | 5 | 8 | 1 | 3 | 3 | 40 | 20 | 55079 24506 50114 2968 69753 45336 |
| K5 | 38 | 19 | 3 | 0 | 3 | 7 | 1 | 5 | 0 | 15414 7846 164904 13743 20053 100296 |
| K6 | 100 | 2 | 7 | 80 | 2 | 1 | 0 | 2 | 6 | 130321 128426 22247 132322 82928 139516 |
| K7 | 121 | 26 | 32 | 0 | 0 | 6 | 14 | 42 | 1 | 19442 17454 168752 70770 99408 30773 |

Families that are split across many k-means clusters are behaviourally heterogeneous in these features; k-means clusters that mix families point at machines whose rule-based family may be debatable.
