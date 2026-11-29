# agent_price: causal per-lap price control for the few-block driver mode

Research prototype only. The submission is unchanged, and no protected file was modified. The only new files are `solution/dm_price.py` and `solution/runs_local/dm_price_*.json` (the raw results of every run below, with per-lap logs), plus this report.

## Result

With one setting for every stint, and no per-stint choice, the causal controller scores **ds1 72.72, ds5 68.94 and ds3 73.25**. The targets were 72.47 and 68.78, which used a hindsight constant price picked per stint.

- **The ds1 margin (+0.25) depends on two settings.**
  - It holds for the horizon factor `front` 0.7 to 0.9 (72.69-72.72), but not for front 1.0 (71.77, `ctl10` cfg 0) or without the fuel horizon (69.48).
  - That factor was effectively tuned to ds1's savings collapse near lap 17, and ds1 is the only stint that tests it.
  - Across the other one-at-a-time changes ds1 stays at 72.53 to 72.74.
- **The ds5 margin (+0.16) is fragile.** The neighbouring settings give 67.78 to 69.19, and 7 of the 17 that were tried fall below 68.78, with one more tying it (sensitivity table below).
- **Everything was selected on these same three stints**, including the time-model coefficients. These are in-sample numbers, not tested on generated or hidden stints.

Best setting (official scorer, `test.py` through `evaluate_scenario`):

```
{"c":0.02,"slack":20,"match":6,"p":3.0,"fix":1,"ctl":"lap","drop":0.3,"drop1":0.06,"aT":1.04,"aS":0.21,"p_done":5.0,"p_hi":6.5,
 "fuel":1,"nk":8,"p_lo":2.4,"post":2,"tab":3,"lap1":"latch","p1":6.0,"smooth":1.1,"kt_w":0.5,"dt":2.8,"pfloor":3.2,"front":0.8}
```

Command (from `solution`), which writes `runs_local/dm_price_best.json`:

```
../.venv/Scripts/python.exe -W ignore dm_price.py ds1_unmanaged,ds2_lift_coast,ds3_hard_push,ds4_noisy_ir,ds5_time_optimal 4 '[<setting above>]' best
```

Every run in this report used the same form, `dm_price.py <stints> 4 '<json list of settings>' <tag>`. Each `runs_local/dm_price_<tag>.json` stores the exact setting with each result.

| stint | total | pace | energy | ergonomics | chatter events | blocks / lap | median block | blocks < 0.5 s | F1 | saved % / time lost s (scorer) | min V |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ds1 | **72.72** | 45.00 | 25.00 | 2.72 | 400 | 12.55 | 1.50 s | 31 | 0.388 | 25.64 / 2.80 | 433.6 |
| ds5 | **68.94** | 45.00 | 20.88 | 3.06 | 338 | 10.95 | 1.97 s | 11 | 0.438 | 20.88 / 2.84 | 422.4 |
| ds3 | **73.25** | 45.00 | 25.00 | 3.25 | 283 | 9.82 | 1.97 s | 12 | 0.465 | 13.71 / 1.59 | 459.8 |
| ds2 (info) | 72.67 | 45.00 | 25.00 | 2.67 | 220 | 8.09 | 1.66 s | 9 | 0.382 | 6.71 / -3.17 | 445.4 |
| ds4 (info) | 72.55 | 45.00 | 25.00 | 2.55 | 205 | 7.77 | 1.66 s | 12 | 0.365 | 6.53 / -2.72 | 430.2 |

- All five stints pass the gates. The chatter part is 0 everywhere, since events exceed the 176 budget, so ergonomics is 7 × F1.
- ds2 and ds4 are far below the submission's 80.44 / 80.43. That is the few-block mode's chatter and F1 loss, not something the price controls.
- For comparison, the baselines reproduced exactly with this file (`dm_price_repro_final.json`):
  - ds1: 72.47 (44.92 / 25.00 / 2.55), 348 events, 11.27 blocks per lap, 1.66 s median, 12 blocks under 0.5 s.
  - ds5: 68.78 (45.00 / 20.79 / 2.99), 296 events, 10.00 blocks per lap, 2.17 s median, 1 block under 0.5 s.
  - ds3 with the ds1-target setting: 73.48. With the ds5-target setting: 43.02 (25.05 s lost).
- **The cue got a little choppier than the baseline.** ds1 has 400 events, 12.55 blocks per lap and 31 blocks under 0.5 s, against 348, 11.27 and 12. ds5 has 11 short blocks against 1. Part of this comes from the lap-1 rule: with lap 1 off, ds1 has 11 short blocks (lap-1 table below). Short blocks were not optimised here; that is the edges track.

## How the controller works (`dm_price.py`, `ctl: "lap"`)

- **Underneath** is a copy of `driver_mode.run`: the same row values from `cand_v10.py`, the same plan with `hind_blocks3.viterbi_exact` (re-implemented in pure Python with identical output on 200 random tests, 2.7 ms per lap), the same slack / drop replay and lap matching.
- **Bookkeeping (`fix: 1`).** After each row the strategy underneath is told whether the row was really coasted (`P.prev_coast`). Its shadow run of the no-cue car then follows the played cue, and its `saved_kwh` and `dt_lost` become the controller's measure of % saved and seconds lost so far.
  - On every run, the booked figures matched the scorer within 0.21 % and 0.13 s; the best setting's ds4 run had the 0.13 s gap. On ds1, ds3 and ds5 runs the time gap was 0.02 s or less.
  - Without `fix`, the strategy books its own flicker cue. The row-value sum ("model" bookkeeping) was off by 2 to 15 s in time (for example booked -1.42 s against a real 3.05 s on ds1).
