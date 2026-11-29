# agent_merge: driver_mode_v2.py

## Bottom line

- **What it is.** `solution/driver_mode_v2.py` is one standalone file. It combines:
  - dm_edges: block-budget planner and online rules;
  - dm_price: per-lap causal price control;
  - dm_gen: follow, writeback and shield.
- **How it runs.** It runs directly under test.py with ONE fixed setting: the CONFIG defaults in the file. It resets correctly for each stint (checked).
- **Public stints.** Official test.py gives **75.34** weighted, and all 5 stints pass.
  - Every driver rule is met on all 5 stints: at most 12 blocks per lap, shortest block 0.545 s, shortest gap 0.594 s.
  - No protective cue fired at all on the public stints.
  - The submission scores **76.92** on the same official run, so v2 is **1.58 points behind**.
- **Generated stints, paired against the submission.** v2 is clearly worse:

  | seeds | all stints | low-charge stints |
  |---|---|---|
  | 5300000-149 | **-3.73 ± 0.21** | -4.78 ± 0.15 |
  | 5310000-149 (fresh) | **-3.27 ± 0.23** | -4.73 ± 0.20 |

  - There are 0 gate failures on 300 stints.
  - The loss is the price of the driver rules: about 230-265 lift events per stint, against about 1230-1460 for the submission. It shows up as lower F1, energy and pace parts.
- **Rule breaks.**
  - On the 126 + 127 generated stints where no protective cue was flagged: 0 blocks under 0.5 s, 0 gaps under 0.5 s, at most 12 blocks per lap.
  - The other 24 + 23 stints (16 %) have protective rule breaks, all from cand_v10's derate follow or the shield. They are counted in the table, and the checker's violation counts on those stints are consistent with the flags. This is a per-stint count check, not a match of each violation to a flagged row.
- **Fix made during the work.** The first final run showed that the planner could start a block in the last 0.45 s before the finish line, where the stint end cuts it short.
  - I added an end-of-stint guard (`end_rows`) and re-measured everything below with the fixed file.
  - Scores are unchanged to 3 decimals, and the planner-started end-cut blocks are gone.

## Final setting (CONFIG defaults in driver_mode_v2.py, nothing passed in)

```
nmax 12, pmin 6, min_on 6, min_off 6, maxb 12, match 6, mwin 150, slack 10.0, drop 9.9, fw 1.0,
ctl "lap", p 3.0, p1 6.0, lap1 "latch", drop1 0.06, aT 1.04, aS 0.21, p_done 5.0, p_lo 2.4, p_hi 6.5,
fuel 1, nk 8, post 2, tab 3, smooth 1.1, kt_w 0.5, dt 2.8, pfloor 3.2, front 0.8, target 25.5, lam 1,
follow [limp, derate], writeback 1, shield 4.0, shield_hold 5,
keep_v 3.0, plan_v 10.0, dres 0, p_lo0 0.6, fw0 3.0, lap1_app 1, dt0 None, c0 2.0, end_rows 8
```

- The last row holds the settings added while tuning. Each one is described in a comment in the file.
- **end_rows:** on the last lap (lap ≥ total_laps), a non-protective block may not start when fewer than 8 rows, at the current speed, remain before the line.
  - The lap length is the longest lap distance seen on earlier laps.
  - The guard is causal: every generated and public stint ends at lap_distance ≈ 993.8 m on lap total_laps, as `merge_endcut.py` shows.

## (a) Official test.py, 5 public stints

Commands, run from `solution/`:

```
../.venv/Scripts/python.exe -W ignore ../test.py --strategy driver_mode_v2.py --data-dir "../Data for Algorithm" --plots-dir runs_local/merge_plots2 --json-out runs_local/merge_official2.json
../.venv/Scripts/python.exe -W ignore ../test.py --strategy team_submission.py --data-dir "../Data for Algorithm" --plots-dir runs_local/merge_plots_sub --json-out runs_local/merge_official_sub.json
```

**v2: weighted 75.34, all PASS. Submission: weighted 76.92, all PASS.** Stint weights are 1, 1, 1.2, 1.2, 1.1.

