# s1-triage notes

## TL;DR for other sessions (updated 23:05)
- Start with `analysis/clusters.md` -> "Triage recommendations"; per-machine data in `analysis/clusters.json`
  and `analysis/machines.tsv` (grep by id). Usage guide: `analysis/README.md`.
- 8 behaviour families (58 clusters): cryptid like 84, exponential counter 93, log counter 89, drifting engine 8, cubic multicounter 45, bouncer like 49, list of counters 207, irregular sweeper 33 (12:50: 26 genuine unary lists moved F8 -> F7; 16:10-19:30: 175628, 132224, 34042, 147335, 55861, 89641 F2 -> F1).
- Known Cryptids on the list: 9785 Antihydra, 24009 (mxdys), 166535 (racheline). The automatic
  sweep-level transfer-ratio detector recovers all three (3/2, 3/2, 4/3) and flags ~60 more machines
  as Collatz-like (non-integer ratio), split by resemblance (antihydra-like / countdown-with-refills /
  probviously-halting-like); skip those unless you have a new idea. 166535 = Lucy's Moonlight.
- 42 machines enter their halting state <= 20 times (2^29 steps), always in one local context
  ("rare near-halt"); the halting question reduces to whether that state is ever entered elsewhere.
  **Checked to 2^36 (12:40) by direct simulation of every entry:** all 42 still have a single context
  within 5 cells of the head (35 also within 6; 7 have a second variant differing only in the 6th
  cell). Entry counts and last-entry times match the macro simulator for all 42.
  `analysis/rare_contexts_2e36.jsonl`. Evidence for a context invariant, not a proof.
- **Same-table groups (exact, 11:00):** 335 holdouts share their full transition table (incl. halting
  transitions) with another holdout, up to renaming/mirror — they differ only in the start state. The 608
  holdouts are only **403 distinct tables** (130 groups; `analysis/same_table_groups.json`). A
  start-independent invariant for a table settles all its members.
- 39 holdouts are three 5-state cores (core groups around 65180, 9129, 13768) + a rarely used state
  holding the halting transition, entered only 1-7 times in 2^29 steps and always in one local context.
  **Correction (11:00):** the entries do not stop — 9129 enters F at t=40,900, 612,167 and again at
  t=47,427,372,048 (exact count from the 2^36 macro run; nothing between 2^20 and 2^33); 13768 at
  49,236, 1.87e7, 1.89e7, 1.874e10, 1.875e10. 33 of the 42 single-context rare near-halt machines gain
  entries between 2^29 and 2^36. Entries come at rapidly growing intervals: Cryptid-like structure.
- **F2 caveat (10:10):** the integer sweep ratio is not enough. Phase-level check (shape-change traces to
  2^32) of all 113 former F2 machines: 14 are Collatz-like at the phase level (stage totals x3/2 or x4/3,
  stable to < 0.3%; e.g. 65944: 3140 -> 4715 -> 7076 -> ... -> 80720) and moved to F1 (cluster
  `phase-x3/2`); 37 phase-irregular (unverified, e.g. 25239, 279). **Corrected 13:35:** only 8 F2
  machines are phase-clean (an integer x2/x4 rule on a coordinate: 15252 x0' = 2 x0 + 14, 16113, 16609,
  37988, 49956, 59536, 107208, 139315); the earlier "24 phase-clean" included 16 additive labels that
  were the net gain of one running countdown, not stage growth (see the 13:22-13:35 log entry).
- **Collatz-like candidates found by the macro simulator (16:10):** 175628 (was F2): exact k=2 stage map to
  2^48, x' = (3x + c)/2 with c set by x mod 2 and the leading auxiliary counter (table in
  `analysis/deep_dives.md`; `analysis/stage_maps/175628_k2.tsv`) -> F1. 18397 (F7): stage totals x4/3 over 14
  plateaus to 2^40 at its natural 12-cell block (flagged, not moved; its same-table sibling 176216 is being
  checked). Not in our known-Cryptid list; may be known elsewhere. Macro phase verdicts for the other 380
  phase-unknown machines are in `analysis/phase_macro.jsonl` but are block-quantised and NOT used.
- **Shape-key-free stage scan of all 608 to 2^36 (19:10):** `analysis/stage_scan.jsonl` (stage = plateau of
  the largest run, so changing side structures do not hide a regular counter). Found T083 (132224, 34042:
  x4/3 over 29 stages to 2^46) and 147335 / 55861 (x4/3, 21 stages to 2^40; caveat: that counter is 17% of
  an otherwise irregular tape; the two have practically identical stage values although their tables
  differ). All four moved F2 -> F1. 8 more F1 originals get x3/2 support.
- **x5/4 group in F7 (21:45), new cluster C41 `F7|SQRT|1side|phase-x5/4` (17 machines):** the period-3 run at
  the left tape end (content alternating 011 / 001 classes) grows x5/4 per stage, 28-31 stages to 2^40 for 7
  representatives (42170, 66704, 127983, 139727, 155900, 164391, 181655; last ratios within 0.5% of 1.25), stage
  times x(5/4)^2. 5 more share their stage values with a representative (72859 = 66704, 178401 = 139727;
  95765, 117546, 133909 ~ 42170; 22:14: + 50436, 67137, 123915, 160345 to 2^40; 23:00: + 123029). Counter = 25-38%
  of the tape;  stays F7 (weak sweep rule), flagged Collatz-like.
  Also 89641 (x5/2, exact k=2 map, 7 stages) -> F1. Leads, not merged: 4905 / 99408 / 79385 / 53489 switch
  between x3/2 and ~x7/4 (or x5/4) per stage (deep_dives.md). Cheap flag: tag `non-integer-cell-ratio`
  (integer block ratio, non-integer cell ratio; 14/34 of such F2 machines turned out Collatz-like vs 1/74).