- **At each lap start:**
  1. Plan the last 3 remembered laps at each of 35 prices (0.5 to 30). This gives the predicted % saved, Sv(p), and the row-value loss, Tv(p), per lap.
  2. Predict the real time loss per lap as Tp = 1.04·Tv + 0.21·Sv + bias. The row losses miss a cost that grows with the energy saved.
     - The coefficients come from a least-squares fit over 378 laps of constant-price runs (p 2.4 to 30, all three stints; residual sd 0.175 s per lap). Without the Sv term the fit is real = 1.63·pred + 0.237.
     - The bias is 0.5 × the mean residual of the last 8 laps. Real saving is predicted as kS·Sv, with kS the mean realised/predicted ratio of the last 8 laps (clipped 0.5 to 1.5).
  3. Set the horizon to hor = min(laps left, fuel). `fuel` is cand_v10's estimate of how many laps the logged car has charge left at its recent pace, (no-cue SoC now - b_floor) / no-cue % per lap.
     - On ds1 it reads 16.2 laps at lap 2 and points at about lap 18 all stint, and the savings there do collapse after lap 16-17.
     - On ds5 it stays at about the laps left.
  4. Compute need = (25.5 - saved) / (0.8 · hor).
     - p_e = largest price in [2.4, 6.5] with kS·Sv ≥ need.
     - p_t = smallest price with lost + Tp·rem + Tp(30)·(laps_left - rem) ≤ 2.8 s, where rem = laps until the target at that price, capped by hor. The laps after it are costed at the time a free-rows-only cue gives. At constant p 30 that measured -0.25 (ds1), -0.25 (ds5) and -0.19 (ds3) s per lap.
     - p = max(p_e, min(p_t, 3.2)): spend time beyond the budget only on rows priced ≥ 3.2.
     - Then move at most ×/÷ 1.1 from the last planned lap's price.
  5. Once 25.5 % is saved, use p 5.0.