| stint | time (s), orig → v2 | end SoC (%), orig → v2 | min V (V), orig → v2 | max P (kW) | events | F1 | v2 score | submission score (events, F1) |
|---|---|---|---|---|---|---|---|---|
| ds1 | 1423.06 → 1425.43 | -1.84 → 23.17 | 386.92 → 432.75 | 51.3 | 367 | 0.373 | 72.61 | 73.65 (1647, 0.522) |
| ds2 | 1421.88 → 1424.12 | 29.81 → 38.00 | 438.49 → 446.78 | 45.3 | 14 | 0.379 | 80.02 | 80.44 (0, 0.349) |
| ds3 | 1422.20 → 1425.02 | 28.02 → 42.78 | 446.17 → 460.69 | 60.3 | 172 | 0.504 | 73.71 | 75.49 (1758, 0.784) |
| ds4 | 1422.01 → 1424.26 | 29.78 → 37.24 | 423.22 → 431.11 | 45.3 | 12 | 0.369 | 80.04 | 80.43 (0, 0.347) |
| ds5 | 1422.19 → 1424.95 | -2.39 → 19.68 | 315.15 → 423.62 | 49.68 | 375 | 0.450 | 70.22 | 74.40 (2203, 0.628) |

- The lowest voltage on any public stint is 423.62 V (ds5).
- The run before the end_rows fix (`runs_local/merge_official.json`) gave identical numbers.

### Score parts and rules on the public stints

Command: `../.venv/Scripts/python.exe -W ignore merge_pub.py '[{}]' "" 5 runs_local/merge_pub_final.json`. This is fastsim, and its totals equal test.py's on all 5 stints.

| stint | pace | energy | chatter | F1 pts | dt (s) | blocks/lap max (mean) | shortest block / gap (s) | protective breaks | cue rows by source |
|---|---|---|---|---|---|---|---|---|---|
| ds1 | 45 | 25 | 0 | 2.61 | 2.38 | 12 (11.5) | 0.545 / 0.630 | 0 | plan 5560, lap1 17, ext 10 |
| ds2 | 45 | 25 | 7.36 | 2.66 | 2.25 | 5 (3.6) | 0.585 / 1.400 | 0 | plan 3400, lap1 18, ext 9 |
| ds3 | 45 | 25 | 0.18 | 3.53 | 2.82 | 12 (7.0) | 0.584 / 0.594 | 0 | plan 6044, lap1 17, ext 10 |
| ds4 | 45 | 25 | 7.45 | 2.58 | 2.25 | 4 (3.5) | 0.552 / 0.643 | 0 | plan 3395, lap1 19, ext 9 |
| ds5 | 45 | 22.07 | 0 | 3.15 | 2.76 | 12 (11.6) | 0.545 / 0.613 | 0 | plan 5622, lap1 17, ext 10 |

There were no derate, shield or keep cue rows on any public stint.

### Driver rules on the official trace clock

Command: `../.venv/Scripts/python.exe -W ignore merge_official.py`. It uses test.py's own load_team_strategy, simulate_trace and evaluate_scenario, and writes `runs_local/merge_official_rules.json`. The copy from before the fix, `merge_official_rules_prefix.json`, is identical.

| stint | blocks | max blocks/lap | mean blocks/lap | shortest block (s) | shortest gap (s) | blocks < 0.5 s | gaps < 0.5 s | laps > 12 | block cut by stint end |
|---|---|---|---|---|---|---|---|---|---|
| ds1 | 253 | 12 | 11.5 | 0.545 | 0.630 | 0 | 0 | 0 | none |
| ds2 | 79 | 5 | 3.6 | 0.585 | 1.400 | 0 | 0 | 0 | none |
| ds3 | 153 | 12 | 7.0 | 0.584 | 0.594 | 0 | 0 | 0 | 2.84 s (fine) |
| ds4 | 78 | 4 | 3.5 | 0.552 | 0.643 | 0 | 0 | 0 | none |
| ds5 | 256 | 12 | 11.6 | 0.545 | 0.613 | 0 | 0 | 0 | none |

- The shortest row dt is 0.0909 s, so 6 rows are at least 0.545 s.
- **Reset check:** the same script runs ds1 and then ds5 in one module, and ds5 in a fresh module. The two are identical (`True`, 0 rows differ).
- test.py also reloads the module for every stint.

## (b) 150 generated stints, seeds 5300000-5300149, kind mix, paired against the submission

Commands, run from `solution/`:

```
../.venv/Scripts/python.exe -W ignore merge_gen.py 150 5300000 mix '{"sub":{},"v2base":{"v2":true}}' runs_local/merge_gen_b1_base.json 6
PG_PRIORITY=normal timeout 590 ../.venv/Scripts/python.exe -W ignore merge_gen.py 150 5300000 mix '{"final2":{"v2":true}}' runs_local/merge_gen_b1_final2.json 5 > runs_local/merge_gen_b1_final2.out 2>&1
../.venv/Scripts/python.exe -W ignore merge_gen.py sum runs_local/merge_gen_b1_base.json,runs_local/merge_gen_b1_final2.json > runs_local/merge_gen_b1_summary2.txt
../.venv/Scripts/python.exe -W ignore merge_xcheck.py runs_local/merge_gen_b1_final2.json final2
```