- **Phase level for all 608 (13:20):** confirms 11 of the 64 original F1 labels (13 after the 14:31 macro
  runs: + 38519, 66128; incl. Antihydra and 24009, but NOT 166535: one of three known Cryptids reads "irregular"). (A claimed contradiction for
  149506 was an artefact, corrected 13:30: its "additive(+8)" was one countdown's net gain per step.)
  See clusters.md "F1 labels with independent doubt signals" before skipping an F1 machine.
- **Label noise (12:45):** same-table siblings in the same late regime disagree on family in 38 of 266
  pairs (~14%); 50 machines have several sweep steps with different ratios (tag `multi-rule-sweeps`). See
  clusters.md "Label reliability checks" before trusting a single family label.
- Good proof targets: F2 `phase-clean` (the 8 above; integer-ratio transfer => exponential counters), F3 `doubling-records`
  (clean exponential counters), F6 (bouncer-like). Certificates could be rule sets for sligocki's
  validator (see "Certificate route" below).
- No machine halted in any run: all 608 to 2^36 = 6.9e10 steps (validated macro simulator, run twice
  with identical results), plus 155226 to 2^35 and 147121 to 2^36 (direct simulation).
- No HALT/NONHALT claims from this session (triage only); `tools/tm.py` is absent from the repo.


Session: s1-triage. Branch: `swarm/s1-triage`. Job: behavioural triage + clustering of all 608 holdouts.

## Environment observations (2026-11-05)
- `tools/tm.py` is **not present** in the repo (neither on master nor this branch). PROBLEM.md refers to it
  for `soundset`/`soundcheck`; that smoke test is therefore unavailable to this session for now.
- The holdout list is committed as `holdout.txt` (608 lines, format `<id> <machine>`), not
  `BB6_holdouts_608.txt` as PROBLEM.md says. I treat `holdout.txt` as the holdout list and never edit it.
  The first column looks like a bbchallenge-style index (e.g. Antihydra appears as `9785`).
- Antihydra (`1RB1RA_0LC1LE_1LD1LC_1LA0LB_1LF1RE_---0RA`) is in the list (line 36, id 9785). Known Cryptid.
- Network: wiki.bbchallenge.org and bbchallenge.org blocked (403 at proxy); raw.githubusercontent.com reachable.
- 608 machines, 610 `---` entries => 2 machines have two undefined transitions.

## Log

### 04:35–04:50 — v1 triage pipeline
- Wrote `tools_s1/sim.c` (direct C simulator, ~130M steps/s/core with feature tracking) and
  `tools_s1/analyze.py`, `tools_s1/report.py` (features + rule-based clustering).
- Ran all 608 holdouts for 2^28 = 268,435,456 steps (4 cores, ~5 min). **No machine halted, no machine
  overflowed a 64M-cell tape.** (So no direct HALT claim within 2^28 steps; expected.)
- Growth-exponent histogram (alpha = d log width / d log t): big peak at 0.5 (sqrt / one sweep per
  new cell), a secondary peak at ~0.33 (cubic time), ~70 machines with log-like growth
  (width 100–460 after 2^28 steps), and a handful super-sqrt (0.6–1.0).
- ~60% of the machines grow (almost) only on one side.
- Clusters: 29 rule-based clusters `growth|side|structure`, see `analysis/clusters.md`.
  The two dominant clusters are one-sided sqrt-growth machines whose tapes are (a) 2–4 long blocks
  with unrelated exponents (150 machines, C02: "few counters") and (b) >4 such blocks (151, C01).
- Known Cryptids found (exact match after canonicalisation, sources in sligocki/busy-beaver
  `rust/src/validator.rs`, cloned from GitHub): Antihydra (9785), mxdys "probviously halting"
  Cryptid (24009), racheline "probviously halting" Cryptid (166535). **All three fall in C02**, which
  supports using C02 as the "Antihydra-like / Collatz-like candidate" cluster. 111805 appears as an
  example in sligocki's `Tape_Pattern_Sim.py` (status unknown).
- Behavioural duplicates: 8 pairs with identical width trajectory + identical final tape hash
  (e.g. 23933/85227 differ only in E1; 53104/114206 differ only in F1 — that transition is probably
  never or rarely used in a way that matters). One proof might cover both members.
- Caveat: wiki.bbchallenge.org unreachable, so the Cryptid list is only what is in sligocki's repo;
  other Cryptids may be on the holdout list unflagged.
- No results/claims from this session so far (triage only).

### 04:47–04:55 — sweep-level dynamics (Collatz-likeness detector)
- `tools_s1/trace.c`: re-simulates and emits a macro-compressed tape snapshot every time the head touches
  the leftmost/rightmost visited cell after having been >=4 cells away ("sweep-end events").
- `tools_s1/trace_analyze.py`: compares consecutive events with the same shape (token sequence with
  exponents >=4 abstracted) and finds the dominant exponent delta vector. A delta with a shrinking and
  a growing block is a *transfer rule*; ratio = growth/shrink in exponent units.
- Validation on the known Cryptids: Antihydra 9785 delta (0,-2,+3) ratio **3/2**; mxdys 24009
  delta (+6,-4,0) ratio **3/2**; racheline 166535 delta (-3,+4) ratio **4/3**. All three are detected as
  non-integer transfers => "Collatz-like". 3292 (`1^3 (011)^a 1^b ...`, delta (-2,+9)) also comes out
  non-integer (9/2) => new Collatz-like candidate (not in the sligocki list).
- Non-integer transfer ratio => each macro step needs a case split on a residue => Collatz-like. Integer
  ratio >=2 => multiplicative counter. Ratio 1 => conservative transfer (shift-like).
- Deep run (2^31) for the 110 slow/fast-growth machines: log-growth machines split into clean log
  (constant +2..+5 cells per doubling of t, e.g. 9074, 14216, 49767, 70169) and bursty log (occasional
  big jumps, e.g. 5088 +150 cells in one doubling, 15053 +128). 1125 and 7846 become near-linear at 2^31.
- Second-level compression (`[tokens]^k`) exposes nested structure, e.g. 41677
  `([0 1^15])^103 ... ([0 1^63])^32 ... ([0 1^255])^7 ... 1^1023 0 1^1023`, 82729 `([1^2 0 1^5 (011)^5 1])^255`.
  New feature `pow2_frac` (fraction of counts >=15 equal to 2^k-1, 2^k, 2^k+1): 38 machines >= 0.5.

### 04:55–05:05 — macro-step fits, block rotation classes, recommendations
- `tools_s1/macro_fit.py`: macro configuration = exponent vector at the start of each maximal run of the
  dominant transfer rule; fits x' = a*x_dom + b*x + c per residue class of x_dom mod q (q from the
  transfer ratio, else 2,3,4,6), small rational coefficients, reports exactness.
  Validation (trace from step 2^10, 40000 sweep events):
  - Antihydra 9785: x1 even: x1' = 3/2 x1 + 3, x0' = x0 - 1; x1 odd: x0' = x0 + 2 (exact on all observed
    steps) -> the well-known Antihydra random walk.
  - mxdys 24009: x1 ≡ 0 (4): x1' = 3/2 x1 + 6, x2' = x2 - 1; x1 ≡ 2 (4): x1' = 3/2 x1 + 7, x2' = x2 - 2
    -> x2 strictly decreasing: consistent with its 'probviously halting' label.
  - racheline 166535: growth x8/3 with a decreasing side counter in two of three residue classes.
- Block rotation classes (e.g. 100/010/001 = phases of one cyclic word): dominant classes over all 608:
  `01` 189, `1` (unary) 154, `0001` 49, `011` 34, `0` 28, `0111` 20, `011111` 19. 100 machines show 3+
  phases of the same word (shifted copies => counters stored at different phases).
- Trace labels over 608 (first pass, 2000 sweep events after 2^22): ~45% irregular at sweep level,
  ~66 strong integer-ratio transfers (x2, x3, x4 ... => exponential counters), ~35 strong non-integer
  transfers (Collatz-like; 3/2 most common, also 4/3, 2/3, 5/4, 9/2, 7/2, 5/2), ~10 1:1 transfers.
- `clusters.md` now has an automatic "Triage recommendations" section.

### Certificate route worth knowing (for other sessions)
- sligocki/busy-beaver `rust/src/validator.rs` (clone https://github.com/sligocki/busy-beaver, `cargo`
  1.97 is installed here) validates *rule sets*: symbolic configurations like `0^inf 1^a 10^b C> 1^c 0^inf`,
  rules proved by TM steps / earlier rules / induction, including "Infinite" rules (proof that the TM never
  halts from the blank tape, e.g. around lines 453, 528, 2266, 2330 of validator.rs). A rule set is a
  mechanically checkable certificate in the PROBLEM.md sense (checker = the validator, independent of the
  decider that found the rules). The F2 (exponential counter) and F6 (bouncer-like) families, and any
  machine whose fitted macro map is exact with non-decreasing side counters, are the natural targets.

### 05:05–05:20 — families, coarse dynamics, siblings
- Families (F1..F8) assigned from the *exact-shape* sweep rule first (Collatz-like -> F1, integer
  ratio -> F2), then growth/structure. Clusters = `family|growth|side|structure`, merged when < 4.
- Coarse sweep rule (blocks up to rotation, glue folded into segments, exact cell deltas) for machines
  where the exact-shape analysis finds nothing (phase-rotating blocks like `(0001)^a -> (0010)^a`
  defeat exact shapes, e.g. 9129). Coarse results are noisier (the rotation class of a shrinking segment
  can flip between e.g. `1` and `01`), so they only split clusters inside F7/F8 and non-integer coarse
  ratios carry a `?`. Not used for family assignment or Cryptid flags.
- Siblings: canonical tables differing in <= 2 of 12 transitions. 335 sibling edges, 312 of them inside
  one family (independent consistency check of the behavioural families). Three big F7 sibling groups
  of 15, 14, 14 machines (S01 around 65180/12989, S02 around 9129, S03 around 13768): one technique may
  settle each group.

### 05:25–05:36 — robustness + macro fits v2 + long runs
- Robustness of Collatz-like labels: re-traced all 58 F1 machines starting at step 2^26 (instead of 2^22).
  52/58 give the identical transfer ratio; 6 are unstable (70770, 122390, 145349, 149506, 152765, 158007)
  and are now marked as uncertain (`analysis/collatz_robustness.json`).
- `macro_fit.py` now also tries a full affine map per residue class. Antihydra 9785 odd case comes out as
  x1' = 3/2 x1 + x2 - 1/2 with x2 = 4 constant, i.e. (3 x1 + 7)/2; even case 3/2 x1 + 3; x0 -1 / +2.
- 155226 (`1RB0LD_1RC1RA_1LD0RB_1LE1LA_1RF0RC_---1RE`) has an exact macro map on all 17 observed
  macro steps: (x0, x1, x2) -> (x0 - 1, (3 x1 + x2 - 1)/2 or (3 x1 + x2)/2 by parity, 5 or 7). x0 is a
  *deterministic* countdown (21 -> 4 by step 5.4e8), x1 grows x1.5. This is the same structure as the
  'probviously halting' Cryptids but with a deterministic counter, so its fate when x0 hits 0 should be
  reachable by direct simulation (~1e10-1e11 steps). Running sim to 2^35 now.
- 12189 and 92633 had a side counter decreasing every macro step, but were traced past the estimated
  exhaustion time (4.3e9 / 1.6e9 steps) without halting -> exhaustion leads into another regime.
