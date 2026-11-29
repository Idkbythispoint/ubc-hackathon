# agent_gen: driver-mode prototype on generated stints (gates first)

## Summary
- **Gates.** Driver mode as in `driver_mode.py` (cue replaced, cand_v10 only for row values) fails the voltage gate where the submission passes: 3 of 150 stints at p 2.8, 10 at p 3.2, 0 at p 2.4. These are 10 distinct stints; the 3 at p 2.8 are among the 10 at p 3.2. All are voltage failures. No variant failed the SoC gate or the power gate (maximum power 69.85 kW everywhere), and cand_v10's "limp" cue never fired.
- **Two causes, both measured:**
  1. The planner drops cand_v10's "derate" cue.
  2. cand_v10's power calibration is fed the wrong cue. `k_pow` and `k_fast` learn only on rows its own `prev_coast` says were driven, so the rows the planner coasted are booked as driven. `k_pow` sinks (to 0.82–0.83 near the min-V rows, 0.65 at the clamp), the shield becomes optimistic, and the margin stays thin even once derate is followed.
- **Fix that works**, cfg `follow ["limp","derate"]` + `writeback 1` + `shield 4.0`:
  - `follow`: pass through cand_v10's derate and limp cues.
  - `writeback`: write the applied coast flag back into cand_v10.
  - `shield`: an own copy of cand_v10's voltage-derate check, run on the planner's cue. With writeback, cand_v10's own cue is "row" on the dangerous rows, so its shield does not run.
- **Results with that fix:** 0 fails; lowest voltage 400.09 / 402.46 / 405.31 V at p 3.2 / 2.8 / 2.4, against 401.17 V for the submission.
  - Paired against the submission: −9.251 ± 0.329 (p 3.2), −9.863 ± 0.515 (p 2.8), −14.530 ± 0.707 (p 2.4) over 150 stints.
  - Low-charge only: −9.114 ± 0.326 / −9.262 ± 0.578 / −15.716 ± 0.780.
- **What still costs points:** with one fixed price, the driver mode is still about 9 points below the submission on generated stints. The losses are:
  - time on part of the stints (dt up to 19.5 / 23.3 s at p 3.2 / 2.8 with the fix);
  - energy (−4.3 at p 3.2);
  - the submission's chatter score on base ≥ 0 stints (−3.3);
  - F1 (−0.9).
  Events stay at about 270 per stint against the budget of 176, so chatter is about 0.

## What was built
- `solution/dm_gen.py` (new). `make_dm(cfg)` gives the planner of `driver_mode.py` as a fastsim step function: the same planner code, with cand_v10 underneath, `_rowval` wrapped, `viterbi_exact` per lap, slack/drop replay and `match` lap memory.
- Fastsim passes every telemetry key the planner reads (`lap`, `lap_distance_m`, `throttle_pct`, `brake_pct`, and `total_laps` = logged laps for the F1 row value), and the track row has `dist_to_next_brake_m`. No adaptation was needed.
- Options (all off by default, so the default reproduces `driver_mode.py`):

  | option | effect |
  |---|---|
  | `follow` | list of cand_v10 `cue_reason` values whose cue is OR-ed into the planner cue |
  | `writeback` | 1: after each step set `cand_v10._POLICY.prev_coast` = cue applied and thr > 5 and brk ≤ 1; 2: also `prev_out` (not run) |
  | `shield` | volts; own copy of cand_v10 lines 1325–1378 (with `cur_hold` 1 and `cur_ramp` 0 as in its CONFIG): v_pred from `max(r_est, r_now)·r_factor`, `p_raw·max(k_pow, k_fast)·1.04/1.10`, `p_ub` at a lap seam, +1.8 kW; cue held 5 ticks below 392 + shield V; runs only when the planner cue is 0, thr > 5 and brk ≤ 1 |
  | `strat_cfg` | CONFIG overrides for cand_v10 underneath |