- **The `sub` rows** come from `merge_gen_b1_base.json`.
- **`v2base`** is driver_mode_v2 with the defaults it had before tuning. Those defaults equal these overrides on the current file, which I did not re-run that way:
  `{"v2":true,"keep_v":null,"plan_v":null,"c0":0,"p_lo0":null,"fw0":1.0,"lap1_app":0,"dres":0,"dt0":null,"end_rows":0}`
- **`final`**, run before the fix (`merge_gen_b1_final.json`, summary in `merge_gen_b1_summary.txt`), gave the same means, paired differences (±0.0001 in the SE) and parts as `final2`. The only differences are 10 end-cut blocks instead of 7, and 12 fewer cue rows.

### Results

| | submission | v2 untuned (v2base) | **v2 final** |
|---|---|---|---|
| mean (n 150) | 74.150 | 69.728 | **70.422** |
| mean, low-charge (n 79) | 73.215 | 69.046 | 68.440 |
| gate-failure stints | 0 | 0 | **0** |
| lowest min V (V) | 401.17 | 401.00 | **401.28** |
| lowest final SoC (%) | 18.84 | 13.47 | **13.23** |
| max power (kW) | 69.85 | 69.85 | 69.85 |
| dt q10 / q50 / q90 / max (s) | 2.19 / 2.92 / 4.39 / 9.73 | -3.32 / 2.68 / 5.78 / 10.09 | **1.87 / 2.80 / 6.55 / 10.78** |
| stints with dt > 3 s / > 10 s | 54 / 0 | 54 / 1 | 63 / 3 |
| events per stint | 1458.4 | 376.3 | 265.3 |
| pace / energy / chatter / F1 parts | 44.356 / 24.299 / 1.591 / 3.904 | 43.920 / 22.570 / 0.000 / 3.238 | 43.597 / 22.317 / 1.464 / 3.044 |
| max blocks in any lap (mean of per-stint max) | 85 (36.3) | 16 (11.61) | 17 (9.15) |
| shortest block / shortest gap (s) | 0.091 / 0.091 | 0.545 / 0.100 | 0.545 / 0.100 |
| stints with a block < 0.5 s / a gap < 0.5 s | 148 / 121 | 0 / 20 | 0 / 19 |
| laps with more than 12 blocks | 2410 | 31 | 20 |
| blocks cut by the stint end (any length) | 21 | 1 | 7, all ≥ 0.517 s |
| protective breaks (policy count) | n/a | short_gap 43, maxb 63, on 24 stints | short_gap 34, maxb 38, on 24 stints |

### Paired differences, v2 final minus submission

| subset | difference ± SE | worst / best | pace | energy | chatter | F1 | dt |
|---|---|---|---|---|---|---|---|
| ALL (n 150) | **-3.7282 ± 0.2078** | -9.18 / +2.87 | -0.759 | -1.982 | -0.128 | -0.859 | +0.370 |
| low-charge (n 79) | **-4.7752 ± 0.1496** | -8.67 / -1.36 | -1.281 | -2.401 | 0 | -1.094 | +1.045 |
| base ≥ 0 (n 71) | -2.5633 ± 0.3601 | -9.18 / +2.87 | -0.178 | -1.517 | -0.270 | -0.599 | -0.382 |

- **By kind:** composite (n 39) -2.999, endgame (n 75) -4.875, single (n 36) -2.130.
- **Untuned v2base against the submission:** -4.4219 ± 0.1888 overall, -4.1698 ± 0.1622 on low-charge stints, -4.7023 ± 0.3544 on base ≥ 0.
  - Tuning gained +0.69 overall and +2.14 on base ≥ 0.
  - It lost 0.61 on low-charge stints.
- **Worst stints:**
  - composite: 5300032 (64.25 vs 73.43, energy 15.81, dt 0.31); 5300013 (63.66 vs 72.59); 5300049 (63.79 vs 72.40);
  - endgame: 5300090 (65.07 vs 73.74, dt 8.46); 5300122 (63.36 vs 71.74, dt 9.59);
  - single: 5300083 (65.03 vs 72.66).
