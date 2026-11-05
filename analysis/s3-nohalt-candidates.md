# s3-counters: holdouts whose one-parameter macro maps show NO halting branch (hand-off list)

Method (`tools_s3/census.py`, `tools_s3/cfammap.c`): for each holdout, the one-parameter edge-event families seen
>= 3 times on its trajectory are tabulated by exact simulation from synthetic instances N = 3..120
(`N -> N'` = exponent at the next visit of the same family). Machines listed here had **no halting instance**
in any such family (LIMIT = did not return within the step cap; not a halt). In the other census classes the
families contain halting instances (overflow-type or irregular), i.e. Cryptid-like halting branches.

Caveat: NOHALT is only about one-parameter families at small N; deeper/extended states can still halt (this is the case for 17454, see below).

Why these matter: if a macro map is total and no branch can reach the halting transition, the machine does not
halt. In every case below the map is digit-recursive (base 2 or 3) or chaotic, so a proof needs an inductive
argument over digits (shift-overflow / bell-counter style, cf. busycoq `ShiftOverflow.v`), not a finite affine
invariant. Two machines with identical maps (82614, 92948) and the 17454/104936/47099 group can share a proof.

Family map samples (N:N', from `cfammap`, N=3..30):
```
== 68492 0^inf 1 0 (01)^@ 1 D> 0^inf
3:6 4:9 5:8 6:30 7:77 8:63 9:12 10:LIMIT 11:14 12:17 13:30 14:23 15:18 16:24 17:20 18:23 19:36 20:32 21:24 22:26 23:26 24:LIMIT 25:42 26:528 27:30 28:489 29:32 30:36 
== 69875 0^inf 1 0 (001)^@ C> 0^inf
3:16 4:16 5:14 6:16 7:LIMIT 8:17 9:19 10:18 11:LIMIT 12:19 13:LIMIT 14:20 15:LIMIT 16:21 17:LIMIT 18:22 19:60 20:50 21:61 22:52 23:50 24:52 25:LIMIT 26:53 27:55 28:54 29:56 30:55 
== 82614 0^inf 1 1 0^@ B> 0^inf
3:30 4:7 5:582 6:9 7:210 8:11 9:45 10:13 11:48 12:15 13:87 14:17 15:102 16:19 17:63 18:21 19:66 20:23 21:7539 22:25 23:210 24:27 25:81 26:29 27:84 28:31 29:141 30:33 
== 92948 0^inf 1 1 0^@ C> 0^inf
3:30 4:7 5:582 6:9 7:210 8:11 9:45 10:13 11:48 12:15 13:87 14:17 15:102 16:19 17:63 18:21 19:66 20:23 21:7539 22:25 23:210 24:27 25:81 26:29 27:84 28:31 29:141 30:33 
== 65352 0^inf 1^@ A> 0^inf
3:392 4:392 5:19 6:1372 7:28 8:15 9:392 10:28 11:44 12:392 13:1372 14:23 15:60 16:79 17:60 18:44 19:124 20:31 21:259 22:565 23:51 24:392 25:56 26:39 27:392 28:60 29:136 30:1372 
== 70770 0^inf (10)^@ 0 1 B> 0^inf
3:7 4:13 5:10 6:13 7:13 8:19 9:16 10:19 11:19 12:67 13:22 14:67 15:25 16:151 17:28 18:37 19:31 20:67 21:34 22:40 23:37 24:67 25:40 26:46 27:43 28:67 29:46 30:106 
== 78977 0^inf (10)^@ B> 0^inf
3:137 4:21 5:25 6:LIMIT 7:31 8:35 9:113 10:41 11:45 12:LIMIT 13:51 14:55 15:555 16:61 17:65 18:213 19:71 20:75 21:LIMIT 22:81 23:85 24:2939 25:91 26:95 27:313 28:101 29:105 30:1137 
== 12189 0^inf (110)^@ A> 0^inf
3:5 4:7 5:13 6:LIMIT 7:17 8:12 9:LIMIT 10:15 11:LIMIT 12:59 13:LIMIT 14:20 15:LIMIT 16:23 17:LIMIT 18:48 19:LIMIT 20:28 21:LIMIT 22:31 23:LIMIT 24:LIMIT 25:LIMIT 26:36 27:LIMIT 28:39 29:LIMIT 30:LIMIT 
```

Previously analysed members (details in `analysis/s3-counters-classification.md` and `notes/s3-counters.md`):
- 17454 (+104936, 47099): `1^N 0 C>` -> `1^M A>`; inner level system on prefixes 1^x (10)^y; no halt N<=200 in the family, BUT synthetic level configs with two-block prefix `1^2 0 1^2 0` and n=2 mod 3 HALT, and two-block prefixes do occur -> has a halting branch in the extended state space (Collatz-like reachability question). Demoted.
- 21328: `1^N B>`: N even -> N+3; 1 mod 4 -> (3N+17)/2; 7 mod 8 -> (9N+85)/4; 19 mod 32 -> (81N+1069)/16; ...; **every N = 3..200 returns, none halts** (deepest: N=43 -> 983989 after 2.9e11 steps, N=123 -> 136210 after 5.6e9). But synthetic intermediate configs `<C 0^a 1^3 (01)^b TAIL` with random a, b and binary tails halt in 48/300 cases, so the extended state space has halting branches; non-halting depends on which (counter, tail) combinations are reachable.
- 16925: `<E 1^N 0 1`: 2 mod 4 -> 3N/2+4; 3 mod 4 -> (3N+1)/2; 1 mod 16 -> (5N+23)/4; ...
- 45924: `1^N E>`: even N -> N+3; odd N -> ~3N/2 with deeper binary-digit dependence.
- 8002, 10442, 30875, 76238: see classification table.