- Modes:
  - `dm_gen.py <n> <seed0> mix '<json variants>' <out.json> 4`: run a paired batch.
  - `dm_gen.py sum files`: merge chunk files and print the summary.
  - `dm_gen.py stats files '<pairs>'`: near misses, dt quantiles, per-kind means, failing seeds, fix cost.
  - `dm_gen.py pub '<cfgs>'`: the five public stints.
- The pool is capped at 4. I set `PG_PRIORITY=normal`, so jobs did not run at the high priority that is `paired_gen.low()`'s default.

## Parity of the port (fastsim vs the official driver_mode.py result file)
Command, from solution/:
```
D='"c":0.02,"slack":20.0,"drop":9.9,"match":6'
../.venv/Scripts/python.exe -W ignore dm_gen.py pub "[{\"p\":2.8,$D},{\"p\":3.0,$D}, ...]"
```
| stint | p | dm_gen (fastsim) | driver_mode_ds1_ds5.json (official test.py) |
|---|---|---|---|
| ds1 | 2.8 | 68.063 (340 events, F1 0.3892) | 68.06 (340, 0.389) |
| ds1 | 3.0 | 70.230 | 70.23 |
| ds5 | 2.8 | 64.206 | 64.21 |
| ds5 | 3.0 | 62.895 | 62.89 |

The two agree exactly. A stint takes about 1.5 s.

## Runs
All runs use seeds 5300000–5300149 (kind mix: 75 endgame, 39 composite, 36 single; 79 low-charge, base_soc < 0), Pool(4), and the fixed setting c 0.02, slack 20, drop 9.9, match 6. `sub` = `harness.fresh()` = the submission.
```
cd solution; export PG_PRIORITY=normal
../.venv/Scripts/python.exe -W ignore dm_gen.py 50 5300000 mix '<sub,dm28,dm24,dm32,dm28f>' runs_local/dm_gen_a.json 4
../.venv/Scripts/python.exe -W ignore dm_gen.py 100 5300050 mix "$(cat runs_local/dm_gen_variants.json)" runs_local/dm_gen_bc.json 4
../.venv/Scripts/python.exe -W ignore dm_gen.py 50 5300000 mix '<sub,dm24f,dm32f>' runs_local/dm_gen_a2.json 4
../.venv/Scripts/python.exe -W ignore dm_gen.py sum runs_local/dm_gen_bc.json,runs_local/dm_gen_a.json,runs_local/dm_gen_a2.json
../.venv/Scripts/python.exe -W ignore dm_gen.py 150 5300000 mix '<sub,dm28f8,dm32f8>' runs_local/dm_gen_m8.json 4
../.venv/Scripts/python.exe -W ignore dm_gen.py 150 5300000 mix "$(cat runs_local/dm_gen_variants_wb.json)" runs_local/dm_gen_wb.json 4
../.venv/Scripts/python.exe -W ignore dm_gen.py 150 5300000 mix "$(cat runs_local/dm_gen_variants_ws.json)" runs_local/dm_gen_ws.json 4
../.venv/Scripts/python.exe -W ignore dm_gen.py stats <all six files> '<pairs>'
```
- Every `dm_gen_*.json` stores its own `variants` dict with the exact cfgs.
- Variant suffixes:

  | suffix | meaning |
  |---|---|
  | `dmXX` | p X.X |
  | `f` | follow limp+derate |
  | `f8` | f + `strat_cfg {"v_guard_margin": 8}` |
  | `w` | writeback 1 |
  | `fw` | f + w |
  | `ws` | f + writeback 1 + shield 4.0 |

## Results, 150 stints
Score parts are means. "Events" is the mean number of chatter events per stint. Min V and min final SoC are the lowest over the 150 stints.