- 16609, 37988, 59536, 139315 have *identical* macro-configuration sequences (behavioural duplicates).

### 05:36–05:45 — rare-transition anchors, long runs
- Cubic-time (F5) and many list machines do their work in the tape interior; sweep-end events are rare
  and jump by whole blocks (12891: -91/+99 between edge visits). Added an alternative clock to
  `trace.c`: emit an event whenever a chosen *rare transition* fires (per machine: the least-used
  transition with >= 500 uses in 2^28 steps). Used only where the sweep-end analysis found no strong
  rule; relabelled 53 machines (36 conservative 1:1, 10 divisive, 6 multiplicative, 1 Collatz-like),
  marked `dyn_source = anchor(transition Xk)` in clusters.json. Example: 70028 1:1 transfer covering 94%
  of anchor events.
- Long direct runs (no halts): 155226 to 2^35 = 3.4e10 steps, 147121 to 2^36 = 6.9e10, 16609 to 2^33.
  155226: the deterministic countdown x0 reaches 0 at ~1.4e10 steps (tape at 1.72e10:
  `0^2 (10)^41896 1^101406`), the transfer rule keeps running, and a regime change (width jump,
  left edge moves) follows at ~2.2e10 steps. Tracing that transition now.

### 05:45–05:55 — windowed ratios, log-counter timing, macro-level Collatz, 155226 refill
- Windowed coarse ratios (rotation-invariant segments, rates averaged over 24 same-shape sweep events;
  `stable` = p20..p80 within 5% and within 2% of a small rational). Reproduces the exact ratios of the
  known Cryptids (3/2, 3/2, 4/3) and 3292 (9/2). In F7 it finds stable ratios ≈8/3 (23 machines, incl.
  the big sibling groups around 9129 and 13768) and ≈4/3 (12) -> clusters flagged
  "POSSIBLY CRYPTID-LIKE (approximate)"; also ×2/×3/×4 integer groups.
- Log counters (F3): record-burst start times. 14 machines double *exactly* (ratio 2.00, constant burst
  size 2-4 cells) -> sub-cluster `doubling-records` (clean exponential counters: e.g. 14216, 70169,
  97431, 98225, 48098, 53104/114206). The rest have irregular ratios (1.1-1.8, wide spread).
  Record-anchor traces (`trace.c` anchor -2) of the clean ones show a long `1^n` end block gaining
  3-5 cells per burst and an almost frozen interior where one small block grows by 1 per burst.
- Macro-level Collatz: some machines with an *integer* sweep ratio (x3) have macro configurations
  growing ×3/2 with parity cases (the ×3 sweep conversion is followed by a ÷2 one). Fits exact on >= 50%
  of macro steps with growth within 2% of a non-integer p/q (q <= 4) -> moved to F1 with flag
  "COLLATZ-LIKE (macro level)": 55875, 89542, 119593, 155226, 165234.
- 155226 deep dive (see `analysis/deep_dives.md`): the deterministic countdown x0 reaches 0, the
  transfer finishes at ~3.07e10 steps, and the grown block **refills the countdown with x0 ≈ 227085**
  (tape `1^227085 0^2 (10)^385 1` at 3.09e10). Not halting; next decision point is astronomically far.
  So "side counter strictly decreasing" is NOT evidence of halting by itself.

### 05:55–06:00 — unsupervised cross-check
- `tools_s1/kmeans_check.py` -> `analysis/kmeans_check.md`. k-means (k=8) on standardised features vs.
  families: ARI 0.59 with dynamics features (partly circular), **ARI 0.20 with static tape-structure
  features only**. Static features separate F3 (log counters) and F8 (irregular) well, but cannot tell
  F1/F2/F6/F7 apart: Collatz-likeness is invisible in snapshots and only shows up in the sweep dynamics.

### 06:00–06:10 — near-halt events (visits to the halting state)
- For every machine: the state holding the `---` transition, and how often it is entered *with the
  non-halting symbol* (u20 vs u28 transition counts). Within 2^28 steps: 335 machines > 1e6 visits,
  170 in 1e3..1e6, 52 in 11..1000, **51 machines <= 10 visits**.
- Traced every visit (anchor = that transition, from step 0, up to 2^29 steps) for the 103 machines
  with <= 1000 visits (`tools_s1/near_halt.py` -> `analysis/near_halt.jsonl`).
- Big finding: the sibling groups S01-S03 (43 machines, all F7) enter their halting state F only 2-5
  times in 2^29 steps, at irregular times (e.g. 9129: t=40900, 612167; 65180: 39735, 6.9e6, 2.29e8,
  3.56e8, 4.08e8), and **always in one fixed local context** (e.g. `0100[0]0100`). Members differ
  only in F0, the rarely used transition. So each group is "one 5-state core + rare excursions to F";
  halting <=> some visit to F reads a 1. The core has a stable windowed ratio ≈8/3 (non-integer).
  Proof target: show that the core only ever performs C1->F (or the analogous transition) inside that
  context. Possibly Cryptid-like (irregular visit times) — needs a human look.

### 06:10–06:25 — fast simulators
- `tools_s1/simfast.c`: lean direct simulator (~180M steps/s), validated on BB(2) (5+1 steps) and the BB(5)
  champion (47,176,869 + 1 = 47,176,870 steps). Ran 120 holdouts to 2^32 = 4.3e9 steps: none halts.
- `tools_s1/macrosim.c`: macro-machine simulator (k-cell blocks, run-length tape, chain steps over runs
  of identical blocks, exact step counting). `check` mode compares the full configuration with a direct
  simulation at the same step count: **0 mismatches on all 608 holdouts for k = 1,2,3,4,5,6 (2e4-2e5
  macro steps), k = 8 (2e5), k = 12 (3e4)**; reproduces the BB(5) champion's halting step exactly for
  k = 1,2,3,5 (k=1: 73,460 macro steps for 47M TM steps). `auto` mode probes k in {1..6,8,10,12} for 2^24
  steps and keeps the k with the fewest macro steps; ~8x faster than simfast on typical holdouts, up to
  ~8000x on some (2090: 5.4e5 macro steps for 4.3e9 TM steps).
- Running all 608 to 2^34 = 1.7e10 steps with macrosim auto (halting sweep).

### 06:15–06:25 — unary lists
- New feature `unary_list`: share of the final tape made of `1^a 0` entries (a >= 2). "Genuine" lists
  (>= 40% of the tape, >= 10 entries, >= 4 distinct values, most common value < 70%) are found in 63
  machines (26 F8, 17 F7, 11 F3, 6 F6, ...). Many have structured entries: all odd, ≡ 3 mod 4, or
  2^k-1 (75625 `3 7 11 15 3 11 7 3 ...`, 24506, 126123) -> ruler/binary-carry-like sequences written in
  unary, or queue/tag-system processes. F8 now has `unary-list` sub-clusters (C49, C50).
- Sibling pair 41157/141594 holds a descending list `324 10824 104 1555 974 965 283 219 148 64 14 7 6 4`.

### 06:25 — which known Cryptid does an F1 machine resemble?
- From the fitted macro steps (side-counter step statistics): **antihydra-like** (small-step +/- walk;
  23 machines incl. 9785), **countdown-with-refills** (counts down, rare large refills; 6 incl. 166535),
  **probviously-halting-like** (strictly decreasing within the observed window; 5 incl. 24009 — and
  155226, which we know refills later, so this class is only "within the window"). Each known Cryptid
  lands in a different class, which is reassuring. Listed in clusters.md recommendations and as tags.
- Re-traced the visits to F for 9129, 13768, 25839, 65180 up to 2^33 = 8.6e9 steps: **no new visits**
  (9129: last visit t=612,167; 13768: 1.89e7; 25839: 6.4e6; 65180: 4.08e8). After the transient these
  machines behave as 5-state cores; the halting question is whether the rare transition into F ever
  fires again. (Possible attack: the core with that transition made halting is a 5-state machine started
  from the configuration right after the last visit; prove it never halts, e.g. with FAR/CPS adapted to a
  non-blank initial tape.)

### 06:25–06:45 — 2^34 sweep, near-halt at 2^31, long-run growth
- **All 608 holdouts run to 2^34 = 1.7e10 steps with macrosim (auto k): none halted**, no in-block loops.
  `analysis/long_runs.json` (k, steps, macro steps, width, runs per machine).
- Long-run growth exponent over [2^28, 2^34] vs the 2^28-based alpha: 37 machines differ by > 0.1
  (e.g. 175438 linear 1.00 -> 0.44; 53104/114206 log-like 0.04 -> 0.28; CBRT machines 70770, 108865,
  10442 -> ~0.6; 32304 0.60 -> 0.37). Tagged `growth-regime-change`; their growth bin is less reliable.