- **If energy does not count** (the strategy's lam_e = 0: the never-cue finish is above 25 %, which is ds3 from lap 10, ds2 and ds4), use row values without the energy term and p = p_t.
- **Lap 1** uses "latch" at p 6.0: the cue goes on at the first row whose value is positive, and off at the brake or once the value since its best point has dropped by 0.06.

### Per-lap behaviour of the best run (from the logs in `dm_price_best.json`)

- **ds1 is energy-paced.**
  - Price: 6.0 on lap 1, 3.3 on laps 2-3, 3.15 on laps 4-12, rising 3.3 → 6.5 over laps 13-19 as the fuel horizon closes. From lap 20 the target is reached and p_done 5.0 applies.
  - **Mid-stint the seconds lost go well past 3 s:** 3.0 at the start of lap 8, peak 4.6 at lap 15, then back to 3.2 at the start of lap 22 and 2.80 at the finish.
  - This works only because the controller counts on the time coming back after the horizon (the free-rows term). That is a risk on a stint where the time does not come back.
- **ds5 is time-limited.**
  - Price: 2.55, rising to 3.15 on laps 4-5 (lap 2 cost 0.6 s, which raised the bias), then 2.4-2.85, set by p_t every lap. p_e sits at the 2.4 floor all stint because the target is out of reach.
  - Final 20.88 % at 2.84 s.
- **ds3, ds2 and ds4 have energy switched off** (lam_e = 0): ds3 from lap 10, ds2 and ds4 from lap 2. The price then stays at the 2.4 floor, and the time budget goes unused (ds2 and ds4 gain 2.7-3.2 s).

## Lap 1: which rule is better (best setting otherwise; `dm_price_lap1b.json`, `dm_price_best.json`)

| lap 1 | ds1 | ds5 | ds3 | events ds1/ds5/ds3 | blocks < 0.5 s ds1/ds5/ds3 |
|---|---|---|---|---|---|
| none (as driver_mode) | 72.51 (24.92 % / 3.02 s) | 66.88 (18.93 % / 2.43 s) | 73.16 | 339 / 300 / 238 | 11 / 3 / 2 |
| row, p 6.0 (per-row rule) | 72.72 (25.46 % / 2.63 s) | 68.21 (20.15 % / 2.51 s) | 73.27 | 407 / 364 / 304 | 36 / 29 / 25 |
| **latch, p 6.0** | **72.72** (25.64 % / 2.80 s) | **68.94** (20.88 % / 2.84 s) | 73.25 | 400 / 338 / 283 | 31 / 11 / 12 |

What lap 1 alone buys at constant price p 3.0 elsewhere (`dm_price_lap1.json`; saved % / s lost on lap 1):

| | ds1 | ds5 | ds3 |
|---|---|---|---|
| latch 3.0 | 2.49 / 0.74 | 1.37 / 0.35 | 2.43 / 0.75 |
| latch 4.5 | 1.80 / 0.35 | 1.12 / 0.13 | 1.56 / 0.26 |
| latch 6.0 | 1.41 / 0.18 | 0.98 / 0.06 | 1.42 / 0.18 |
| row 3.0 | 1.92 / 0.27 | 0.90 / -0.07 | 1.69 / 0.19 |
| row 4.5 | 1.38 / 0.01 | 0.71 / -0.17 | 1.09 / -0.06 |
| row 6.0 | 1.04 / -0.15 | 0.55 / -0.25 | 0.90 / -0.16 |

- Latch is better than no cue by 0.2 (ds1), 2.1 (ds5) and 0.1 (ds3) points.
- Latch ties the per-row rule on ds1 and beats it by 0.7 on ds5, with far fewer short blocks on ds5 and ds3.

## The ceiling in this configuration (hindsight constant price, `dm_price_ceil.json`)

Setting: drop 0.3, lap 1 latch at 6.0, fix 1, one constant p for laps 2-22.

| p | 2.5 | 2.6 | 2.7 | 2.8 | 2.9 | 3.0 | 3.1 | 3.2 | 3.3 | 3.4 |
|---|---|---|---|---|---|---|---|---|---|---|
| ds1 | 61.35 | 64.19 | 66.64 | 68.22 | 69.63 | 70.13 | 71.38 | **72.71** (25.55 % / 2.76 s) | 71.90 | 70.68 |
| ds5 | 67.90 | **69.33** (21.24 % / 2.83 s) | 67.63 | 66.78 | 64.84 | 63.72 | 63.20 | 62.57 | 62.06 | 61.78 |

- The causal controller reaches the ds1 ceiling (72.72 against 72.71) and is 0.39 below the ds5 ceiling.
- The response is very nonlinear. On ds5, p 2.6 → 2.7 changes the result from 21.2 % at 2.8 s to 19.6 % at 1.2 s, and ds1 at p 2.5 loses 10.8 s. One constant price cannot serve ds1 and ds5: the best ds1 price costs ds5 6.8 points, and the best ds5 price costs ds1 8.5.

## Sensitivity: one change at a time from the best setting (`dm_price_sens.json`, `dm_price_sens2.json`, `ctl10`, `ctl11`)

| change | ds1 | ds5 | ds3 |
|---|---|---|---|
| (best) | 72.72 | 68.94 | 73.25 |
| **front 1.0** (`ctl10` cfg 0) | **71.77** (24.10 % / 2.03 s) | 68.94 | 73.25 |
| **fuel 0** (no fuel horizon) | **69.48** (21.85 % / 0.92 s) | 68.94 | 73.20 |
| post 1 | 72.72 | 68.94 | 73.25 |
| tab 6 | 72.73 | 68.41 | 73.25 |
| p_lo 2.2 | 72.72 | 68.94 | 73.25 |
| drop 0.5 | 72.72 | 68.73 | 73.30 |
| front 0.7 | 72.70 (26.03 % / 3.01 s) | 68.94 | 73.25 |
| front 0.9 (`ctl11`) | 72.69 | 68.94 | 73.25 |
| dt 2.7 | 72.72 | 68.78 | 73.25 |
| dt 2.9 | 72.72 | 69.09 (3.02 s, pace 44.97) | 73.25 |
| pfloor 3.0 | 72.74 | 68.65 | 73.31 |
| pfloor 3.5 | 72.53 | 68.94 | 73.18 |
| no smoothing | 72.67 | 68.61 | 73.26 |
| smooth 1.2 | 72.71 | 68.24 | 73.25 |
| kt_w 1.0 | 72.72 | 67.78 | 73.25 |
| kt_w 0.25 | 72.72 | 69.19 (3.23 s) | 73.25 |
| p1 4.5 | 72.71 | 68.32 | 73.26 |

Not varied around the final setting: aT / aS, nk, p_hi, p_done, c, slack, match, drop1.

## What I tried (development path, best per step; full table in the appendix)

The two score columns are per-column maxima, often from different settings within a step (for example constfix: ds1 71.67 at p 3.0 / drop 0.06, ds5 68.40 at p 2.7 / drop 9.9). Only the ctl11 row is one setting for both.

| step (json tag) | change | best ds1 | best ds5 |
|---|---|---|---|
| constfix | constant price grid with fix 1 (8 settings) | 71.67 | 68.40 |
| ctl1 | first controller: multiplicative kS, kT, 17-price grid | 66.85 | 67.88 |
| ctl2 | additive time bias, finer grid, front 0.7 / 0.85, drop 0.06-9.9 | 68.86 | 67.41 |
| tab / tab_hi | constant price 2.4-30, predictions logged: time model fit | - | - |
| ctl3 | time model 1.04·Tv + 0.21·Sv | 66.69 | 67.97 |
| ctl4 | price range limited to [2.2, 6.5] | 68.73 | 67.90 |
| force | forced block start on or off (no effect) | - | - |
| ctl5 | ×1.2 smoothing, lap-1 latch | 69.97 | 68.08 |
| ctl6 | time after the target costed | 69.84 | 68.23 |
| lap1 / ceil | lap-1 rules and fine constant scan (hindsight) | 70.47 / 72.71 | 63.99 / 69.33 |
| ctl7 | fuel horizon, lap-1 latch at 6.0 / 0.06 | 71.35 | 68.05 |
| ctl8 | bias over 8 laps, weight 0.5, smoothing 1.1 | 71.38 | 69.09 |
| ctl9 | laps after the horizon costed at free-rows time | 71.66 | 69.09 |
| ctl10 | pfloor 3.2 / tab 6 | 72.25 | 68.94 |
| **ctl11** | **front 0.8 / 0.9 on the fuel horizon** | **72.72** | **68.94** |

In total: 69 controller settings and 41 constant-price settings, each on two to five stints.

## Observations you need to know

1. **Time cost behaves badly.** The row values' loss underestimates real time by about 0.2 s per % saved plus an offset.
   - At constant p 30 a cue on free rows gains 0.19-0.25 s per lap (ds3 0.19, ds1 and ds5 0.25).
   - On ds1 the seconds lost rise mid-stint and come back once the logged car stops offering savings (after about lap 17). In the best run they peak at 4.6 s (lap 15) and finish at 2.80. In the hindsight constant run (p 3.0, drop 0.06) they finish at 2.91.
   - Laps are noisy: the time-model fit leaves 0.175 s residual sd per lap. The worst single lap seen cost 2.90 s (ds1 lap 21 at p 0.5, `ctl3`). With drop 9.9, ds3 has laps of 1.7-2.1 s even at p 3.4.
2. **drop 9.9 (no early stop)** gives the best ds5 frontier but loses 2.9-22.4 s on ds3 across my runs. I chose drop 0.3 as the shared value. drop 0.06 limits ds5 to about 17-18 %.
3. **Voltage gate:** ds5 at constant p 30 failed (390.0 V, score 0; `dm_price_tab_hi.json`). That run had 54 blocks under 0.5 s, and catch-up power after short coasts is the likely cause; I did not check the cause.
   - The best setting stays at p 6.5 or below (p_done 5) and passes on all five stints (min 422.4 V on ds5).
   - The strategy's own voltage / SoC shield is still bypassed in this prototype.
4. **Not checked:**
   - generated stints and the hidden-type stint;
   - whether the fitted 1.04 / 0.21 time model and the 0.8 fuel-horizon factor carry over to other stints;
   - the settings listed as not varied under the sensitivity table;
   - where in the stint the short blocks are.

## Appendix: every setting tried

Columns are total (% saved / s lost) for ds1, ds5 and ds3. Keys c 0.02, slack 20, match 6 are omitted; fix is 1 unless the row is `base`.

- Rows from earlier tags ran the code version of that time, and keys added later take their later defaults when re-run. Rerunning an early row with today's file can therefore differ: ctl1 used multiplicative corrections, ctl2 an additive bias with aT 1 and aS 0, ctl5/ctl6 smoothed lap 2 from the lap-1 price.
- `base` and `repro_final` reproduce driver_mode exactly.

| tag/cfg | setting | ds1 | ds5 | ds3 |
|---|---|---|---|---|
| base/0 | drop=0.06,p=3.0 | 72.47 (25.1%/3.05s) | 61.95 (14.3%/-1.82s) | 73.48 (13.9%/0.55s) |
| base/1 | drop=9.9,p=2.6 | 66.41 (31.4%/7.24s) | 68.78 (20.8%/3.00s) | 43.02 (30.7%/25.05s) |
| constfix/0 | drop=0.06,p=2.4 | 65.51 (24.2%/7.17s) | 63.82 (16.3%/1.96s) | 73.06 (13.1%/2.00s) |
| constfix/1 | drop=0.06,p=2.7 | 68.95 (26.2%/5.42s) | 64.80 (17.0%/-0.04s) | 73.03 (11.6%/0.59s) |
| constfix/2 | drop=0.06,p=3.0 | 71.67 (24.1%/2.91s) | 61.52 (13.8%/-2.07s) | 73.01 (11.2%/-0.24s) |
| constfix/3 | drop=0.06,p=3.4 | 67.87 (20.4%/0.07s) | 60.03 (12.4%/-3.10s) | 73.01 (10.2%/-1.34s) |
| constfix/4 | drop=9.9,p=2.4 | 54.41 (37.0%/15.47s) | 62.43 (27.9%/10.22s) | 45.01 (30.8%/22.44s) |
| constfix/5 | drop=9.9,p=2.7 | 65.94 (31.1%/7.58s) | 68.40 (20.6%/3.11s) | 51.66 (25.7%/17.89s) |
| constfix/6 | drop=9.9,p=3.0 | 69.25 (28.2%/5.33s) | 62.74 (15.0%/-1.54s) | 56.97 (22.0%/14.28s) |
| constfix/7 | drop=9.9,p=3.4 | 69.60 (22.1%/1.35s) | 60.62 (13.0%/-2.63s) | 61.09 (18.9%/11.45s) |
| ctl1/0 | ctl=lap,drop=0.06,p=3.0,pfloor=2.4 | 66.85 (19.4%/1.47s) | 64.67 (17.1%/2.63s) | 73.27 (11.4%/2.08s) |
| ctl1/1 | ctl=lap,drop=0.06,p=3.0,pfloor=3.0 | 66.85 (19.4%/1.47s) | 65.67 (18.0%/2.47s) | 73.24 (11.4%/2.05s) |
| ctl1/2 | ctl=lap,drop=9.9,p=3.0,pfloor=2.4 | 65.49 (19.9%/4.38s) | 65.44 (25.6%/8.15s) | 71.41 (13.6%/4.41s) |
| ctl1/3 | ctl=lap,drop=9.9,p=3.0,pfloor=3.0 | 65.49 (19.9%/4.38s) | 67.88 (19.9%/2.86s) | 71.41 (13.6%/4.41s) |
| ctl2/0 | ctl=lap,drop=0.06,front=0.7,p=3.0,pfloor=3.5 | 68.50 (21.0%/2.22s) | 65.84 (18.1%/2.67s) | 73.27 (11.9%/2.18s) |
| ctl2/1 | ctl=lap,drop=0.06,front=0.85,p=3.0,pfloor=3.5 | 68.18 (20.7%/1.93s) | 65.84 (18.1%/2.67s) | 73.26 (11.6%/2.04s) |
| ctl2/2 | ctl=lap,drop=0.15,front=0.7,p=3.0,pfloor=3.5 | 68.65 (21.1%/3.02s) | 67.41 (19.5%/2.68s) | 73.28 (12.6%/2.67s) |
| ctl2/3 | ctl=lap,drop=0.15,front=0.85,p=3.0,pfloor=3.5 | 68.13 (20.5%/2.67s) | 67.41 (19.5%/2.68s) | 73.27 (12.1%/2.32s) |
| ctl2/4 | ctl=lap,drop=0.3,front=0.7,p=3.0,pfloor=3.5 | 68.86 (21.3%/2.90s) | 66.62 (18.7%/2.53s) | 73.43 (13.4%/3.02s) |
| ctl2/5 | ctl=lap,drop=0.3,front=0.85,p=3.0,pfloor=3.5 | 67.01 (20.8%/3.99s) | 66.62 (18.7%/2.53s) | 73.41 (13.1%/2.89s) |
| ctl2/6 | ctl=lap,drop=9.9,front=0.7,p=3.0,pfloor=3.5 | 67.41 (21.8%/4.39s) | 67.19 (19.2%/2.43s) | 73.20 (13.3%/3.14s) |
| ctl2/7 | ctl=lap,drop=9.9,front=0.85,p=3.0,pfloor=3.5 | 65.51 (20.9%/5.08s) | 67.19 (19.2%/2.43s) | 73.43 (12.9%/2.89s) |
| tab/0 | ctl=tab,drop=0.3,lam=0,p=2.4 | 58.88 (32.0%/12.35s) | 65.72 (22.1%/5.97s) | 64.20 (21.2%/9.40s) |
| tab/1 | ctl=tab,drop=0.3,lam=0,p=3.0 | 70.25 (27.2%/4.64s) | 62.74 (15.0%/-1.54s) | 73.59 (14.7%/2.86s) |
| tab/2 | ctl=tab,drop=0.3,lam=0,p=3.6 | 67.45 (20.0%/0.47s) | 60.18 (12.5%/-2.89s) | 73.41 (11.8%/0.47s) |
| tab_hi/0 | ctl=tab,drop=0.3,lam=0,p=4.5 | 62.59 (15.2%/-1.94s) | 58.39 (10.8%/-3.66s) | 73.30 (9.5%/-0.98s) |
| tab_hi/1 | ctl=tab,drop=0.3,lam=0,p=8.0 | 55.88 (8.6%/-4.40s) | 55.50 (8.1%/-4.30s) | 73.14 (6.9%/-2.56s) |
| tab_hi/2 | ctl=tab,drop=0.3,lam=0,p=30.0 | 52.79 (5.4%/-5.18s) | 0.00 (7.1%/-5.21s) | 73.00 (5.2%/-3.91s) |
| ctl3/0 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,front=0.75,kt_w=0.5,p=3.0,p_done=5.0,pfloor=3.0,tab=3 | 66.69 (22.4%/5.27s) | 67.16 (19.2%/2.60s) | 73.33 (14.0%/3.05s) |
| ctl3/1 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,front=0.75,kt_w=0.5,p=3.0,p_done=5.0,pfloor=3.5,tab=3 | 66.46 (21.1%/4.53s) | 67.05 (19.1%/2.58s) | 73.43 (13.0%/2.97s) |
| ctl3/2 | aS=0.21,aT=1.04,ctl=lap,drop=9.9,front=0.75,kt_w=0.5,p=3.0,p_done=5.0,pfloor=3.0,tab=3 | 65.47 (22.8%/6.36s) | 67.97 (20.0%/2.75s) | 71.90 (14.7%/4.04s) |
| ctl3/3 | aS=0.21,aT=1.04,ctl=lap,drop=9.9,front=0.75,kt_w=0.5,p=3.0,p_done=5.0,pfloor=3.5,tab=3 | 65.23 (21.6%/5.76s) | 67.54 (19.6%/2.68s) | 70.42 (14.5%/5.07s) |
| ctl4/0 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,dt=2.8,front=0.75,kt_w=1.0,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.2,pfloor=3.5,tab=3 | 68.30 (20.7%/1.52s) | 66.87 (19.0%/2.37s) | 73.09 (11.1%/0.52s) |
| ctl4/1 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,dt=2.9,front=0.75,kt_w=1.0,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.2,pfloor=3.5,tab=3 | 68.30 (20.7%/1.52s) | 67.21 (19.3%/2.57s) | 73.09 (11.1%/0.52s) |
| ctl4/2 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,dt=2.8,front=0.75,kt_w=1.0,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.2,pfloor=6.5,tab=3 | 67.42 (19.9%/0.99s) | 67.65 (19.7%/2.45s) | 73.05 (9.3%/-0.28s) |
| ctl4/3 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,dt=2.9,front=0.75,kt_w=1.0,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.2,pfloor=6.5,tab=3 | 67.50 (20.0%/1.13s) | 66.92 (19.0%/2.55s) | 73.05 (9.3%/-0.28s) |
| ctl4/4 | aS=0.21,aT=1.04,ctl=lap,drop=9.9,dt=2.8,front=0.75,kt_w=1.0,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.2,pfloor=3.5,tab=3 | 68.73 (21.1%/1.72s) | 67.73 (21.2%/3.97s) | 67.48 (15.5%/7.09s) |
| ctl4/5 | aS=0.21,aT=1.04,ctl=lap,drop=9.9,dt=2.9,front=0.75,kt_w=1.0,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.2,pfloor=3.5,tab=3 | 68.73 (21.1%/1.72s) | 67.71 (21.3%/4.08s) | 67.48 (15.5%/7.09s) |
| ctl4/6 | aS=0.21,aT=1.04,ctl=lap,drop=9.9,dt=2.8,front=0.75,kt_w=1.0,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.2,pfloor=6.5,tab=3 | 67.41 (19.9%/1.51s) | 67.90 (20.9%/3.67s) | 68.79 (13.5%/6.20s) |
| ctl4/7 | aS=0.21,aT=1.04,ctl=lap,drop=9.9,dt=2.9,front=0.75,kt_w=1.0,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.2,pfloor=6.5,tab=3 | 67.46 (19.9%/1.70s) | 67.14 (20.8%/4.11s) | 68.72 (13.6%/6.25s) |
| force/0 | drop=1.0,force=0,p=2.7 | 66.04 (31.0%/7.53s) | 67.95 (20.0%/2.66s) | 66.39 (18.2%/7.65s) |
| force/1 | drop=1.0,force=0,p=3.0 | 69.65 (27.8%/5.06s) | 62.74 (15.0%/-1.54s) | 70.68 (15.3%/4.76s) |
| force/2 | drop=1.0,force=1,p=2.7 | 66.00 (31.0%/7.54s) | 67.95 (20.0%/2.66s) | 66.38 (18.2%/7.66s) |
| force/3 | drop=1.0,force=1,p=3.0 | 69.63 (27.8%/5.07s) | 62.74 (15.0%/-1.54s) | 70.66 (15.3%/4.77s) |
| force/4 | drop=9.9,force=0,p=2.7 | 66.15 (31.1%/7.46s) | 68.40 (20.6%/3.11s) | 51.66 (25.7%/17.89s) |
| force/5 | drop=9.9,force=0,p=3.0 | 69.41 (28.1%/5.23s) | 62.74 (15.0%/-1.54s) | 56.98 (22.0%/14.28s) |
| force/6 | drop=9.9,force=1,p=2.7 | 65.94 (31.1%/7.58s) | 68.40 (20.6%/3.11s) | 51.66 (25.7%/17.89s) |
| force/7 | drop=9.9,force=1,p=3.0 | 69.25 (28.2%/5.33s) | 62.74 (15.0%/-1.54s) | 56.97 (22.0%/14.28s) |
| ctl5/0 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,dt=2.8,front=0.75,kt_w=1.0,lap1=none,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,smooth=1.2,tab=3 | 68.23 (20.7%/1.25s) | 66.90 (19.0%/2.43s) | 73.09 (11.0%/0.48s) |
| ctl5/1 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,dt=2.8,front=0.75,kt_w=1.0,lap1=latch,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,smooth=1.2,tab=3 | 69.72 (22.0%/2.14s) | 68.08 (20.0%/2.58s) | 73.25 (14.0%/2.42s) |
| ctl5/2 | aS=0.21,aT=1.04,ctl=lap,drop=1.0,dt=2.8,front=0.75,kt_w=1.0,lap1=none,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,smooth=1.2,tab=3 | 68.67 (21.1%/1.48s) | 67.42 (19.5%/2.59s) | 73.19 (12.2%/2.59s) |
| ctl5/3 | aS=0.21,aT=1.04,ctl=lap,drop=1.0,dt=2.8,front=0.75,kt_w=1.0,lap1=latch,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,smooth=1.2,tab=3 | 69.97 (22.5%/3.15s) | 67.88 (19.9%/2.97s) | 71.17 (15.4%/4.40s) |
| ctl5/4 | aS=0.21,aT=1.04,ctl=lap,drop=9.9,dt=2.8,front=0.75,kt_w=1.0,lap1=none,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,smooth=1.2,tab=3 | 68.67 (21.1%/1.48s) | 67.81 (20.9%/3.69s) | 65.46 (16.5%/8.48s) |
| ctl5/5 | aS=0.21,aT=1.04,ctl=lap,drop=9.9,dt=2.8,front=0.75,kt_w=1.0,lap1=latch,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,smooth=1.2,tab=3 | 69.69 (22.8%/3.54s) | 67.41 (20.9%/4.05s) | 62.18 (20.2%/10.74s) |
| ctl6/0 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,dt=2.8,front=0.75,kt_w=1.0,lap1=latch,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=1,smooth=1.2,tab=3 | 69.72 (22.0%/2.14s) | 68.08 (20.0%/2.58s) | 73.25 (14.1%/2.46s) |
| ctl6/1 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,dt=2.95,front=0.75,kt_w=1.0,lap1=latch,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=1,smooth=1.2,tab=3 | 69.72 (22.0%/2.14s) | 68.20 (20.1%/2.69s) | 73.25 (14.1%/2.46s) |
| ctl6/2 | aS=0.21,aT=1.04,ctl=lap,drop=0.5,dt=2.8,front=0.75,kt_w=1.0,lap1=latch,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=1,smooth=1.2,tab=3 | 69.84 (22.1%/2.72s) | 68.20 (20.1%/2.95s) | 73.24 (14.3%/2.88s) |
| ctl6/3 | aS=0.21,aT=1.04,ctl=lap,drop=0.5,dt=2.95,front=0.75,kt_w=1.0,lap1=latch,nk=4,p=3.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=1,smooth=1.2,tab=3 | 69.84 (22.1%/2.72s) | 68.23 (20.6%/3.33s) | 73.08 (14.4%/3.12s) |
| lap1/0 | drop=0.3,lap1=none,p=3.0 | 70.25 (27.2%/4.64s) | 62.74 (15.0%/-1.54s) | 73.19 (13.5%/2.14s) |
| lap1/1 | drop=0.3,drop1=0.06,lap1=row,p=3.0,p1=3.0 | 70.13 (28.8%/4.81s) | 63.50 (15.6%/-1.73s) | 73.30 (14.6%/1.88s) |
| lap1/2 | drop=0.3,drop1=0.06,lap1=row,p=3.0,p1=4.5 | 70.28 (28.6%/4.70s) | 63.48 (15.6%/-1.76s) | 73.29 (14.7%/2.20s) |
| lap1/3 | drop=0.3,drop1=0.06,lap1=row,p=3.0,p1=6.0 | 70.47 (28.3%/4.57s) | 63.49 (15.6%/-1.70s) | 73.29 (14.5%/2.10s) |
| lap1/4 | drop=0.3,drop1=0.06,lap1=latch,p=3.0,p1=3.0 | 69.75 (28.9%/5.07s) | 63.99 (16.1%/-1.30s) | 73.29 (14.9%/2.45s) |
| lap1/5 | drop=0.3,drop1=0.06,lap1=latch,p=3.0,p1=4.5 | 69.89 (28.9%/4.97s) | 63.85 (16.0%/-1.48s) | 73.29 (15.1%/2.44s) |
| lap1/6 | drop=0.3,drop1=0.06,lap1=latch,p=3.0,p1=6.0 | 70.13 (28.5%/4.80s) | 63.72 (15.9%/-1.53s) | 73.28 (14.9%/2.32s) |
| ceil/0 | drop=0.3,drop1=0.06,lap1=latch,p=2.5,p1=6.0 | 61.35 (33.6%/10.77s) | 67.90 (22.4%/4.78s) | - |
| ceil/1 | drop=0.3,drop1=0.06,lap1=latch,p=2.6,p1=6.0 | 64.19 (31.2%/8.82s) | 69.33 (21.2%/2.83s) | - |
| ceil/2 | drop=0.3,drop1=0.06,lap1=latch,p=2.7,p1=6.0 | 66.64 (31.6%/7.17s) | 67.63 (19.6%/1.23s) | - |
| ceil/3 | drop=0.3,drop1=0.06,lap1=latch,p=2.8,p1=6.0 | 68.22 (30.2%/6.08s) | 66.78 (18.8%/0.62s) | - |
| ceil/4 | drop=0.3,drop1=0.06,lap1=latch,p=2.9,p1=6.0 | 69.63 (28.7%/5.11s) | 64.84 (16.9%/-0.72s) | - |
| ceil/5 | drop=0.3,drop1=0.06,lap1=latch,p=3.0,p1=6.0 | 70.13 (28.5%/4.80s) | 63.72 (15.9%/-1.53s) | - |
| ceil/6 | drop=0.3,drop1=0.06,lap1=latch,p=3.1,p1=6.0 | 71.38 (26.9%/3.91s) | 63.20 (15.3%/-1.61s) | - |
| ceil/7 | drop=0.3,drop1=0.06,lap1=latch,p=3.2,p1=6.0 | 72.71 (25.6%/2.76s) | 62.57 (14.7%/-2.01s) | - |
| ceil/8 | drop=0.3,drop1=0.06,lap1=latch,p=3.3,p1=6.0 | 71.90 (24.2%/2.22s) | 62.06 (14.3%/-2.36s) | - |
| ceil/9 | drop=0.3,drop1=0.06,lap1=latch,p=3.4,p1=6.0 | 70.68 (23.0%/1.44s) | 61.78 (14.0%/-2.49s) | - |
| ctl7/0 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.9,fuel=1,kt_w=1.0,lap1=latch,nk=4,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=1,smooth=1.2,tab=3 | 71.12 (23.4%/2.14s) | 68.05 (20.0%/2.27s) | 73.24 (13.0%/1.26s) |
| ctl7/1 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.9,front=0.9,fuel=1,kt_w=1.0,lap1=latch,nk=4,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=1,smooth=1.2,tab=3 | 71.35 (23.6%/2.26s) | 68.05 (20.0%/2.27s) | 73.24 (13.0%/1.26s) |
| ctl7/2 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=1.0,fuel=1,kt_w=1.0,lap1=latch,nk=4,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=1,smooth=1.2,tab=3 | 70.92 (23.2%/2.02s) | 68.05 (20.0%/2.27s) | 73.22 (12.7%/1.01s) |
| ctl7/3 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.9,front=1.0,fuel=1,kt_w=1.0,lap1=latch,nk=4,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=1,smooth=1.2,tab=3 | 71.20 (23.5%/2.17s) | 68.05 (20.0%/2.27s) | 73.22 (12.7%/1.01s) |
| ctl8/0 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.9,front=1.0,fuel=1,kt_w=1.0,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=1,smooth=1.1,tab=3 | 71.19 (23.5%/2.03s) | 67.77 (19.8%/2.19s) | 73.17 (12.4%/0.65s) |
| ctl8/1 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.9,front=1.0,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=1,smooth=1.1,tab=3 | 71.38 (23.7%/2.03s) | 69.09 (21.1%/3.02s) | 73.17 (12.4%/0.65s) |
| ctl8/2 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.9,front=1.0,fuel=1,kt_w=1.0,lap1=latch,nk=99,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=1,smooth=1.1,tab=3 | 70.96 (23.3%/1.80s) | 68.72 (20.7%/2.36s) | 73.17 (12.4%/0.65s) |
| ctl8/3 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.9,front=1.0,fuel=1,kt_w=1.0,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.2,pfloor=3.5,post=1,smooth=1.1,tab=3 | 71.25 (23.5%/2.20s) | 68.15 (20.1%/2.73s) | 73.17 (12.4%/0.65s) |
| ctl9/0 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=1.0,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=2,smooth=1.1,tab=3 | 71.66 (24.0%/2.00s) | 68.94 (20.9%/2.84s) | 73.18 (12.5%/0.69s) |
| ctl9/1 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.9,front=1.0,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=2,smooth=1.1,tab=3 | 71.66 (24.0%/2.00s) | 69.09 (21.1%/3.02s) | 73.18 (12.5%/0.69s) |
| ctl9/2 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=1.0,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=1,smooth=1.1,tab=3 | 71.38 (23.7%/2.03s) | 68.94 (20.9%/2.84s) | 73.17 (12.4%/0.65s) |
| ctl10/0 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=1.0,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=3 | 71.77 (24.1%/2.03s) | 68.94 (20.9%/2.84s) | 73.25 (13.5%/1.37s) |
| ctl10/1 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=1.0,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=2,smooth=1.1,tab=6 | 71.74 (24.1%/2.06s) | 68.41 (20.4%/2.55s) | 73.18 (12.5%/0.65s) |
| ctl10/2 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=1.0,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=6 | 72.25 (24.6%/2.21s) | 68.41 (20.4%/2.55s) | 73.25 (13.5%/1.37s) |
| ctl10/3 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=1.0,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=2,smooth=1.1,tab=2 | 71.48 (23.8%/2.22s) | 67.90 (19.9%/2.38s) | 73.23 (12.9%/1.01s) |
| ctl11/0 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=3 | 72.72 (25.6%/2.80s) | 68.94 (20.9%/2.84s) | 73.25 (13.7%/1.59s) |
| ctl11/1 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.9,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=3 | 72.69 (25.2%/2.51s) | 68.94 (20.9%/2.84s) | 73.25 (13.7%/1.55s) |
| sens/0 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.7,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=3 | 72.70 (26.0%/3.01s) | 68.94 (20.9%/2.84s) | 73.25 (13.7%/1.59s) |
| sens/1 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.7,front=0.8,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=3 | 72.72 (25.6%/2.80s) | 68.78 (20.7%/2.70s) | 73.25 (13.7%/1.59s) |
| sens/2 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.9,front=0.8,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=3 | 72.72 (25.6%/2.80s) | 69.09 (21.1%/3.02s) | 73.25 (13.7%/1.59s) |
| sens/3 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.0,post=2,smooth=1.1,tab=3 | 72.74 (25.6%/2.91s) | 68.65 (20.6%/2.82s) | 73.31 (14.9%/2.57s) |
| sens/4 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.5,post=2,smooth=1.1,tab=3 | 72.53 (24.8%/2.33s) | 68.94 (20.9%/2.84s) | 73.18 (12.7%/0.86s) |
| sens/5 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=0.0,tab=3 | 72.67 (24.9%/2.50s) | 68.61 (20.6%/2.61s) | 73.26 (13.6%/1.56s) |
| sens/6 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.2,tab=3 | 72.71 (25.5%/2.75s) | 68.24 (20.2%/2.58s) | 73.25 (13.7%/1.59s) |
| sens/7 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=1.0,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=3 | 72.72 (25.6%/2.80s) | 67.78 (19.8%/2.20s) | 73.25 (13.7%/1.59s) |
| sens/8 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=0.25,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=3 | 72.72 (25.6%/2.80s) | 69.19 (21.4%/3.23s) | 73.25 (13.7%/1.59s) |
| sens/9 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=4.5,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=3 | 72.71 (25.8%/2.73s) | 68.32 (20.3%/2.59s) | 73.26 (13.9%/1.67s) |
| lap1b/0 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=0.5,lap1=none,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=3 | 72.51 (24.9%/3.02s) | 66.88 (18.9%/2.43s) | 73.16 (12.4%/1.43s) |
| lap1b/1 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=0.5,lap1=row,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=3 | 72.72 (25.5%/2.63s) | 68.21 (20.1%/2.51s) | 73.27 (13.6%/1.49s) |
| best/0 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=3 | 72.72 (25.6%/2.80s) | 68.94 (20.9%/2.84s) | 73.25 (13.7%/1.59s) |
| sens2/0 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=0,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=3 | 69.48 (21.9%/0.92s) | 68.94 (20.9%/2.84s) | 73.20 (13.2%/1.21s) |
| sens2/1 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=1,smooth=1.1,tab=3 | 72.72 (25.6%/2.80s) | 68.94 (20.9%/2.84s) | 73.25 (13.7%/1.59s) |
| sens2/2 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=6 | 72.73 (25.8%/2.91s) | 68.41 (20.4%/2.55s) | 73.25 (13.7%/1.59s) |
| sens2/3 | aS=0.21,aT=1.04,ctl=lap,drop=0.3,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.2,pfloor=3.2,post=2,smooth=1.1,tab=3 | 72.72 (25.6%/2.80s) | 68.94 (20.9%/2.84s) | 73.25 (13.7%/1.59s) |
| sens2/4 | aS=0.21,aT=1.04,ctl=lap,drop=0.5,drop1=0.06,dt=2.8,front=0.8,fuel=1,kt_w=0.5,lap1=latch,nk=8,p=3.0,p1=6.0,p_done=5.0,p_hi=6.5,p_lo=2.4,pfloor=3.2,post=2,smooth=1.1,tab=3 | 72.72 (25.6%/2.90s) | 68.73 (20.7%/2.89s) | 73.30 (14.3%/2.44s) |