| variant | mean | low-charge mean | fails | min V | min final SoC | minV <396 / <400 | events | pace | energy | chatter | F1 pts | blocks/lap |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sub | **74.150** | 73.215 | 0 | 401.17 | 18.84 | 0 / 0 | 1458.4 | 44.356 | 24.299 | 1.591 | 3.904 | 36.3 |
| dm24 | 59.123 | 57.814 | 0 | 398.80 | 15.52 | 0 / 2 | 246.7 | 31.127 | 24.216 | 0.403 | 3.377 | 8.6 |
| dm28 | 60.061 | 58.483 | **3 volt** | 388.97 | 10.08 | 7 / 13 | 253.5 | 36.398 | 21.691 | 0.167 | 3.158 | 8.7 |
| dm32 | 57.523 | 52.853 | **10 volt** | 373.96 | 6.89 | 17 / 24 | 256.3 | 38.798 | 19.784 | 0.122 | 3.034 | 8.8 |
| dm24f | 59.051 | 57.677 | 0 | 401.85 | 15.52 | 0 / 0 | 247.3 | 31.053 | 24.216 | 0.403 | 3.378 | 8.6 |
| dm28f | 61.313 | 60.855 | 0 | 395.98 | 10.08 | 1 / 7 | 256.2 | 36.076 | 21.903 | 0.167 | 3.167 | 8.8 |
| dm32f | 62.067 | 61.490 | 0 | 393.47 | 7.38 | 2 / 13 | 261.5 | 38.497 | 20.399 | 0.119 | 3.052 | 8.9 |
| dm28f8 | 61.257 | 60.724 | 0 | 396.06 | 10.08 | 0 / 5 | 257.9 | 35.902 | 22.016 | 0.167 | 3.172 | 8.8 |
| dm32f8 | 62.089 | 61.494 | 0 | 394.35 | 8.08 | 1 / 9 | 263.6 | 38.261 | 20.649 | 0.118 | 3.061 | 8.9 |
| dm32w | 59.300 | 53.449 | **13 volt** | 372.17 | 6.85 | 17 / 29 | 269.5 | 42.361 | 19.484 | 0.010 | 2.981 | 9.2 |
| dm32fw | 60.333 | 55.444 | **10 volt** | 373.42 | 6.85 | 12 / 23 | 271.3 | 42.091 | 19.581 | 0.010 | 2.986 | 9.2 |
| dm28fw | 64.288 | 63.962 | 0 | 397.08 | 10.10 | 0 / 5 | 270.9 | 38.993 | 22.115 | 0.030 | 3.150 | 9.2 |
| **dm24ws** | 59.620 | 57.500 | 0 | 405.31 | 16.83 | 0 / 0 | 267.3 | 31.739 | 24.430 | 0.045 | 3.406 | 9.2 |
| **dm28ws** | 64.287 | 63.953 | 0 | 402.46 | 10.10 | 0 / 0 | 271.2 | 38.947 | 22.158 | 0.030 | 3.152 | 9.3 |
| **dm32ws** | **64.899** | **64.101** | 0 | 400.09 | 7.04 | 0 / 0 | 274.2 | 41.861 | 20.028 | 0.010 | 3.000 | 9.3 |

### Paired difference vs the submission (mean ± standard error)
| variant | ALL (n 150) | low-charge (n 79) | base ≥ 0 (n 71) | both pass |
|---|---|---|---|---|
| dm24 | −15.027 ± 0.985 | −15.402 ± 1.264 | −14.611 ± 1.541 | all |
| dm28 | −14.089 ± 1.133 | −14.732 ± 1.816 | −13.374 ± 1.290 | −12.917 ± 0.930 (147) |
| dm32 | −16.627 ± 1.406 | −20.363 ± 2.438 | −12.470 ± 1.022 | −12.605 ± 0.722 (140) |
| dm24f | −15.099 ± 0.983 | −15.538 ± 1.258 | −14.611 ± 1.541 | all |
| dm28f | −12.837 ± 0.914 | −12.361 ± 1.296 | −13.367 ± 1.290 | all |
| dm32f | −12.083 ± 0.693 | −11.726 ± 0.942 | −12.481 ± 1.027 | all |
| dm28f8 | −12.893 ± 0.912 | −12.491 ± 1.291 | −13.340 ± 1.291 | all |
| dm32f8 | −12.061 ± 0.694 | −11.721 ± 0.941 | −12.439 ± 1.031 | all |
| dm32w | −14.850 ± 1.492 | −19.766 ± 2.670 | −9.380 ± 0.595 | −9.370 ± 0.341 (137) |
| dm32fw | −13.817 ± 1.346 | −17.772 ± 2.422 | −9.417 ± 0.597 | −9.555 ± 0.347 (140) |
| dm28fw | −9.862 ± 0.515 | −9.254 ± 0.578 | −10.538 ± 0.876 | all |
| dm24ws | −14.530 ± 0.707 | −15.716 ± 0.780 | −13.210 ± 1.202 | all |
| dm28ws | −9.863 ± 0.515 | −9.262 ± 0.578 | −10.531 ± 0.876 | all |
| **dm32ws** | **−9.251 ± 0.329** | **−9.114 ± 0.326** | −9.403 ± 0.595 | all |