- Near-halt visits re-traced to 2^31 for the 69 machines with <= 20 visits: 23 have extra visits in
  (2^29, 2^31], only 3 gain new entry contexts (122751, 152797, 9169 — all already multi-context).
  All 42 single-context machines remain single-context. (`analysis/near_halt_2e31.jsonl`)
- Macro growth now uses the fastest-growing coordinate (not the largest one): 1:1-transfer machines
  whose macro configurations double (15252: 79 -> 173 -> 363 -> 745 -> 1511 -> 3045; 49956) moved from
  F6 bouncer-like to F2 exponential counters (rule: conservative/additive sweep rule but macro growth
  within 0.1 of an integer >= 2).
- Tried to extract record-level rules ("C(n,k) -> C(n+3,k+1) per burst") for the 14 clean doubling
  counters with record-anchored traces (2^16..2^32): only 58-185 record events per machine and the
  exact shapes keep changing, so no clean rule except additive ones for 48098 (+2 per 2 records) and
  168016. Dead end for an automatic approach; these need per-machine work (rule sets for a validator).
- Cryptid cross-check extended to nickdrozd/busy-beaver-stuff (399 six-state machine strings in its
  tests): only the same three holdouts match. Its `CRYPTIDS` set names 166535 **Lucy's Moonlight**
  (`MOONLIGHT`) and 9785 Antihydra; 24009 appears there in a backward-reasoning "halt" test set.

### 06:45–08:50 — 2^36 sweep, late exponent, tape snapshots
- **All 608 holdouts run to 2^36 = 6.9e10 steps with macrosim (auto k): none halted**, no in-block loops
  (3 workers, ~1h55m). `analysis/long_runs.json` now holds both points (2^34 and 2^36), `alpha_long`
  over [2^28, 2^36] (32 machines differ by > 0.1 from the 2^28 alpha) and `alpha_late` over [2^34, 2^36].
- `alpha_late` is noisy because growth is bursty: F1 (Cryptid-like) machines range 0.23–0.72 over this
  4x window. Log counters show alpha_late ~0 simply because they grow by one 12-cell block at a time.
- Only machine whose width stalled completely after earlier growth (alpha 0.57): **25239** (F2, x3
  transfer). Snapshots: width 13.6k (2^28) -> 26k (2^30) -> 45k (2^32) -> 201,828 (2^34) -> 201,840
  (2^36). The tape is ~201,780 ones with only 3-5 zeros (markers) inside: the total number of ones is the
  same at 2^34 and 2^36 while the gaps between markers are redistributed (e.g. 4200 / 181800 | 3180 /
  12600 -> 20724 / 22320 | 106128 / 52608). Growth comes in bursts (x4.5 between 2^32 and 2^34) followed
  by long redistribution phases. Tagged `width-stalled-late`. Not a cycler (the gaps change).
- Added snapshot dumping to `tools_s1/macrosim.c` (env `MACROSIM_SNAP`, `MACROSIM_SNAP_RUNS`,
  `MACROSIM_SNAP_FROM`): a JSON line with the run-length tape at every even power of two. Validated against
  direct simulation: 48 snapshots of 12 machines (2^14..2^20), all identical (tape, head, state).
- Also added exact per-transition use counts + last-use times (`MACROSIM_STATS=1`; per cache entry
  application counts, so no per-step cost) and block-level contexts of entries into the halting state
  (`hctx`). Validated: counts and last-use indices identical to direct simulation on 60 snapshots
  (15 machines incl. 9129/13768/95904); BB(5) champion use counts sum to 47,176,869; hctx hits x uses
  reproduce the halting-state entry counts. (Restarted the sweep twice within 10 min to add these.)
- Sweep: all 608 to 2^36 with snapshots + stats at 2^30, 2^32, 2^34, 2^36 (4 workers, started 08:51,
  ETA ~10:20). Outputs feed `late_stats.py` (halting-state entries to 2^36, transitions unused after
  2^30, late-core groups) and `snap_features.py` (long-time tape structure).
- **Skeptical check of F2 ("exponential counters")**: 95 of 113 F2 machines have < 8 macro configurations
  in the original trace window (or no fit), so their label rests only on a sweep-level integer transfer
  ratio. That is not sufficient: 25239 (F2, x3 sweep transfer) looks Collatz-like at the phase level.
  Shape-change trace to 2^32 (`TRACE_SHAPECHANGE=1`, see below): one block of N ones is split into
  (a, N-a); several redistribution phases keep the total fixed (N=13,609: splits 3404, 4040, 4963) with
  split points that vary irregularly; then a x3 transfer gives N' = N + 2a (stage totals 3,032 -> 4,538 ->
  13,608 -> 23,542 -> 26,484 -> 39,728; ratios 1.50, 3.00, 1.73, 1.12, 1.50). At 2^34-2^36 the tape is
  `1^20733 0 1^22338 B> 1^106128 0 1^52626` with the total fixed at ~201,8xx: four counters, total
  conserved for > 5e10 steps. Treat its F2 label as wrong/unknown; the macro map looks residue-dependent.
- Added a shape-change mode to `tools_s1/trace.c` (env `TRACE_SHAPECHANGE=1`): every sweep-end event is
  compressed, but only events whose shape (side, state, tokens with counts >= 4 abstracted) is not among
  the last 4 shapes on that side are emitted, i.e. ~one event per rule run instead of one per sweep, so a
  2^32 trace covers many more phases. Also a compression speedup (skip block lengths > 1 inside uniform
  runs); normal-mode output unchanged (byte-identical regression check). `tools_s1/phase_configs.py`
  turns these traces into macro configurations (macro_fit.py-compatible) and stage totals/ratios.
  Running on all 113 F2 machines to 2^32 (started 08:58).

### 09:50–10:10 — phase-level check of F2 (results)
- Shape-change traces (2^32) for all 113 F2 machines -> `analysis/phase_level.jsonl`.
- First attempt (stage totals + plateau ratios only) was wrong for 15252, a known clean doubling counter
  (x0: 10 -> 34 -> 82 -> ... -> 12274, x0' = 2 x0 + 14): the total includes a constant 1963-cell block, so
  total ratios drift. Exact macro_fit.py also fails there (stage resets are outliers for least squares).
  Fixed with a robust per-coordinate rule test (x' = a x + b per residue class of x mod q; a class only
  counts with >= 3 supporting pairs; >= 3 distinct x; constant coordinates excluded) - earlier versions
  produced spurious 11/2, 11/4, 1/4 slopes on coordinates that are constant within a stage.
- Classes: phase-collatz 14 (stable non-integer stage ratio 3/2 x11, 4/3 x3, incl. ratios that are powers
  of the base when a stage boundary is missed, e.g. 160156: 1.5014, 1.5016, 2.2519 = 1.5^2, 1.5),
  phase-clean 24, phase-irregular 37, phase-unknown 38. All 14 phase-collatz machines have a
  non-integer CELL-unit sweep ratio (3/2 or 4/3) while the exponent-unit ratio was integer (3 or 1/2):
  e.g. 65944 loses 2 ones and gains one `011` block per sweep. Non-integer cell ratios alone are not
  enough, though (180438 8/5, 132224 4/3, 180047 10/7 are additive at phase level).
- Family rule: phase-collatz -> F1 (sub-cluster `phase-x3/2`); F2 sub-clusters `phase-clean` /
  `phase-irregular`. F1 64 -> 78, F2 113 -> 99. Sibling-edge consistency unchanged (305/335); k-means ARI
  0.54 (all features) / 0.20 (structural).
- Non-integer per-residue coordinate rules (e.g. 2/3 with two residue classes) are still easy to fit by
  accident and are only reported in the data, not used for labels.

### 10:30–11:00 — 2^36 sweep with stats/snapshots integrated; same-table groups; correction
- Second 2^36 sweep (stats + snapshots) finished: identical status/steps/width/runs to the first one for
  all 608, none halted. `tools_s1/pass3.sh` integrates it: `analysis/transition_stats.jsonl`,
  `snapshots.jsonl`, `late_core_groups.json`, `long_runs.json` (2^34 + 2^36 points).
- **Correction**: the "after the transient they run as 5-state cores" reading below (06:45 entry) was
  wrong beyond 2^33: 9129's F is entered again at t=47,427,372,048 (114464, a member of the same core
  group, at 47,427,372,020). 15 machines have no entry in (2^30, 2^36] (e.g. 25839, last t=6,437,978;
  65180, last t=408,344,718) — given 9129, that is no evidence of permanent silence. Report text fixed.