- **Stints where v2 fails a gate and the submission passes:** none.
- **Cross-check (`merge_xcheck.py`):**
  - 126 stints have no protective flag. They have 0 short blocks, 0 short gaps, 0 laps over 12, and at most 12 blocks per lap.
  - The other 24 stints hold all of the checker's 25 short gaps and 20 laps over 12. The policy flagged 34 short-gap starts and 38 over-cap starts there, so the counts are consistent and no stint has an unexplained violation.
  - Cue rows by source: plan 838495, lap1 2877, derate 2359, ext 1475, shield 129, keep 18, end_skip 12.
  - cand_v10's lam_e was 0 (energy does not count) on 75 stints.

## (c) Fresh batch of 150, seeds 5310000-5310149, final setting only

Commands, run from `solution/` (about 6-9.5 min with 6 workers):

```
PG_PRIORITY=normal timeout 590 ../.venv/Scripts/python.exe -W ignore merge_gen.py 150 5310000 mix '{"sub":{},"final":{"v2":true}}' runs_local/merge_gen_b2_final.json 6 > runs_local/merge_gen_b2_final.out 2>&1
PG_PRIORITY=normal timeout 590 ../.venv/Scripts/python.exe -W ignore merge_gen.py 150 5310000 mix '{"final2":{"v2":true}}' runs_local/merge_gen_b2_final2.json 6 > runs_local/merge_gen_b2_final2.out 2>&1
../.venv/Scripts/python.exe -W ignore merge_gen.py sum runs_local/merge_gen_b2_final.json,runs_local/merge_gen_b2_final2.json > runs_local/merge_gen_b2_summary2.txt
../.venv/Scripts/python.exe -W ignore merge_xcheck.py runs_local/merge_gen_b2_final2.json final2
```

- The first command gives the submission rows plus `final` from before the fix (`merge_gen_b2_summary.txt`).
- The second runs the fixed file. The two give the same means and paired differences.
- The table shows `final2`.

### Results

| | submission | **v2 final** |
|---|---|---|
| mean (n 150) | 74.217 | **70.951** |
| mean, low-charge (n 65) | 72.674 | 67.940 |
| gate-failure stints | 0 | **0** |
| lowest min V (V) | 400.81 | **399.86** (1 stint under 400, 0 under 396) |
| lowest final SoC (%) | 18.18 | **13.10** |
| max power (kW) | 75.00 | 75.00 (gate is > 75.1) |
| dt q10 / q50 / q90 / max (s) | 2.04 / 2.89 / 4.21 / 10.43 | **1.86 / 2.78 / 6.78 / 14.05** |
| stints with dt > 3 s / > 10 s | 51 / 1 | 60 / 5 |
| events per stint | 1226.4 | 230.2 |
| pace / energy / chatter / F1 parts | 44.322 / 23.627 / 2.563 / 3.705 | 43.505 / 22.267 / 2.118 / 3.061 |
| max blocks in any lap (mean of per-stint max) | 85 (31.0) | 16 (8.38) |
| shortest block / shortest gap (s) | 0.091 / 0.091 | 0.545 / 0.107 |
| stints with a block < 0.5 s / a gap < 0.5 s | 149 / 103 | 0 / 20 |
| laps with more than 12 blocks | 2009 | 16 |
| blocks cut by the stint end | 16 | 8: three of 0.12 s, all started by the derate follow on the very last row; none started by the planner is under 0.5 s |
| protective breaks (policy count) | n/a | short_gap 28, maxb 30, on 23 stints |

### Paired differences, v2 final minus submission

| subset | difference ± SE | worst / best | pace | energy | chatter | F1 | dt |
|---|---|---|---|---|---|---|---|
| ALL (n 150) | **-3.2660 ± 0.2298** | -9.10 / +4.62 | -0.817 | -1.360 | -0.445 | -0.644 | +0.416 |
| low-charge (n 65) | **-4.7348 ± 0.1985** | -9.10 / -1.86 | -1.547 | -2.088 | 0 | -1.100 | +1.314 |
| base ≥ 0 (n 85) | -2.1429 ± 0.3281 | -9.05 / +4.62 | -0.260 | -0.803 | -0.785 | -0.295 | -0.271 |

- **By kind:** composite (n 57) -2.056, endgame (n 55) -4.955, single (n 38) -2.636.
- **Worst stints:**
  - endgame: 5310049 (60.41 vs 69.34, dt 11.75); 5310107 (65.67 vs 74.77, dt 8.17);
  - composite: 5310109 (61.71 vs 70.61, energy 13.33); 5310020 (62.88 vs 71.39); 5310132 (64.95 vs 74.01); 5310131 (64.21 vs 72.69).