Part differences vs sub:

| variant | stints | pace | energy | chatter | F1 | dt | events |
|---|---|---|---|---|---|---|---|
| dm32ws | all 150 | −2.494 | −4.272 | −1.582 | −0.903 | −0.07 s | −1184 |
| dm32ws | low-charge | −2.040 | −5.815 | 0.000 | −1.259 | +0.48 s | — |
| dm28ws | all 150 | −5.409 | −2.141 | −1.562 | −0.752 | +2.73 s | — |

Per stint kind (mean total):

| variant | composite | endgame | single |
|---|---|---|---|
| sub | 72.94 | 73.03 | 77.79 |
| dm32ws | 63.57 | 64.07 | 68.06 |
| dm28ws | 62.10 | 63.88 | 67.49 |

dt quantiles (10/50/90/max, s):

| variant | 10 % | 50 % | 90 % | max | stints dt > 3 s | stints dt > 10 s |
|---|---|---|---|---|---|---|
| sub | 2.19 | 2.92 | 4.39 | 9.73 | 54 | 0 |
| dm32ws | −2.07 | 1.60 | 11.37 | 19.52 | 56 | 18 |
| dm28ws | −1.06 | 3.83 | 16.76 | 23.25 | 91 | 34 |
| dm28f (no writeback) | −1.27 | 3.68 | 27.65 | 60.28 | 87 | 38 |

### Fix cost / gain (b − a, on the stints where a passed; from `stats`)
| step | difference | events per stint | totals on the stints a failed |
|---|---|---|---|
| dm24 → dm24f | −0.072 ± 0.026 (150) | +0.57 | — |
| dm28 → dm28f | −0.053 ± 0.044 (147) | +2.12 | 3 stints: 0 → mean 65.21 |
| dm32 → dm32f | +0.167 ± 0.054 (140) | +2.75 | 10 stints: 0 → mean 65.82 |
| dm28f → dm28f8 (guard margin 8 V) | −0.056 ± 0.036 | — | — |
| dm32f → dm32f8 (guard margin 8 V) | +0.022 ± 0.033 | — | — |
| dm28f → dm28ws | **+2.974 ± 0.542** (150) | +14.9 | — |
| dm32f → dm32ws | **+2.832 ± 0.518** (150) | +12.7 | — |
| dm24f → dm24ws | +0.569 ± 0.506 | +20.0 | — |
| dm32fw → dm32ws (adding the shield) | +0.088 ± 0.032 (140) | +1.28 | 10 stints: 0 → mean 67.26 |
| dm28fw → dm28ws (adding the shield) | −0.001 ± 0.011 | — | — |

Most of the score gain comes from writeback: the row values and price bookkeeping underneath become right, so dt drops. The shield makes writeback safe.

### Public stints with the fix (`dm_gen.py pub`, fastsim, exact vs test.py by the parity above)
| cfg | ds1 | ds2 | ds3 | ds4 | ds5 |
|---|---|---|---|---|---|
| plain p 2.8 | 68.063 | 72.941 | 45.860 | 72.970 | 64.206 |
| plain p 3.0 | 70.230 | 72.874 | 41.242 | 72.934 | 62.895 |
| ws p 2.8 | 67.023 | 72.970 | 45.998 | 73.009 | 66.689 |
| ws p 3.0 | 69.250 | 72.910 | 53.056 | 72.980 | 62.736 |
| ws p 3.2 | 72.187 | 72.871 | 57.267 | 72.922 | 61.621 |
| submission (official) | 73.65 | 80.44 | 75.49 | 80.43 | 74.40 |