- Phase-level check extended to F5-F8 (334 machines). Tightened phase-collatz (spread <= 1.5%, within
  0.5% of p/q; family move only for clean integer sweep transfers or exact shape keys): only 45924 (F7)
  is added as a phase-collatz tag and it is NOT moved — its tape has an 11-cell period that the tracer's
  block compressor (blocks <= 8) does not see, so its shape keys are unreliable. 176216 (spread 4%) dropped.
- **Same-table groups**: while checking late-core groups (machines with the same table after masking
  transient transitions) found that 119 of 129 such groups mask nothing: the members have identical full
  tables up to state renaming + mirror, with a different start state (verified: the only mapping moves A in
  all 205 member pairs; no duplicate strings in holdout.txt). Overall 335 machines / 130 groups / 403
  distinct tables. `tools_s1/same_table.py` -> `analysis/same_table_groups.json`; 243 of 298 member
  pairs are in the same family. The remaining 10 late-core groups (masking matters) include the 10
  machines with silent halting states (12989, 25839, 65180, ...: one 5-state late core).
- Running direct traces of the F0 transition (entries into F) for 9129, 13768, 95904, 134083 to 2^36 to
  get the cell-level context of the late entries (started 10:56).
- Result (11:10): direct traces of every F0 use to 2^36 for 9129, 13768, 95904, 134083: all entries,
  including the late ones (9129 at 47,427,372,048; 95904 at 28,530,702,352; 134083 at 25,390,956,309;
  13768 at 18,742,684,923 and 18,747,305,091) happen in exactly one 13-cell context per machine
  (e.g. 9129 `010100[0]010001` C). Times match the macrosim last-use counters exactly. So the
  "single entry context" observation survives to 2^36, while "the halting state goes silent" does not.
  Table in `analysis/deep_dives.md`.