- **Stints where v2 fails a gate and the submission passes:** none.
- **Cross-check:**
  - 127 stints have no protective flag. They have 0 short blocks, 0 short gaps, 0 laps over 12, and at most 12 blocks per lap.
  - The 23 flagged stints hold the checker's 22 short gaps and 16 laps over 12, against 28 short-gap and 30 over-cap flagged protective starts. The counts are consistent.
  - Cue rows by source: plan 808984, lap1 2854, derate 2725, ext 1448, shield 117, keep 22, end_skip 8.
  - Energy did not count (lam_e 0) on 85 stints.

## Equivalence checks

| check | command | result |
|---|---|---|
| run-length DP against dm_edges.viterbi_min (c = 0) | `merge_check_planner.py` | 300 random cases: objective max \|diff\| 0, identical cues 300/300. Budget planner: 108 (lap, price) cases, identical cues 106/108, value-sum max diff 2.8e-17; I infer the 2 that differ are equal-value ties. New 1.54 s for 12 laps × 35 prices, old 26.68 s for 108 plans |
| DP with switch cost c > 0 against viterbi_min | `merge_check_c.py` | 300 cases: objective max \|diff\| 0, identical cues 300/300 |
| v2 with constant price, all extras and protection off, energy off, against the dm_edges results | see the command below | ds1 at p 3.1: 72.59, 365 events, shortest block 0.545 s, shortest gap 0.630 s. ds5 at p 2.4: 71.12, 371 events, 0.545 / 0.599 s. These equal the dm_edges numbers (72.59 / 71.12). Only totals and event counts were compared, not cue by cue |
| fastsim against test.py | official run against merge_pub_final | totals equal on all 5 stints |

Parity command, run from `solution/`:

```
../.venv/Scripts/python.exe -W ignore merge_pub.py '[{"ctl":"const","lap1":"none","p":3.1,"lam":0,"keep_v":null,"plan_v":null,"c0":0,"p_lo0":null,"fw0":1.0,"lap1_app":0,"end_rows":0,"follow":[],"writeback":0,"shield":null,"_only":["ds1_unmanaged"]},{"ctl":"const","lap1":"none","p":2.4,"lam":0,"keep_v":null,"plan_v":null,"c0":0,"p_lo0":null,"fw0":1.0,"lap1_app":0,"end_rows":0,"follow":[],"writeback":0,"shield":null,"_only":["ds5_time_optimal"]}]' "" 4 runs_local/merge_pub_parity.json
```

With follow, writeback and shield left on, the same settings give 71.52 and 68.00. The difference comes from the protection layer.

## What was tried

Tuning set: seeds 5320000-5320099, kind mix, submission mean 73.264. All differences are paired against the submission.

| run | variant | paired diff | note |
|---|---|---|---|
| t1 | base (untuned defaults) | -4.190 | |
| t1 | k3 (keep_v 3) | -4.188 | |
| t1 | p6 (plan_v 6) | -4.222 | |
| t1 | k3p6 | -4.230 | |
| t1 | k3p10 | -4.247 | protective breaks fall from 123 to 50 |
| t2 | k3p10 + dres 2 | -4.305 | |
| t2 | k6p10 + dres 2 | -4.304 | |
| t2 | k6p10 + dres 1 | -4.280 | |
| t3 | A / B / C (c0 2, p_lo0 0.6, fw0 3 / 2, lap1_app) | -5.88 / -6.13 / -5.71 | bug, see below |
| t4 | base2 = k3p10 after the bug fix | -4.221 | |
| t4 | **A2 = k3p10 + c0 2 + p_lo0 0.6 + fw0 3 + lap1_app 1 (FINAL)** | **-3.725 ± 0.254** | low-charge -4.529, base ≥ 0 -2.569 |
| t4 | D2 (c0 2, fw0 2, no p_lo0) | -3.969 | |
| t5 | E (A2 + dt0 0) | -3.778 | |
| t5 | F (A2 + dt0 1) | -3.746 | |
| t5 | G (A2 without lap1_app, dt0 0) | -3.766 | |
| t6 | H (A2 without lap1_app, dt0 -1) | -3.795 | |
| t6 | I (fw0 2, dt0 0, no lap1_app) | -3.752 | |
| t6 | J (A2 + dt0 -1) | -3.835 | |