There are no public gate failures; the lowest public voltage is 412.31 V. The comparison with the submission is at a fixed p. The earlier "price of a drivable cue" of 1.2 (ds1) / 5.6 (ds5) used a price picked per stint in hindsight. At fixed p 2.8 the plain driver mode is 5.6 below the submission on ds1 and 10.2 below on ds5.

## Why the gate failures happen (row dumps of seeds 5300010, 5300149, 5300048)
- **Where they happen:**
  - All 10 failing stints at p 3.2 are endgame stints except one single stint (5300066).
  - The lowest voltage falls on lap 22, except lap 20 for seed 5300149.
  - Final SoC is 9.3–14.1 % on nine stints and 31.65 % on seed 5300048.
  - The submission's min V on the same stints is 402–405 V.
- **Without writeback:** on the rows where the voltage sinks, cand_v10's own output is `lift_cue 1, cue_reason "derate"`, and the planner replaces it with 0.
  - Seed 5300149 at p 3.2: 174 rows below 395 V, all with planner cue 0, 169 of them "derate". Simulated voltage 383.56 V at 59.3 kW.
  - Seed 5300010: 138 rows below 395 V, 136 of them "derate". Simulated voltage 373.96 V at 52 kW, SoC 9.9 %.
  - `follow` removes these failures. But the lowest voltage stays at 393.47 V (dm32f). On that row both the planner and cand_v10 say 0, and cand_v10's shield judged it safe.
  - At that point cand_v10's `k_pow` was 0.83 and `k_fast` 0.85; over the stint `k_pow` averaged 0.956 with a minimum of 0.65. Raising `v_guard_margin` from 4 to 8 V moves the minimum by less than 1 V.
- **Cause of the low calibration** (cand_v10 lines 940–955): the `k_pow`/`k_fast` update runs only if its own `prev_coast` is False. Without writeback, rows the planner coasted, booking about 0.15 kW, are taken as driven rows with the logged power, and the calibration sinks.
- **With writeback** (`dm32w`/`dm32fw`): `k_pow` is about 1.00–1.13 near the minimum and the time loss shrinks a lot. But the failures come back: 13 without follow, 10 with follow.
  - On the rows below 395 V, cand_v10's own cue is now "row" (row mode, its cue on), in 134/134 rows for seed 5300010 and 78/78 for seed 5300149.
  - Its shield (line 1325, `... and not out`) does not run when its own cue is on, so nothing protects the planner's 0.
  - This is the blind spot. Without writeback it did not show up: on the failing rows cand_v10's own cue was the derate. I did not isolate why its own row cue was off there without writeback.
- **Own shield on the planner's cue** (`shield 4.0`): 0 failures at all three prices. The lowest voltage is 400.09–405.31 V, the same level as the submission's 401.17 V.

## Not done / not checked
- No per-lap price control or energy cap, so the remaining −9 is for one fixed p for all stints. I did not inspect the worst ws stints (−20 to −30). The worst dm28f stints (−42 to −46) were over-coasting:
  - composite stints with base SoC 48–51 %, where energy is full without any cue, dt 31–33 s;
  - endgame stints that finish at 45–63 % SoC, dt 31–42 s.
- `writeback 2` (also `prev_out`) was not run.
- No hidden-type stint and no official-scorer run on generated stints. Fastsim is exact on public stints, as the parity table shows.
- I did not search the public settings again with the fix. At the same p (table above) the fix changes:
  - ds1: −1.04 (p 2.8) and −0.98 (p 3.0);
  - ds5: +2.48 and −0.16;
  - ds3: +0.14 and +11.81;
  - ds2 and ds4: within ±0.05.
- None of the forbidden files were modified. New files:
  - `solution/dm_gen.py`
  - `runs_local/dm_gen_{a,a2,bc,m8,wb,ws}.json`
  - `runs_local/dm_gen_variants{,_wb,_ws}.json`
  - this report