- **Merge check for same-table groups (negative result, 11:30)**: `tools_s1/merge.c` simulates every
  member as the group's reference table from its own start state and compares configurations (state,
  non-blank content, head offset) whenever the head is one cell outside the non-blank span; hash matches
  are verified exactly. Self-test merges at the first event. Result: **none of the 205 member pairs
  reaches a common configuration within 2^26 steps** (`MERGE` would have been an exact reduction "b halts
  iff a halts"). Near-merges exist: 37988 and 139315 (T008) at 2^32 are identical except one frozen
  block at the far end (`(10)^44` vs `(10)^24`), so they are equivalent iff that region is never
  revisited — not checked, would need a proof. Logged and moved on.

### 11:13–12:40 — halting-state entry contexts to 2^36 for all 42 rare near-halt machines
- Direct traces (`tools_s1/trace3`, anchor = F0, the defined transition of the state holding the
  halting transition; all 42 have the halt at F1) of the remaining 38 machines to 2^36, 4 jobs in parallel,
  ~80 min. Summarised by `tools_s1/rare_contexts.py` (now also records distinct contexts per radius 1..6,
  the largest single-context radius and the first time each context is seen).
- Result: 35 of 42 have exactly one 13-cell context (6 cells either side + state entered) over all
  entries to 2^36 (3–26 entries each; 121010 and 160156, both phase-collatz x3/2 machines, have 25 and 26).
  The other 7 (19849, 34517, 59221, 67596, 99697, 170624, 173562) are single-context within 5 cells and
  have two variants differing only in the outermost cell (e.g. 19849 `010101[0]000100 C` vs
  `110101[0]000100 C`). The earlier 4-cell window could not see that cell, so this is not new behaviour.
  Only 59221's variant first appears after 2^31 (t=18,742,684,917). 34517's variant is its first entry
  at t=15 (transient).
- Cross-check: entry counts and last-entry times equal the macrosim F0 use / last-use counters at 2^36
  for all 42 (0 mismatches).
- Skeptical reading: a single local context over 3–26 entries is weak statistical evidence (few samples,
  growing gaps). It narrows a proof to "F is only ever entered from this local configuration"; it does
  not show it. No certificate attempted.

### 12:38–12:45 — label reliability: same-table siblings as a noise estimate; multi-rule sweeps
- Idea: same-table members run the identical table, so if they end up in the same late regime their
  labels should agree. Fingerprint: per-transition use in the 2^34..2^36 window, mapped into the reference
  table's state names (`tools_s1/sibling_consistency.py`). The L1 distances are bimodal: 266 of 298 pairs < 0.01.
- Result: among the 266 matched pairs, 228 share a family (86%) and 38 do not (F7/F8 x13, F2/F7 x5,
  F6/F7 x5, ...). Most disagreements are "definite label vs irregular-dyn/weak-transfer". 5 are confident
  contradictions (T001 14847 F6 x1 vs 71372/166700 F2 x2; T051 67879/98520 F6 x1 vs 122390 F1 x3/4;
  T124 112769 F1 x4/3 vs 152969 F2 x2).
- Cause, checked for T051: all three members use the same two sweep steps (-2,+2) and (-4,+2,+1); the
  single-ratio detector reports whichever dominates the traced window. So "multi-rule sweeps" (>= 2
  frequent steps, each >= 30% of the top count, with different exponent ratios; ratios within 5% of each
  other count as one affine rule, e.g. 64/127 ~ 32/63) are now tagged: 50 of 346 machines with a recorded
  sweep rule (F5 14, F2 13, F7 10, F6 6, F1 5, F3 2).
  - F2 with a non-integer secondary step (13, mostly (2,2,3/2), e.g. 54407: steps (+4,-2) and
    (-2,+6,-2)): counter label doubtful, check at phase level first. 54407/71372 are phase-irregular.
  - F6 with a non-1 secondary step (67879, 98520, 157647): may not be bouncers.
- Mistake caught: I first read delta indices as positions in the full shape string and concluded the
  secondary steps were separator deletions (carry events). Wrong: trace_analyze indexes deltas over the
  big (>= 4) tokens only, so every delta is on a variable block. Antihydra's top step "deleting" a 0^1
  block by -2 exposed it. The multi-rule flag (computed from deltas only) was unaffected.
- No family moves: neither check tells which label is right. Reported as tags (`multi-rule-sweeps`,
  `family-differs-from-matched-sibling`), `clusters.json` -> `label_checks`, and a new section
  "Label reliability checks" in clusters.md. 54 machines carry the sibling-conflict tag.
- F7/F8 boundary (12:50): the structural descriptor `sub` is stable over the 2^30..2^36 snapshots for
  110 of 124 checkable F7 machines (F8 snapshots are mostly elided), so F7/F8 sibling conflicts are
  threshold effects rather than time effects. T002's five siblings are all genuine unary lists with
  literal_frac 0.205..0.373 around the 0.25 cut. Rule change: genuine unary lists -> F7 (26 moved F8 -> F7).
  Matched-sibling agreement only rises 228 -> 230 of 266, because the unary criterion is itself
  threshold-noisy (T032/T038/T040 now conflict). Conclusion: F7 vs F8 is a continuum with these
  features. Added `label_checks.sibling_majority_family` (strict majority among matched siblings;
  differs from the own family for 9 machines, e.g. 122390 F1 -> F6, 56722 F8 -> F1). Offered as an
  alternative label, no moves.
  k-means ARI vs families dropped 0.54 -> 0.50 (structural-only 0.20 -> 0.17); partly expected, because
  literal_frac is a k-means feature and the new rule overrides it. Net: not clearly better or worse. Kept
  because it follows the family definitions. Easy to revert: one `if` in `report.py:family_of`.

### 12:45–13:00 — STALLED: order of sweep rules as a Collatz signature (logged, moving on)
- Idea: for multi-rule machines, a periodic rule order means a fixed combined ratio (clean); a rule word
  (runs collapsed) whose factor complexity matches a first-order Markov surrogate means a data-dependent
  choice (Collatz-like). Tool: `tools_s1/rule_sequence.py` (6000 sweep-end events from 2^22).
- Calibration failed. All three known Cryptids are "single-rule" at the sweep level (166535: all 5988
  paired steps x4/3; 24009: 5983 of 5989 x3/2; 9785 Antihydra: all 5978 x3/2): their data-dependent choice happens far less often than
  sweep ends, so a sweep-level window this size cannot see it. The F2 multi-rule machines (54407,
  34590, 95984) switch rules only 7-22 times in the window (stage-wise switching), so there is too little data.
  The F5 machines that look "data-dependent" may be pairing artefacts (unpaired events are dropped).
- Not used in the report. Right level for this question: the phase-level check (stage totals), which
  already says phase-irregular for 54407/71372/34590/84927/95984. Batch traces stopped.

### 12:54–13:20 — phase-level check completed for F1, F3, F4 (all 608 now traced)
- Shape-change traces to 2^32 for the 161 untraced machines (F1 64, F3 89, F4 8), 4 jobs, ~22 min;
  appended to `analysis/phase_level.jsonl` (608 lines, one per machine).
- Calibration on known Cryptids: 9785 Antihydra phase-collatz x3/2 (stage ratio 1.499), 24009 x3/2
  (1.499), but 166535 (Lucy's Moonlight, x4/3) phase-irregular with only 8 macro configurations. So the
  check confirms 2 of 3 known Cryptids; phase-irregular is NOT evidence against Collatz-likeness.
- F1 (64 machines that were F1 before the phase check): 11 confirmed (3292, 9785, 24009, 116538,
  119593, 155226, 174634 at x3/2; 48788, 76238, 91443, 141950 at x4/3); 1 contradicted; 34 irregular;
  18 too few stages.
- 149506 is contradicted by three independent checks: phase-level totals grow +8 per configuration over
  367 configurations (additive), its 7/5 sweep ratio was unstable under a later trace start, and its
  matched same-table sibling 104920 is F7 (weak transfer 8/7). Its F1 label is probably wrong (bouncer-
  or additive-like?). Not moved, since the family rules have no principled alternative; listed in clusters.md
  under "F1 labels with independent doubt signals" (12 machines, ranked by number of signals; top 3:
  149506, 70770, 122390).
- F3: 5 phase-clean (additive), 10 irregular, 74 too few stages (log counters have few stages by
  2^32, as expected). F4: all 8 too few stages. No new phase-collatz machines, so no family moves.

### 13:22–13:35 — CORRECTION: phase-level "additive(+c)" labels inside a running countdown
- Checking 149506 (my "contradicted" F1 example) showed the claim was wrong. Its 367 phase-level configs
  are successive steps of ONE countdown, [x0, x1, 300] -> [x0 - 20, x1 + 28, 300] (168, 148, ..., 28;
  all three blocks are 4 cells), i.e. exactly its 7/5 transfer. The totals rise by +8 per step because
  that is the rule's net gain, not because stages grow additively (only 2 plateaus). When x0 runs out,
  the residue x0 mod 20 matters, so this is consistent with a Collatz-like 7/5 machine.
- Bug: `phase_configs.stage_label` accepted a raw "additive" label on per-config totals even when the
  configs were steps of one rule run. Fix: if some coordinate strictly decreases at every step over the
  last 8 configs (a countdown is running), the label becomes `countdown-run(+c)` -> phase-unknown, and
  plateau-level labelling is used when there are enough plateaus.
- Recomputed all 608 phase labels. The countdown fix moved 23 phase-clean labels to phase-unknown (15 of
  them F2). A second look at the rest found more weak "additive" labels: 5-6 configurations only, and a
  tolerance of +-(5% + 2) that accepts differences 2..6 as "+4". Tightened: an additive label on raw totals
  needs a full 8-config window; tolerance max(5%, 1); countdown also = a coordinate that never increases
  and ends lower. 14 more labels changed (12 -> unknown, 2 -> irregular).
- Net: 37 of the original 52 phase-clean labels did not hold up; 15 remain. 8 are F2 with an integer x2/x4
  coordinate rule (15252, 16113, 16609, 37988, 49956, 59536, 107208, 139315), 50372 (F6) doubles its stage
  totals, 3 are steady additive F7 machines (69753, 95765, 133909), and 2 (F5 68184, 124651) have clean
  totals but a /3 coordinate rule with residue-dependent offsets (Collatz-flavoured, flagged in clusters.md).
  The 26 phase-collatz labels are unchanged. No family moves; F2 sub-cluster `phase-clean` shrank 24 -> 8.
- Lesson: every "clean" phase claim had passed my own spot checks (15252) but not a check on a case
  where it mattered. The 149506 counter-example came from reading the macro configs, not the summary label.

### 13:38–14:20 — longer phase traces for F1/F2 "too few stages" (low yield, logged)
- 73 machines (F1 19, F2 54) were phase-unknown at 2^32; 21 of them had hit the 5000-event cap before
  2^32. Re-ran to 2^34 with up to 20000 events (4 jobs, 38 min).
- Only 6 got a verdict, all phase-irregular (F1: 20053, 149506; F2: 28830, 79385, 166700, 168752); 67
  are still too-few-stages. Some runs hit the 20000-event cap early (149506 at 2^30): their shape keys
  change every sweep. Stages of exponential counters / Collatz-like maps come at exponentially
  growing times, so 4x more steps adds only ~1-2 stages. Not worth extending further by brute force; a
  better stage detector (macro-sim based, 2^36+) would be needed. Integrated into
  `analysis/phase_level.jsonl` (per-machine `steps` / `n_events` record the window). No family moves;
  4 F2 machines moved into the `phase-irregular` sub-clusters.

### 14:20–14:31 — macro-sim phase events (MACROSIM_PHASE) for the 17 F1 machines still unknown
- New optional mode in `tools_s1/macrosim.c`: sweep-end events at the edge of the materialised tape,
  shape-change filtered like trace.c, same JSON, so `phase_configs.py` runs unchanged. Normal output is
  byte-identical (regression on 40 machines). Calibration at 2^32 vs direct traces: same class + ratio for
  9785, 24009, 21328, 65944 (x3/2) and 25239 (irregular). Limits: exponents are quantised to k=12 blocks, so
  15252's integer rule x' = 2x + 14 is lost (clean -> irregular), and residue-dependent boundary blocks can
  flood the shape filter (166535: 16534 events).
- Run to 2^36 (2 minutes for 17 machines): 38519 and 66128 are now confirmed x3/2 (plateau ratios
  1.5018, 1.4999, 1.5004, 1.5003, 1.5003 / 1.5005..1.5001); 112769 reads irregular (plateaus 1.327, 1.327,
  1.324, then 2.28, i.e. probably a missed stage boundary of its 4/3 rule). 12 stay unknown: 9 hit the
  20000-event cap with one stage (shape-filter flooding).
- Mistake: 157718 and 126068 (same-table T043) wrote 1.4 GB and 1.8 GB of events (k=12 fragments their
  tapes into ~10^4 runs per event), and my concatenation doubled that; phase_configs was OOM-killed.
  Deleted; added a per-machine output budget (MACROSIM_PHASE_MAXMB, default 64), verified identical output
  under the cap. Those two machines were not analysed.
- Merged the 3 results into `analysis/phase_level.jsonl` with a `source` field. F1 confirmed at phase level:
  13 of 64 original members. No family moves.


### 14:32–16:12 — macro-sim phase events for the 382 remaining phase-unknown machines
- `tools_s1/macro_phase_batch.sh`, 4 jobs, to 2^36, ~85 min, no errors. Verdicts: 283 still unknown, 58
  irregular, 39 clean (ALL of them 'additive' totals, i.e. a constant number of cells per sweep: what any
  t ~ w^2 sweeper does, not evidence of a clean counter), 2 with a non-integer stage ratio.
- Decision: these are block-quantised (k up to 12) and the calibration showed they lose integer rules, so
  they go to a separate supplementary file `analysis/phase_macro.jsonl` and are NOT used for families or
  F2 sub-clusters. (A quantised 'irregular' can be a clean counter with broken additive detection.)
- The two non-integer ratios, re-checked at the machine's natural block size (new `MACROSIM_K` override):
  - 175628 (was F2 C08): at k=2 its counters are exact block counts (10^x / 11^y). 21 recorded stages to
    2^48 (30 s; macro vs direct `check` OK at 1.4e10 steps): x' = (3x + c)/2, c in {1, 7, -5} for odd x,
    c in {4, -2} for even x; which c also depends on a small auxiliary block list next to the counter
    (its counters drift slowly: 01^23 -> 01^21 -> 01^20 -> 01^18, 10^26 -> ... -> 10^16). Parity-driven 3/2 map
    = Collatz-like signature (the sweep rule itself is the clean 2 cells -> 3 cells transfer; the parity of
    x decides what happens to the leftover block). `analysis/stage_maps/175628_k2.tsv`. Merged into
    `phase_level.jsonl` with `source` / `stage_map` / `note` -> family_of moves it F2 -> F1 (C02). Not in our
    known-Cryptid list; it may well be known elsewhere (no novelty claim). Not proved anything.
  - 18397 (F7 C52; x4/3 on the plateaus of its 011111011111^n block): k=12 is its natural block (20 runs at
    2^32 vs 10975 at k=6). Long run in progress; not used yet.
- Also deleted ~9.5 GB of redundant scratch traces (split copies of all_trace.jsonl); scratch is 4.6 GB.
  - Update 16:14: 18397 at k=12 (natural block) from 2^28 to 2^40 (12 min): 14 plateaus of the 011111011111^n
    block, ratios 1.341, 1.339, 1.341, 1.337, 1.340, 1.336, 1.334, 1.335, 1.334, 1.3334, 1.3337, 1.778 (= (4/3)^2,
    one stage not recorded), 1.3333; stage times x16/9 (t ~ w^2). Merged into `phase_level.jsonl` (phase-collatz
    x4/3, with `source` / `note`). Coarse shape key and no single sweep transfer rule, so by the existing rule it
    is NOT moved to F1 (stays F7 C52, flagged COLLATZ-LIKE (phase level)). Its same-table sibling 176216 (matched,
    L1 0.0) has not been phase-checked at this length — worth doing.

### 16:12–16:20 — shape-key-free stage scan (MACROSIM_PHASE_COMPACT + stage_scan.py)
- Why: phase_configs keys configurations by their abstracted shape; when a small auxiliary structure changes
  (175628's side list, 18397's rotating block content), the key fragments and the verdict becomes
  irregular/unknown even though the big counter is perfectly regular (phase_configs on the k=2 175628 run
  says irregular!). New: compact events (top-3 runs only) + per-block plateau analysis of the largest run.
- First attempt (separate MACROSIM_STAGE mode emitting at every 5% change) was wrong: a smoothly growing
  counter then makes every event a new 'stage' (Antihydra: few-stages(1)). Replaced by the existing
  shape-change filter with compact output. Second bug: labels used all ratios incl. the start-up transient
  (Antihydra irregular because of one early 1.92); now the last 8 ratios.
- Calibration at 2^34 (22 machines): 7/7 known x3/2 -> collatz-ratio-3/2, 0/14 false; 18397 not converged at
  2^34; 166535 floods. Normal macrosim output and full phase output byte-identical to before (regression).
- Launched on all 608 to 2^36 (394 direct-unknown first; 4 jobs).
- 16:23: 176216 (18397's matched same-table sibling, T071) at k=12 (natural: 17 runs vs 5743 at k=6) to
  2^38: 15 plateaus, ratios 1.360, 1.333, 1.341, 1.337, 1.339, 1.337, 1.334, 1.337, 1.335, 1.334, 1.335, 1.335,
  1.333, 1.334 -> phase-collatz x4/3 (its 2^32 direct trace had read 'irregular', clean-ratio 1.345 but spread
  > 1.5% in the early stages). Its sweep rule is 3 cells -> 4 cells, so the stage ratio is that transfer's
  cell ratio, applied over the whole counter; the x mod 3 remainder must then matter. Both T071 members are
  F7 by structure and stay there (no multiplicative sweep rule, coarse key), flagged COLLATZ-LIKE. 6 records
  in phase_level.jsonl now carry a `source` (macro-sim); the report lists them.
- Stage-scan batch observations so far: log-growth machines (2336, 5088) give only 6-19 events in 2^36
  (they rarely reach the tape edge): 'few-stages' is correct there. Counts that drain and refill give
  stage ratios of exactly 1.0 (696, 1309): needs a 'bounded' label rather than 'irregular' (to do on the
  kept events after the batch).
- 16:25 restart: the stage-scan batch with MAXEV=10^6 ran ~1.9 machines/min (the per-sweep shape building
  continues for the whole 2^36 run on many-run machines); restarted the remaining 595 with MAXEV=50000
  (~3.6/min, ETA ~19:10). Interim (17:35, 253 machines, mostly the 394 direct-unknown ones): no new
  non-integer stage ratio; 70977 (F6 bouncer-like) has a clean x2 stage ratio on a growing 0-run (1.999 x5)
  -> more exponential counter than bouncer; 17454 (F1) shows 8/3 per stage but only 5 stages.
  Mistake caught: my progress counter globbed `res*.jsonl` and also counted my own re-scan file.

### 18:25–18:30 — first new candidates from the stage scan: T083 (132224, 34042) x4/3 -> F1
- 132224 (F2 C08, direct trace 'few-stages(1)'): stage scan collatz-ratio-4/3 on its 101010101010 run. k=12 is
  natural (16 runs at 2^32 vs 6545 at k=2: it mixes 2- and 3-cell blocks). Compact events to 2^46 (19 s):
  29 stages, x = 218 ... 778348, last 8 ratios 1.3333-1.3335. Sweep rule 3 cells -> 4 cells (001^n -> 10^2n),
  so the stage ratio is that rule's cell ratio over the whole counter and the x mod 3 rounding must matter.
  phase_configs on the same events reads irregular (key fragmentation) -> the shape-key-free scan is what
  found it. Its matched same-table sibling 34042 (T083, L1 0.0019; direct trace irregular with an early 2.24
  then 1.3365, 1.335, 1.337) gives the same: 29 stages, ratios 1.3333-1.3336 to 2^46.
- Merged both into phase_level.jsonl (`source`, `stage_map` = analysis/stage_maps/<id>_k12_scan.json); both
  have a multiplicative sweep rule -> family_of moves them F2 -> F1 (C05). F1 81, F2 96.
- Also from the scan (all already F1): 20053, 22465, 48709, 55074 read phase-irregular in the direct trace
  but have clean x3/2 over their last 8 stages to 2^36 -> extra support for those F1 labels.

### 18:59–19:10 — stage scan finished (all 608 to 2^36) and integrated
- `analysis/stage_scan.jsonl` (re-scanned from the kept compact events with the final labels). Pre-check
  family x label in clusters.md. 27 of the 33 phase-collatz machines are collatz-ratio here; the 6 others
  are squared ratios ((4/3)^2 = 1.78, the block is largest only every 2nd stage: 18397, 176216, 141950,
  45924), a ratio not yet converged at 2^36 (34042, fine at 2^46) or few stages (76238). No contradiction.
- Already-F1 machines that the direct trace called irregular get x3/2 here (8): 20053, 22465, 48709, 55074,
  74998, 89542, 126070, 130861.
- New outside F1: 55861 and 147335 (both F2 C06), x4/3 over 16 stages. Their tapes do not compress at any
  block size (thousands of runs at k=2..12, macro steps ~ steps/12), so 2^46 is out of reach; 2^40 runs
  started (~30 min each). Not merged yet.
- 70977 (F6): clean x2 on a growing 0-run (7 stages) — an exponential counter, not a bouncer; not moved
  (families stay rule-based; noted here and visible in label_checks.stage_scan).
- The worker process was restarted once (exit 137 during the 147335 2^46 attempt); scratch data survived.
- 19:30: 147335 and 55861 at k=12 to 2^40 (26 min each, ~9e10 macro steps: no compression): both 21 stages,
  last 8 ratios 1.3335-1.3358, stage values practically identical (31, 43, 58/59, 79/80, ..., 8292, 11060) although
  the tables are not the same up to renaming/mirror -> probably the same dynamics in two encodings (a
  simulation relation would let one result settle both; not checked). The x4/3 counter is a 1-run holding 17%
  of the tape (rest ~7e4 irregular runs): weaker evidence than T083. Merged with that caveat in `note`;
  multiplicative sweep rule -> F1 (C05) by the existing rule. F1 83, F2 94.

### 19:30–20:22 — F2 re-scan toward 2^44 (negative result)
- Idea: 34042 looked irregular at 2^36 but clean x4/3 at 2^46, so slowly converging ratios may hide more
  candidates. Re-ran all 94 current F2 machines with the stage scan toward 2^44, 150 s per machine
  (`MACRO_TIMEOUT`; truncated event files are scanned up to their last complete event, field `truncated`).
- Most F2 tapes do not compress well enough: 65 runs were cut by the timeout, typically at 2^35-2^37; only
  ~25 got past 2^38 (21 reached 2^44); 8 rare-event log counters produced no output before the kill (stdio
  buffer). No new non-integer stage ratio anywhere. 57 entries of `analysis/stage_scan.jsonl` whose re-run
  went >= 1.5x further were replaced (field `batch`). Not worth extending: the remaining F2 machines need a
  better accelerator, not more wall-clock.

### 20:22 — near-constant stage ratios that the strict label misses (no simulation; from stage_scan.jsonl)
- Listed non-F1, non-phase-collatz machines whose last 5 stage ratios agree to 2%:
  - 89641 (F2 C08): 5 stages, 488 -> 1223 -> 3059 -> 7650 -> 19126, ratios 2.506, 2.501, 2.501, 2.500 (x5/2, non-integer),
    counter = 99.7% of the tape. Too few stages for the label; stage times x6.25 (t ~ w^2), so more stages need
    ~2^44 at its poor compression (k=12: macro steps ~ steps/24). Running k=2 (exact counts) to 2^37 to see
    the offsets of the 4 transitions.
  - C42 group 66704 / 72859 (identical stage values) and 164391 / 123915 (identical, one stage shifted): x~1.25
    per stage over the last 6-7 stages (1.240, 1.256, 1.258, 1.249), stage times x1.56 = 1.25^2; but the counter
    is small (~2000 blocks), 9-17% of the tape and follows a switch of the largest run. Running 66704 and
    164391 to 2^40 (k=12).
  - clean x2 (integer): 15252, 49956 (F2), 147121 (F5), 70977 (F6).
- 20:31: 89641 at k=2 (exact) to 2^37 (8 min): 7 stages 1170 ... 286895, ratios 2.5043, 2.5017, 2.5041, 2.5004,
  2.5004, 2.5001; x' = (5x + c)/2, c = 10, 10, 60 (even x) / 15, 35, 15 (odd x). Merged (phase-collatz 5/2,
  `analysis/stage_maps/89641_k2.tsv`) -> F1 C03 by the existing rule (multiplicative sweep rule, ratio 5 on
  2-cell blocks = 5/2 in cells). Deep-dive entry added. F1 84, F2 93.

### 20:40 — cheap flag: integer block ratio but non-integer CELL ratio
- 175628 (x3 on 2-cell blocks = 3/2 in cells), 132224 (x2, 4/3), 89641 (x5, 5/2) and 176216 (x3, 4/3) all have a
  sweep transfer whose block-exponent ratio is an integer (-> labelled multiplicative / F2) while the cell
  ratio is not. Of the machines labelled F2 before the phase checks: 14 of 34 with a non-integer cell ratio
  were moved to F1 by the phase / stage checks, against 1 of 74 with an integer cell ratio. Expected rather
  than independent (stage checks measure cells), but it is a free first flag. New tag
  `non-integer-cell-ratio(p/q cells, xK blocks)` (51 machines, all families) and a clusters.md bullet listing
  the 20 remaining F2 machines with it (most with a small share of the top deltas, 0.10-0.65; stage scan
  irregular / few-stages for all of them so far).
- 20:55: C42 (66704, 164391) to 2^40 at k=12 (~30 min each, ~9e10 macro steps; 61-80k runs): the x~1.25
  stretch does NOT continue: ... 1500, 1887, 2356, then 3667 (x1.557), 18866 (x5.14), 29453 (x1.56).
  Irregular; not merged. (x1.557 ~ (5/4)^2 could be a missed stage, but x5.14 is not a power of 5/4.) The
  counter holds only 9-17% of these tapes, so the largest-run measure may simply be the wrong coordinate
  here. Logged and dropped.
- 20:57: 40254 and 91338 (F2, 3/2 cell ratio, k=4 natural, compress very well) to 2^46: stage scan
  irregular (ratios 0.58-1.85 over 40-57 stages). Negative. They exposed a scanner flaw: the largest run
  flips between blocks 0101 and 1010 (same period-2 pattern, other phase) and the scan treated them as two
  blocks. stage_scan.py now compares blocks by the rotation class of their minimal period (default;
  STAGE_SCAN_RAW_BLOCKS=1 for the old behaviour); tape share now uses k cells per count. Re-scan of all
  kept events running; `analysis/stage_scan.jsonl` is still the pre-change version until then.

### 21:00–21:10 — stage scan v3 (both blockings, incomplete last visit dropped): a x5/4 group in F7
- Rotation-class blocks alone lost stages for 174634 / 91443 (F1: there the phases ARE distinct stages,
  7.6 = (3/2)^5), so stage_scan.py now evaluates raw AND rotation-class blocks and keeps the candidate with
  the most stages (field `blocking`); the visit still running at the end of the window is incomplete and is no
  longer used (it produced a spurious final ratio, e.g. 66704's 0.726). Calibration at 2^34 unchanged
  (7/7 known x3/2, 0/14 false) and 18397's x4/3 is now found at 2^34. All 608 re-scanned from the kept
  events -> `analysis/stage_scan.jsonl` (51 collatz-ratio labels; 31 of 36 phase-collatz machines agree).
- New: 11 F7 machines (C42 / C53; 'windowed-sweep-rule:4/3~' tag on most) with a x5/4 stage ratio on the
  011-class run: 42170, 66704, 72859, 95765, 117546, 127983, 133909, 139727, 155900, 178401, 181655 (+ 164391 and
  123915 at 2^40 / identical values). 21-25 stages at 2^36, last ratios 1.2425-1.2541, counter = 25-37% of the
  tape. My 20:55 'x5/4 does not hold' for 66704 / 164391 was an artefact of the raw blocks: re-scanned with
  rotation classes, their 2^40 runs give 31 stages, last ratios 1.2493-1.2535, stage times x1.5625 = (5/4)^2.
  Correction logged. Representatives of the 5 other distinct stage sequences running to 2^40 now.
- 4905, 99408, 79385 (F2, 3/2 cell ratio) to 2^39: x1.500 stages interleaved with x1.59-1.83 stages
  (4905: 1.504, 1.4995, 1.5009, 1.668, 1.588, 1.662, ..., 1.5001, 1.4999). Irregular by the rule; looks like a
  residue-dependent CHOICE of multiplier. Not merged; noted as a lead.

### 21:41–21:50 — x5/4 group confirmed to 2^40, merged; new F7 sub-cluster phase-x
- 2^40 runs (k=12, ~35 min each): 42170, 127983, 139727, 155900, 181655 all collatz-ratio-5/4 (28-30 stages, last 8
  ratios 1.2469-1.2542); with 66704 and 164391 (31 stages) that is 7 representatives of the distinct stage
  sequences. Merged into phase_level.jsonl (`source`, `stage_map` = analysis/stage_maps/<id>_k12_scan.json).
  72859, 178401 (identical stage values to 66704 / 139727) and 95765, 117546, 133909 (17-21 of their 21-24 stage
  values coincide with 42170's) merged from their 2^36 scans, with that justification in `note` instead of a
  re-run (95765 and 133909 replace a direct-trace 'phase-clean additive(+10)': that was a per-sweep increment).
  123915 (= 164391's values) not merged: its own 2^36 label is irregular (one early 1.29 ratio).
- report.py: a non-F1/F2 machine with a phase-collatz record gets the sub-cluster `phase-x<ratio>` -> new
  cluster C42 `F7-list-of-counters|SQRT|1side|phase-x5/4` (12), with its own hypothesis paragraph; the three
  F7 x4/3 machines (18397, 176216, 45924) are too few and land in the merged `*` cluster. Families unchanged by
  this (F7 207).
- 22:14: near-constant-ratio query on the v3 scan -> 50436, 67137, 123915, 160345 (F7 C38; x~1.25 but one early
  outlier in the last-8 window). 2^40 runs: all collatz-ratio-5/4 (28-32 stages, last ratios 1.2453-1.2534,
  counter 25-32% of the tape). Merged; the x5/4 cluster is now C41 with 16 machines. Clean integer stage
  ratios (exponential-counter-like) for 15252, 49956 (F2, x2), 154944 (F2, x3), 70977 (F6, x2), 147121 (F5, x2):
  noted, families not changed.
- 22:20: 4905 at k=4 (exact, 4-6 runs) to 2^38: per-rotation-class totals at the conversion points 2130, 3195,
  4798, 8394, 12595, 22118, 33181, 50155, 95572, 143358 -> multiplier x3/2 or ~x7/4 per stage. Deep-dive entry
  (lead only). 99408, 79385, 53489 look alike in the scan.
- 22:50: 123029 (F7 C40) to 2^40: x5/4 except one mis-detected stage boundary (ratios 0.0668 x 18.66 = 1.246), the 7
  ratios after it 1.2477-1.2523. The glitch is inside the last-8 window, so the rule says irregular and it is NOT
  merged (no hand overrides); its 2^40 scan replaces the 2^36 entry in stage_scan.jsonl. Almost certainly a
  member of the x5/4 group; a stage detector robust to a single split stage would catch it.
- 22:55: stage_scan.py: a single stage value below its predecessor among the last 10 is treated as a split
  stage and removed before labelling (marked '[1 split stage removed]'; two or more drops are left alone, so
  drain/refill machines are not smoothed). Calibration unchanged (7/7 known x3/2, 18397, 0/14 false); 123029 ->
  collatz-ratio-5/4[1 split stage removed]. Re-scan of all kept events running; stage_scan.jsonl is still v3.
- 23:00: v4 re-scan installed (`analysis/stage_scan.jsonl`): the split-stage removal changes one verdict class
  to collatz (123029, x5/4), three F3 log counters irregular -> additive(+1), the rest only gain the marker.
  123029 merged (note records the removed split) -> x5/4 cluster now 17 machines.