- **Commands:**
  - `merge_gen.py 100 5320000 mix '<variants json>' runs_local/merge_tune_tN.json 6`, then `merge_gen.py sum runs_local/merge_tune_tN.json`;
  - the exact variant json for each run is stored in the output file under "variants".
- **Public weighted scores (fastsim, `merge_pub.py`) for the candidates:**
  - fw0 3: 75.089;
  - + dt0 0: 74.849;
  - fw0 2, dt0 0: 74.823;
  - fw0 3, dt0 1, lap1_app: 75.101;
  - **fw0 3, lap1_app (final): 75.339**.
- **Out of sample:** the setting was chosen on the tuning seeds plus the public stints. Batches (b) and (c) are out of sample.
- **end_rows** was added after the final choice, and its value 8 was not tuned. It changed no mean at 3 decimals.
- **Bug found by t3:** price smoothing carried the low lam0 price (0.6) into laps where energy counts, which pushed dt up to 18.7 s. Fix: smoothing is skipped when lam changes between laps.
- **Time model check:** on 48 lam = 1 public laps, the predicted Δt averaged 0.133 s and the booked Δt 0.166 s (residual sd 0.325, slope 0.73). aT and aS were not refit because the noise is too large to show a clear slope error.

## Not verified / known issues

1. **Protective rule breaks remain on about 16 % of generated stints** (24 and 23 of 150).
   - Counts: short gaps 34 / 28 and starts over the 12 cap 38 / 30.
   - All of them come from cand_v10's derate follow or the shield, and all are counted.
   - I did not check whether each break was strictly needed to pass a gate.
   - I did not match violations to flagged rows one by one; the match is per-stint counts.
2. **Derate-follow cues on the very last row** make 3 blocks of 0.12 s that the stint end cuts (5310002, 5310060, 5310081). The end guard deliberately does not block protective cues.
3. **Low-charge stints got worse with tuning:** -4.78 against -4.17 for untuned v2 on batch 1. The chatter mode (c0, p_lo0, fw0 on laps where energy does not count) trusts cand_v10's lam_e projection, which is fooled early on composite and endgame stints.
4. **Untested or conservative choices:**
   - aT and aS were not refit.
   - The c > 0 seam rule (k0 = 2 when a lap starts inside an approach) is conservative and was not tested on its own.
   - dt0 is None, so laps where energy does not count may spend time early.
   - end_rows assumes the stint ends at the line of lap total_laps. That holds for every stint run here and is not known for other data.
5. **The hidden composite stint was not run**; it is not in the data folder.
6. **How easy the cues are to follow** was checked only through blocks per lap, shortest block and shortest gap. Nothing else was checked.
7. **The submission scores higher than v2 overall:** +1.58 weighted on the public stints and +3.3 to +3.7 per stint on generated stints. v2 meets the driver rules; it does not score better.

## Files (all new; no existing file was modified)

- `solution/driver_mode_v2.py`: the strategy.
- `solution/merge_lib.py`: fresh_v2, rules checker, runner.
- `solution/merge_pub.py`: public stints with fastsim.
- `solution/merge_gen.py`: generated batches and the `sum` summary.
- `solution/merge_official.py`: rules on the official trace, plus the reset check.
- `solution/merge_check_planner.py`, `solution/merge_check_c.py`: planner equivalence checks.
- `solution/merge_diag.py`: protective-break log for chosen seeds.
- `solution/merge_xcheck.py`: checker violations against policy flags, and the clean-stint rule check.
- `solution/merge_endcut.py`: cue source of a block cut by the stint end, and the end-of-stint telemetry.
- **Outputs in `solution/runs_local/`:**
  - official runs: merge_official.json (before the fix), merge_official2.json, merge_official_sub.json/.out, merge_official_rules.json, merge_official_rules_prefix.json, merge_plots/, merge_plots2/, merge_plots_sub/;
  - public fastsim runs: merge_pub_r1.json, merge_pub_r2.json, merge_pub_final.json, merge_pub_parity.json;
  - batch 1: merge_gen_b1_base.json, merge_gen_b1_final.json/.out, merge_gen_b1_final2.json/.out, merge_gen_b1_summary.txt, merge_gen_b1_summary2.txt;
  - batch 2: merge_gen_b2_final.json/.out, merge_gen_b2_final2.json/.out, merge_gen_b2_summary.txt, merge_gen_b2_summary2.txt;
  - tuning: merge_tune_t1…t6.json/.out;
  - smoke test: merge_smoke.json.
