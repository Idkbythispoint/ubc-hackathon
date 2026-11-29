# Agent "edges": block placement for the few-block driver-mode prototype

## Result

The recommended setting meets every driver rule: at most 12 blocks in every lap, and no block or gap shorter than 0.5 s. That holds in logged time and on the scorer's own clock. It scores **ds1 72.59** (driver_mode best 72.47) and **ds5 71.12** (driver_mode best 68.78).

The driver_mode reference broke the rules: up to 16 blocks a lap, and 12 blocks plus 3 gaps under 0.5 s on ds1. The flicker submission scores 73.65 / 74.40.

**Recommended settings:** `{"c":0.0, "nmax":12, "pmin":6, "min_on":6, "min_off":6, "maxb":12, "match":6, "mwin":150, "slack":10, "drop":9.9}`.
- Price: ds1 p 3.10, ds5 p 2.40. This is still the best price per stint from a 0.05-step grid; all other settings are the same for both stints.

**What changed (the gain comes from the first point):**
1. The plan no longer uses the scorer's switch cost (c 0.02). At these block counts the chatter score is 0 anyway (296 to 371 events against a budget of 176).
   - Each lap is planned with a **budget of 12 blocks**: a cost per block started, found by bisection so the plan has at most 12 blocks (`nmax`).
   - Every planned block and gap has a **minimum length** (`viterbi_min`, `pmin`), and the same is enforced online (`min_on` / `min_off`).
   - Online, at most 12 blocks start per lap (`maxb`, a backstop).
2. Slack is 10 m instead of 20, and there is no early stop. These are smaller, noisier gains.

Command (official scorer, run from `solution/`):
```
../.venv/Scripts/python.exe -W ignore dm_edges.py ds1_unmanaged,ds5_time_optimal 4 '[{"p":3.10,"c":0.0,"match":6,"mwin":150,"min_on":6,"min_off":6,"maxb":12,"pmin":6,"nmax":12,"slack":10,"drop":9.9,"dump":"m6_p310"},{"p":2.40,"c":0.0,"match":6,"mwin":150,"min_on":6,"min_off":6,"maxb":12,"pmin":6,"nmax":12,"slack":10,"drop":9.9,"dump":"m6_p240"}]' final6
```

| stint | total | pace | energy | ergonomics | events | F1 | blocks/lap (max) | median block | median gap | blocks / gaps < 0.5 s | dt (s) | final SoC |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ds1 (p 3.10) | 72.59 | 45.00 | 25.00 | 2.59 | 365 | 0.370 | 11.3 (12) | 2.07 s | 2.33 s | 0 / 0 | 2.78 | 23.65 |
| ds5 (p 2.40) | 71.12 | 45.00 | 22.98 | 3.14 | 371 | 0.449 | 11.4 (12) | 1.86 s | 2.59 s | 0 / 0 | 2.89 | 20.59 |

The 5-row version (`min_on`, `min_off`, `pmin` all 5; otherwise the same, ds1 p 3.15, ds5 p 2.35) scores **ds1 72.59** and **ds5 71.28**. It meets 0.5 s only on the logged clock, where 5 rows is exactly 0.500 s:
- On the scorer's clock (`runs_local/edges_tmp/simtime.py`, which replays the cue through `simulate_trace`), the shortest block is 0.474 s on ds1 and 0.480 s on ds5.
- That gives 10 blocks under 0.5 s on ds1 and 5 on ds5. These are cue rows the scorer passes quickly (speed ratio up to 1.10, e.g. braking rows).
- The 6-row version measures shortest block 0.545 / 0.545 s and shortest gap 0.630 / 0.599 s on the scorer's clock, with 0 under 0.5 s.
- Command for the 5-row version: as above with 5 in place of 6, p 3.15 / 2.35, tag `final`.

**Independent checks:**
- `runs_local/edges_tmp/check_cue.py` on the 5-row dumps: ds1 has 249 blocks, at most 12 and 11.32 on average per lap, shortest block and gap 5 rows. ds5 has 251 blocks, at most 12 and 11.41 on average per lap, shortest block and gap 5 rows.
- Gates: `runs_local/edges_tmp/appendix.py` scans all 705 runs in `runs_local/dm_edges_runs.jsonl` and finds 0 gate failures.
- Reproduction: with the driver_mode settings, `dm_edges.py` reproduces driver_mode's 72.47 / 68.78 exactly (same parts, events and F1). I re-checked this with the final code, tag `base_final`.

**Robustness (price grid).** Near the best price the score is jagged, so "best p" figures are optimistic. The mean of the best three adjacent prices on the 0.05 grid is:

| setting | ds1 | ds5 |
|---|---|---|
| driver_mode base (r2) | 72.01 | 68.70 |
| c 0 + block budget (r4) | 72.41 | 70.28 |
| final, 5 rows (r10 K_d99) | 72.48 | 71.08 |
| final, 6 rows (r11 L_min6) | 72.51 | 70.61 |

- The ds5 gain that has a mechanism behind it is the block-budget planner: +1.6 to 2.4 over base.
- The slack-10 step is non-monotone on ds5 (slack 5 / 10 / 15 → 70.64 / 71.28 / 70.85), so treat its +0.4 to 0.8 as noise-level.
- On ds1 all the strict variants of the final family lie within 72.5 to 72.6.

**Hindsight reference** (not a strict ceiling: coarse price grid, and its two passes differ by up to 5 points at the same price). `runs_local/edges_tmp/edges_hind.py` plans each lap from its own recorded row values under the same rules (c 0, pmin 5, nmax 12, two passes, official scorer):
- ds1 best 72.65 (p 3.1, pass 1);
- ds5 best 72.53 (p 2.35, pass 1).

The causal planner is about 0.1 below this on ds1 and about 1.2 to 1.4 below on ds5.

## Variant summary (official scorer; best p on the grid unless noted)

"Strict" means at most 12 blocks a lap and nothing under 0.5 s on the logged clock. Columns: total | pace energy ergonomics | events | F1 | blocks/lap (max) | median block s | median gap s | blocks<0.5 s | gaps<0.5 s. The full table for every variant and stint is in the appendix.

### Enforcing the rules (c 0.02, slack 20, match 6; drop 0.06 on ds1, 9.9 on ds5; tag r2)

| variant | ds1 | ds5 |
|---|---|---|
| base = driver_mode.py (not strict) | 72.47 p3.00, 44.92 25.00 2.55, 348, .364, 11.3 (16), 1.66, 2.48, 12, 3 | 68.78 p2.60, 45.00 20.79 2.99, 296, .428, 10.0 (13), 2.17, 2.48, 1, 3 |
| min_on 5 only | 72.47 (max 16, gaps<0.5: 3) | 68.78 (max 13) |
| min_off 5 only | 72.33 (max 16, blocks<0.5: 11) | 68.35 |
| maxb 12 only (online cap) | 70.57 | 69.00 |
| A: min_on 5 + min_off 5 + maxb 12 (strict) | 70.45 p2.90, 43.62 24.43 2.40, 312, .342, 10.5 (12), 1.66, 2.90, 0, 0 | 68.91 p2.55, 44.32 21.59 3.00, 299, .429, 10.0 (12), 2.28, 2.48, 0, 0 |
| D: A + plan minimum 5 rows (pmin 5) | 70.62 | 68.67 |
| E: D + plan at most 12 blocks (nmax 12) | 71.71 p2.90, 44.25 25.00 2.46, 316, .352, 10.4 (12), 1.97, 2.79, 0, 0 | 68.67 (plans already at most 12) |

Reading: the online cap is what costs ds1 about 2 points, because it always drops the last blocks of a lap. Planning to the budget (nmax) recovers most of that.

### Switch cost inside the budget planner (E with c changed; strict; tags r3 and r4)

| setting | ds1 | ds5 |
|---|---|---|
| c 0.03 | 70.54 | 66.06 |
| c 0.02 | 71.71 | 68.67 |
| c 0.02, nmax 11 | 71.22 | 68.66 |
| c 0.01 | 72.52 p3.15, 45.00 25.00 2.52, 356, .359, 11.1 (12), 1.97, 2.48 | 70.11 p2.60, 44.99 22.06 3.06, 363, .437, 11.3 (12), 2.07, 2.07 |
| c 0.005 | 72.52 p3.20 | 70.24 p2.55 |
| **c 0** | **72.54** p3.15, 45.00 25.00 2.54, 360, .363, 11.2 (12), 2.07, 2.38, 0, 0 | **70.49** p2.50, 44.11 23.23 3.15, 370, .449, 11.4 (12), 2.02, 2.38, 0, 0 |

### On top of c 0 + nmax 12 + pmin 5 + min_on/off 5 + maxb 12 (strict; tags r5 to r12)

| variant | ds1 | ds5 |
|---|---|---|
| reference (slack 20, match 6, drop 0.06 / 9.9) | 72.54 | 70.49 |
| lap match on the last 150 rows only (mwin 150) | 72.53 | 70.65 |
| mwin 300 | 72.54 | 70.65 |
| match 10 laps / 4 laps | 72.54 / 72.54 | 70.49 / 70.34 |
| plan from the mean of the matched lap + its 2 / 4 most similar laps (avg) | 72.51 / 72.30 | 70.43 / 70.32 |
| lift-window weight fw 2 (ds5 grid extended to 3.0, r12) | 72.35 (F1 .374) | 69.85 p2.70 (F1 .457); p 2.75: 68.79 at dt 2.2 |
| lift-window weight fw 3 (ds5 grid extended to 3.0, r12) | 72.06 (F1 .371) | 70.06 p2.75 (F1 .461) |
| mwin 150, slack 30 (drop 0.06 on ds1) | 72.27 | 68.82 |
| mwin 150, slack 10 (drop 0.06 on ds1) | 72.51 | 71.18 |
| mwin 150, drop 0.03 on ds1 / 0.1 on ds5 (slack 20) | 71.46 | 69.60 |
| mwin 150, drop 0.12 on ds1 / 0.3 on ds5 (slack 20) | 72.58 | 70.65 |
| mwin 150, slack 5 / 10 / 15 (drop 0.12 on ds1, 9.9 on ds5) | 72.56 / 72.55 / 72.57 | 70.64 / 71.28 / 70.85 |
| slack 10, drop 0.12 both / 0.2 both / 9.9 both | 72.55 / 72.59 / **72.59** | 71.06 / 71.28 / **71.28** |
| slack 10, drop 0.12, mwin 0 | 72.59 | 71.10 |
| block edges shifted by this lap's brake-release offset to the matched lap (anchor 1, within 30 m) | 72.58 | 70.38 |
| anchor 1 within 15 m / anchor 2 (releases and onsets) | 72.58 / 72.54 | 70.99 / 70.72 |
| plan minimum 3 / 8 rows (online still 5) | 72.52 / 72.57 | 70.94 / 70.62 |
| **6-row minimum everywhere (recommended)** | **72.59** p3.10 | **71.12** p2.40 |

### Lift-window and brake-row ideas (all negative)

- **`brake_off`** (end a block on its first braking row) and **`free_ext`**: tag r1, run *before* the `min_on` off-by-one fix and on the coarse 0.2 price grid.
  - On the A setup they give ds1 61.24 and ds5 57.43. Median block falls to 0.52 / 0.83 s; 96 / 45 blocks are under 0.5 s; energy falls to 15.96 / 12.31.
  - Reason: blocks usually start before a brake zone and run through it into the throttle rows after the corner (lap-10 trace, `runs_local/edges_tmp/trace.py`). Cutting at the brake throws away the valuable part after it.
  - `free_ext` (do not end on window rows with throttle ≤ 5) gave identical numbers. It is a no-op by construction, because those rows already have a positive value.
- **Where the cued brake rows sit** (c 0 setup, `runs_local/edges_tmp/brk_an.py`):

  | stint | head | tail | inside the block | whole block | blocks with braking inside |
  |---|---|---|---|---|---|
  | ds1 | 149 | 55 | 2272 | 23 | 185 of 246 |
  | ds5 | 25 | 109 | 2117 | 0 | 198 of 250 |

  - Trimming heads and tails can remove at most about 200 false-positive rows.
  - One false-positive row is worth about 7·F1/(2TP+FP+FN) ≈ 1.9e-4 points, so all brake false positives together are worth about 0.5 points.
  - Pausing the cue during braking would need about 2× the blocks, so it does not fit in 12. Not pursued.
- **`free_start`** (also start blocks on window rows with throttle ≤ 5), E setup: ds1 71.46, ds5 64.24, against 71.71 / 68.67. It uses up the block budget and the gaps.
- **Heavier false-positive weight** (fpw 4), E setup: ds1 71.34, ds5 67.24.
- **Higher lift-window weight** (fw 2 / 3, table above): F1 rises by 0.01 to 0.02, but pace or energy falls by more. At the best price ds1 pace and energy are both binding (dt about 3.0 s, energy exactly 25.00), so extra window rows have to be paid for.

### Fewer blocks, to get chatter points back (strict at the stated cap; slack 10, mwin 150)

| variant | ds1 | ds5 |
|---|---|---|
| nmax 6, c 0.045 | 68.34 p2.70 (115 events, ergonomics 4.78) | 65.94 p2.60 (109 events, ergonomics 5.35; grid extended in r12) |
| nmax 7, c 0.045 | 68.00 (146 events) | 65.95 p2.50 (top of grid) |
| nmax 7, c 0 | 68.96 | 66.86 p2.50 (top of grid) |
| nmax 9, c 0 | 70.90 | 68.44 |

The chatter points (+2 to 3) do not make up for the energy and pace lost (3 to 5 points below the 12-block planner). Closed.

## Not done

- Matching on `dist_to_next_brake_m` instead of lap distance: not built. `lookup_track_context` makes it a pure function of lap distance, so it carries no extra information.
- Per-lap price, lap 1 (no cue), generated stints, hidden-type stints: not my track. The price is still the best per stint from a grid.
- No check of whether the blocks are easy to follow beyond their count, length and gaps.

## Commands

All run from `solution/`. Sweeps:
```
../.venv/Scripts/python.exe -W ignore dm_edges_sweep.py '<json {variant: settings}>' <tag>
```
- Tags r1 to r12; the full settings of every run (including the price grids `p_ds1` / `p_ds5` and the per-stint `drop@ds1` / `drop@ds5`) are stored in its `cfg` field in `runs_local/dm_edges_runs.jsonl`.
- Default grids: ds1 2.85–3.15 and ds5 2.45–2.75 (0.05 steps), except r1 (2.6–3.2 / 2.2–2.8, step 0.2).
- Example (r10):
  ```
  E='"c":0.0,"match":6,"min_on":5,"min_off":5,"maxb":12,"pmin":5,"nmax":12,"slack":10,"p_ds1":[2.95,3.0,3.05,3.1,3.15,3.2],"p_ds5":[2.3,2.35,2.4,2.45,2.5,2.55]'
  ../.venv/Scripts/python.exe -W ignore dm_edges_sweep.py "{\"K_d12\":{$E,\"mwin\":150,\"drop\":0.12},\"K_d20\":{$E,\"mwin\":150,\"drop\":0.2},\"K_d99\":{$E,\"mwin\":150,\"drop\":9.9},\"K_d12_mw0\":{$E,\"drop\":0.12}}" r10
  ```

Hindsight reference:
```
../.venv/Scripts/python.exe -W ignore runs_local/edges_tmp/edges_hind.py
../.venv/Scripts/python.exe -W ignore runs_local/edges_tmp/edges_hind.py '{"ds1_unmanaged":[2.7,2.9,3.1,3.3],"ds5_time_optimal":[2.3,2.35,2.45,2.5]}'
```
(It prints the price with `%.1f`, so 2.35 shows as "2.4" and 2.45 as "2.5" in the second run.)

Checks:
```
runs_local/edges_tmp/check_cue.py <stint> <npy>
runs_local/edges_tmp/simtime.py <stint> <npy>
runs_local/edges_tmp/brk_an.py <stint> <npy>
runs_local/edges_tmp/appendix.py
```

## Files (all new, in `solution/`)

- `dm_edges.py`: driver_mode.py plus these knobs, all defaulting to driver_mode's behaviour:
  - `min_on`, `min_off`;
  - `pmin` (`viterbi_min`), `nmax` (block budget by bisection), `maxb`;
  - `fw`, `fpw`;
  - `brake_off`, `free_ext`, `free_start`;
  - `mwin`, `avg`, `anchor`, `anchor_r`;
  - `dump`, and extra diagnostics (TP, FP on brake / < 10 m / > 85 m rows, FN, per-lap max blocks, dt, SoC, gate).
- `dm_edges_sweep.py`: variant × price grid runner, Pool(4).
- `runs_local/dm_edges_runs.jsonl`: every run (705).
- `runs_local/dm_edges_ds1_ds5.json`: written by the very first reproduction run, before the output name and format changed.
- `runs_local/edges_tmp/`:
  - scripts: `edges_hind.py`, `check_cue.py`, `simtime.py`, `trace.py`, `brk_an.py`, `an1.py`, `appendix.py`, `appendix.md`;
  - cue dumps `final_p315_ds1.npy`, `final_p235_ds5.npy`, `m6_p310_ds1.npy`, `m6_p240_ds5.npy`, `c0a_ds1.npy`, `c0b_ds5.npy`, `base_ds1.npy`;
  - the dumps `final_p235_ds1`, `final_p315_ds5`, `m6_p240_ds1`, `m6_p310_ds5`, `c0a_ds5` and `c0b_ds1` are the other stint's price, not meaningful.
- Outside `solution/` I briefly created an empty `/tmp/x.py` (Git Bash temp folder) by mistake. It has been deleted.

## Appendix: every variant and stint (best p on its grid; generated by `runs_local/edges_tmp/appendix.py`)

"direct pX" rows come from plain `dm_edges.py` runs; their full settings are in the jsonl.

| tag | variant | stint | best p | total | pace | energy | ergo | events | F1 | blocks/lap (max) | med block | med gap | <0.5 blocks | <0.5 gaps | dt | mean of best 3 adjacent p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base | direct p3.00 | ds1 | 3.00 | 72.47 | 44.92 | 25.00 | 2.55 | 348 | 0.364 | 11.3 (16) | 1.66 | 2.48 | 12 | 3 | 3.05 | - |
| base | direct p2.60 | ds1 | 2.60 | 66.41 | 38.63 | 25.00 | 2.78 | 362 | 0.396 | 11.8 (15) | 1.86 | 2.28 | 17 | 2 | 7.24 | - |
| base | direct p3.00 | ds5 | 3.00 | 61.95 | 45.00 | 14.26 | 2.69 | 292 | 0.385 | 9.7 (13) | 1.86 | 3.31 | 3 | 8 | -1.82 | - |
| base | direct p2.60 | ds5 | 2.60 | 68.78 | 45.00 | 20.79 | 2.99 | 296 | 0.428 | 10.0 (13) | 2.17 | 2.48 | 1 | 3 | 3.00 | - |
| r1 | base | ds1 | 3.00 | 72.47 | 44.92 | 25.00 | 2.55 | 348 | 0.364 | 11.3 (16) | 1.66 | 2.48 | 12 | 3 | 3.05 | 71.30 |
| r1 | base | ds5 | 2.60 | 68.78 | 45.00 | 20.79 | 2.99 | 296 | 0.428 | 10.0 (13) | 2.17 | 2.48 | 1 | 3 | 3.00 | 65.31 |
| r1 | A_cons | ds1 | 3.00 | 70.11 | 44.82 | 22.93 | 2.36 | 304 | 0.337 | 10.2 (12) | 1.66 | 2.90 | 9 | 0 | 3.11 | 69.71 |
| r1 | A_cons | ds5 | 2.60 | 68.16 | 45.00 | 20.20 | 2.96 | 292 | 0.423 | 9.9 (12) | 2.17 | 2.69 | 1 | 0 | 2.52 | 65.16 |
| r1 | B_brk | ds1 | 3.00 | 61.24 | 43.88 | 15.96 | 1.40 | 308 | 0.200 | 10.3 (12) | 0.52 | 4.55 | 96 | 0 | 3.75 | 61.14 |
| r1 | B_brk | ds5 | 2.60 | 57.43 | 43.01 | 12.31 | 2.11 | 289 | 0.301 | 9.5 (12) | 0.83 | 5.28 | 45 | 0 | 4.33 | 56.78 |
| r1 | C_brk_free | ds1 | 3.00 | 61.24 | 43.88 | 15.96 | 1.40 | 308 | 0.200 | 10.3 (12) | 0.52 | 4.55 | 96 | 0 | 3.75 | 61.14 |
| r1 | C_brk_free | ds5 | 2.60 | 57.43 | 43.01 | 12.31 | 2.11 | 289 | 0.301 | 9.5 (12) | 0.83 | 5.28 | 45 | 0 | 4.33 | 56.78 |
| r1 | D_pmin | ds1 | 3.00 | 70.28 | 44.81 | 23.09 | 2.37 | 305 | 0.339 | 10.2 (12) | 1.71 | 2.90 | 4 | 0 | 3.12 | 69.86 |
| r1 | D_pmin | ds5 | 2.60 | 68.62 | 45.00 | 20.64 | 2.98 | 293 | 0.426 | 9.9 (12) | 2.28 | 2.48 | 1 | 0 | 2.84 | 65.42 |
| dumpbase | direct p3.00 | ds1 | 3.00 | 72.47 | 44.92 | 25.00 | 2.55 | 348 | 0.364 | 11.3 (16) | 1.66 | 2.48 | 12 | 3 | 3.05 | - |
| r2 | base | ds1 | 3.00 | 72.47 | 44.92 | 25.00 | 2.55 | 348 | 0.364 | 11.3 (16) | 1.66 | 2.48 | 12 | 3 | 3.05 | 72.01 |
| r2 | base | ds5 | 2.60 | 68.78 | 45.00 | 20.79 | 2.99 | 296 | 0.428 | 10.0 (13) | 2.17 | 2.48 | 1 | 3 | 3.00 | 68.70 |
| r2 | A_cons | ds1 | 2.90 | 70.45 | 43.62 | 24.43 | 2.40 | 312 | 0.342 | 10.5 (12) | 1.66 | 2.90 | 0 | 0 | 3.92 | 70.36 |
| r2 | A_cons | ds5 | 2.55 | 68.91 | 44.32 | 21.59 | 3.00 | 299 | 0.429 | 10.0 (12) | 2.28 | 2.48 | 0 | 0 | 3.45 | 68.36 |
| r2 | A_on | ds1 | 3.00 | 72.47 | 44.92 | 25.00 | 2.55 | 349 | 0.364 | 11.3 (16) | 1.66 | 2.48 | 0 | 3 | 3.05 | 72.01 |
| r2 | A_on | ds5 | 2.60 | 68.78 | 45.00 | 20.79 | 2.99 | 296 | 0.428 | 10.0 (13) | 2.17 | 2.48 | 0 | 3 | 3.00 | 68.70 |
| r2 | A_off | ds1 | 3.00 | 72.33 | 45.00 | 24.78 | 2.55 | 347 | 0.364 | 11.2 (16) | 1.66 | 2.43 | 11 | 0 | 2.80 | 72.04 |
| r2 | A_off | ds5 | 2.55 | 68.35 | 43.40 | 21.93 | 3.02 | 298 | 0.432 | 10.0 (13) | 2.28 | 2.38 | 1 | 0 | 4.07 | 68.28 |
| r2 | A_maxb | ds1 | 2.90 | 70.57 | 43.58 | 24.59 | 2.40 | 312 | 0.343 | 10.5 (12) | 1.66 | 2.90 | 10 | 5 | 3.94 | 70.44 |
| r2 | A_maxb | ds5 | 2.55 | 69.00 | 44.25 | 21.74 | 3.01 | 301 | 0.430 | 10.1 (12) | 2.28 | 2.48 | 1 | 3 | 3.50 | 68.60 |
| r2 | D_pmin | ds1 | 2.90 | 70.62 | 43.54 | 24.67 | 2.41 | 312 | 0.344 | 10.4 (12) | 1.66 | 2.85 | 0 | 0 | 3.97 | 70.48 |
| r2 | D_pmin | ds5 | 2.55 | 68.67 | 44.16 | 21.51 | 3.00 | 294 | 0.429 | 9.9 (12) | 2.28 | 2.38 | 0 | 0 | 3.56 | 68.46 |
| r2 | E_nmax | ds1 | 2.90 | 71.71 | 44.25 | 25.00 | 2.46 | 316 | 0.352 | 10.4 (12) | 1.97 | 2.79 | 0 | 0 | 3.50 | 71.60 |
| r2 | E_nmax | ds5 | 2.55 | 68.67 | 44.16 | 21.51 | 3.00 | 294 | 0.429 | 9.9 (12) | 2.28 | 2.38 | 0 | 0 | 3.56 | 68.49 |
| r3 | E_fw2 | ds1 | 3.05 | 71.68 | 44.67 | 24.50 | 2.51 | 315 | 0.358 | 10.3 (12) | 1.86 | 2.69 | 0 | 0 | 3.22 | 71.50 |
| r3 | E_fw2 | ds5 | 2.60 | 68.36 | 42.65 | 22.62 | 3.09 | 300 | 0.441 | 10.0 (12) | 2.28 | 2.38 | 0 | 0 | 4.57 | 68.29 |
| r3 | E_fw3 | ds1 | 3.05 | 71.70 | 44.31 | 24.81 | 2.58 | 325 | 0.369 | 10.5 (12) | 1.91 | 2.79 | 0 | 0 | 3.46 | 71.55 |
| r3 | E_fw3 | ds5 | 2.75 | 68.72 | 43.97 | 21.68 | 3.07 | 312 | 0.439 | 10.3 (12) | 2.28 | 2.48 | 0 | 0 | 3.69 | 68.39 |
| r3 | E_fpw4 | ds1 | 2.90 | 71.34 | 44.94 | 23.89 | 2.51 | 303 | 0.359 | 10.1 (12) | 1.66 | 2.90 | 0 | 0 | 3.04 | 71.15 |
| r3 | E_fpw4 | ds5 | 2.45 | 67.24 | 42.94 | 21.28 | 3.02 | 278 | 0.431 | 9.5 (12) | 2.07 | 3.67 | 0 | 0 | 4.38 | 66.99 |
| r3 | E_freest | ds1 | 3.00 | 71.46 | 45.00 | 23.93 | 2.54 | 363 | 0.362 | 11.5 (12) | 1.66 | 2.59 | 0 | 0 | 2.93 | 71.40 |
| r3 | E_freest | ds5 | 2.60 | 64.24 | 44.94 | 16.56 | 2.74 | 383 | 0.391 | 12.0 (12) | 1.24 | 1.66 | 0 | 0 | 3.04 | 64.08 |
| r3 | E_c01 | ds1 | 3.15 | 72.52 | 45.00 | 25.00 | 2.52 | 356 | 0.359 | 11.1 (12) | 1.97 | 2.48 | 0 | 0 | 2.78 | 72.24 |
| r3 | E_c01 | ds5 | 2.60 | 70.11 | 44.99 | 22.06 | 3.06 | 363 | 0.437 | 11.3 (12) | 2.07 | 2.07 | 0 | 0 | 3.01 | 70.03 |
| r3 | E_c03 | ds1 | 2.85 | 70.54 | 44.87 | 23.26 | 2.42 | 265 | 0.345 | 9.3 (12) | 1.86 | 3.05 | 0 | 0 | 3.08 | 70.24 |
| r3 | E_c03 | ds5 | 2.55 | 66.06 | 43.29 | 20.00 | 2.77 | 219 | 0.395 | 8.0 (11) | 2.28 | 4.24 | 0 | 0 | 4.14 | 65.75 |
| r3 | E_n11 | ds1 | 2.90 | 71.22 | 44.35 | 24.44 | 2.43 | 294 | 0.347 | 9.9 (11) | 1.86 | 2.90 | 0 | 0 | 3.43 | 71.02 |
| r3 | E_n11 | ds5 | 2.55 | 68.66 | 44.16 | 21.51 | 2.99 | 290 | 0.428 | 9.7 (11) | 2.28 | 2.38 | 0 | 0 | 3.56 | 68.59 |
| r4 | E_c01 | ds1 | 3.15 | 72.52 | 45.00 | 25.00 | 2.52 | 356 | 0.359 | 11.1 (12) | 1.97 | 2.48 | 0 | 0 | 2.78 | 72.42 |
| r4 | E_c01 | ds5 | 2.60 | 70.11 | 44.99 | 22.06 | 3.06 | 363 | 0.437 | 11.3 (12) | 2.07 | 2.07 | 0 | 0 | 3.01 | 70.03 |
| r4 | E_c005 | ds1 | 3.20 | 72.52 | 45.00 | 25.00 | 2.52 | 360 | 0.360 | 11.2 (12) | 1.97 | 2.48 | 0 | 0 | 2.80 | 72.46 |
| r4 | E_c005 | ds5 | 2.55 | 70.24 | 44.42 | 22.73 | 3.09 | 370 | 0.442 | 11.4 (12) | 2.23 | 1.97 | 0 | 0 | 3.39 | 70.16 |
| r4 | E_c0 | ds1 | 3.15 | 72.54 | 45.00 | 25.00 | 2.54 | 360 | 0.363 | 11.2 (12) | 2.07 | 2.38 | 0 | 0 | 2.82 | 72.41 |
| r4 | E_c0 | ds5 | 2.50 | 70.49 | 44.11 | 23.23 | 3.15 | 370 | 0.449 | 11.4 (12) | 2.02 | 2.38 | 0 | 0 | 3.59 | 70.28 |
| dump | direct p3.15 | ds1 | 3.15 | 72.54 | 45.00 | 25.00 | 2.54 | 360 | 0.363 | 11.2 (12) | 2.07 | 2.38 | 0 | 0 | 2.82 | - |
| dump | direct p2.50 | ds1 | 2.50 | 60.96 | 33.13 | 25.00 | 2.83 | 369 | 0.404 | 11.4 (12) | 2.59 | 2.28 | 0 | 0 | 10.91 | - |
| dump | direct p3.15 | ds5 | 3.15 | 62.56 | 45.00 | 14.70 | 2.86 | 372 | 0.409 | 11.4 (12) | 1.66 | 3.31 | 0 | 0 | -2.14 | - |
| dump | direct p2.50 | ds5 | 2.50 | 70.49 | 44.11 | 23.23 | 3.15 | 370 | 0.449 | 11.4 (12) | 2.02 | 2.38 | 0 | 0 | 3.59 | - |
| r5 | F_fw2 | ds1 | 3.20 | 72.35 | 44.73 | 25.00 | 2.62 | 366 | 0.374 | 11.3 (12) | 1.97 | 2.43 | 0 | 0 | 3.17 | 72.24 |
| r5 | F_fw2 | ds5 | 2.70 | 69.85 | 44.69 | 21.96 | 3.20 | 374 | 0.457 | 11.5 (12) | 1.97 | 2.79 | 0 | 0 | 3.20 | 69.68 |
| r5 | F_fw3 | ds1 | 3.20 | 72.06 | 44.92 | 24.54 | 2.60 | 363 | 0.371 | 11.4 (12) | 1.86 | 2.48 | 0 | 0 | 3.05 | 71.83 |
| r5 | F_fw3 | ds5 | 2.70 | 69.85 | 43.56 | 23.04 | 3.25 | 374 | 0.464 | 11.5 (12) | 1.97 | 2.90 | 0 | 0 | 3.96 | 69.53 |
| r5 | F_mwin150 | ds1 | 3.15 | 72.53 | 45.00 | 25.00 | 2.53 | 360 | 0.361 | 11.2 (12) | 2.07 | 2.48 | 0 | 0 | 3.00 | 72.43 |
| r5 | F_mwin150 | ds5 | 2.50 | 70.65 | 43.96 | 23.55 | 3.15 | 370 | 0.449 | 11.4 (12) | 2.02 | 2.38 | 0 | 0 | 3.70 | 70.38 |
| r5 | F_mwin300 | ds1 | 3.15 | 72.54 | 45.00 | 25.00 | 2.54 | 360 | 0.363 | 11.2 (12) | 2.07 | 2.38 | 0 | 0 | 2.82 | 72.41 |
| r5 | F_mwin300 | ds5 | 2.50 | 70.65 | 43.96 | 23.55 | 3.15 | 370 | 0.449 | 11.4 (12) | 2.02 | 2.38 | 0 | 0 | 3.70 | 70.38 |
| r5 | F_avg2 | ds1 | 3.25 | 72.51 | 45.00 | 25.00 | 2.51 | 357 | 0.358 | 11.2 (12) | 2.33 | 2.48 | 0 | 0 | 2.93 | 72.37 |
| r5 | F_avg2 | ds5 | 2.50 | 70.43 | 44.15 | 23.16 | 3.13 | 372 | 0.447 | 11.4 (12) | 2.07 | 2.38 | 0 | 0 | 3.57 | 70.20 |
| r5 | F_avg4 | ds1 | 3.25 | 72.30 | 44.83 | 25.00 | 2.47 | 355 | 0.353 | 11.2 (12) | 2.28 | 2.48 | 0 | 0 | 3.11 | 72.14 |
| r5 | F_avg4 | ds5 | 2.45 | 70.32 | 44.17 | 23.05 | 3.10 | 366 | 0.443 | 11.3 (12) | 2.28 | 2.38 | 0 | 0 | 3.55 | 70.16 |
| r5 | F_m10 | ds1 | 3.15 | 72.54 | 45.00 | 25.00 | 2.54 | 360 | 0.363 | 11.2 (12) | 2.07 | 2.38 | 0 | 0 | 2.82 | 72.41 |
| r5 | F_m10 | ds5 | 2.50 | 70.49 | 44.11 | 23.23 | 3.15 | 370 | 0.449 | 11.4 (12) | 2.02 | 2.38 | 0 | 0 | 3.59 | 70.28 |
| r5 | F_m4 | ds1 | 3.15 | 72.54 | 45.00 | 25.00 | 2.54 | 358 | 0.363 | 11.1 (12) | 2.07 | 2.38 | 0 | 0 | 2.93 | 72.41 |
| r5 | F_m4 | ds5 | 2.50 | 70.34 | 44.03 | 23.16 | 3.15 | 370 | 0.450 | 11.4 (12) | 2.02 | 2.38 | 0 | 0 | 3.65 | 70.16 |
| r6 | G_s10 | ds1 | 3.05 | 72.51 | 45.00 | 25.00 | 2.51 | 370 | 0.359 | 11.4 (12) | 2.07 | 2.38 | 0 | 0 | 2.81 | 72.31 |
| r6 | G_s10 | ds5 | 2.40 | 71.18 | 44.57 | 23.46 | 3.15 | 367 | 0.450 | 11.3 (12) | 1.86 | 2.43 | 0 | 0 | 3.29 | 70.74 |
| r6 | G_s30 | ds1 | 3.20 | 72.27 | 45.00 | 24.73 | 2.54 | 361 | 0.362 | 11.2 (12) | 1.97 | 2.38 | 0 | 0 | 2.94 | 72.09 |
| r6 | G_s30 | ds5 | 2.65 | 68.82 | 42.97 | 22.68 | 3.18 | 368 | 0.454 | 11.3 (12) | 2.28 | 1.97 | 0 | 0 | 4.36 | 67.71 |
| r6 | G_dlo | ds1 | 3.05 | 71.46 | 45.00 | 24.01 | 2.45 | 364 | 0.350 | 11.3 (12) | 1.86 | 2.48 | 0 | 0 | 2.69 | 71.08 |
| r6 | G_dlo | ds5 | 2.55 | 69.60 | 45.00 | 21.53 | 3.07 | 372 | 0.439 | 11.4 (12) | 1.86 | 2.54 | 0 | 0 | 2.26 | 69.12 |
| r6 | G_dhi | ds1 | 3.20 | 72.58 | 44.99 | 25.00 | 2.59 | 360 | 0.370 | 11.2 (12) | 1.97 | 2.38 | 0 | 0 | 3.00 | 72.58 |
| r6 | G_dhi | ds5 | 2.50 | 70.65 | 43.96 | 23.55 | 3.15 | 370 | 0.449 | 11.4 (12) | 2.02 | 2.38 | 0 | 0 | 3.70 | 70.34 |
| r7 | H_s5 | ds1 | 3.00 | 72.56 | 45.00 | 25.00 | 2.56 | 370 | 0.366 | 11.4 (12) | 2.28 | 2.38 | 0 | 0 | 2.99 | 72.48 |
| r7 | H_s5 | ds5 | 2.35 | 70.64 | 43.76 | 23.73 | 3.15 | 370 | 0.449 | 11.4 (12) | 1.76 | 2.17 | 0 | 0 | 3.83 | 70.55 |
| r7 | H_s10 | ds1 | 3.10 | 72.55 | 45.00 | 25.00 | 2.55 | 368 | 0.365 | 11.4 (12) | 2.07 | 2.38 | 0 | 0 | 2.81 | 72.49 |
| r7 | H_s10 | ds5 | 2.35 | 71.28 | 44.17 | 23.95 | 3.16 | 371 | 0.452 | 11.4 (12) | 1.97 | 2.17 | 0 | 0 | 3.56 | 71.08 |
| r7 | H_s15 | ds1 | 3.10 | 72.57 | 45.00 | 25.00 | 2.57 | 359 | 0.367 | 11.2 (12) | 1.97 | 2.38 | 0 | 0 | 2.85 | 72.50 |
| r7 | H_s15 | ds5 | 2.50 | 70.85 | 44.74 | 22.97 | 3.15 | 367 | 0.450 | 11.3 (12) | 1.97 | 2.48 | 0 | 0 | 3.18 | 70.23 |
| r8 | I_n6c45 | ds1 | 2.70 | 68.34 | 43.09 | 20.47 | 4.78 | 115 | 0.286 | 5.6 (6) | 2.69 | 6.31 | 0 | 0 | 4.27 | 68.02 |
| r8 | I_n6c45 | ds5 | 2.50 | 65.80 | 42.27 | 18.04 | 5.50 | 108 | 0.344 | 5.5 (6) | 1.97 | 5.80 | 0 | 0 | 4.82 | 64.80 |
| r8 | I_n7c45 | ds1 | 2.80 | 68.00 | 44.19 | 20.36 | 3.45 | 146 | 0.298 | 6.4 (7) | 2.59 | 5.43 | 0 | 0 | 3.54 | 67.91 |
| r8 | I_n7c45 | ds5 | 2.50 | 65.95 | 45.00 | 16.77 | 4.18 | 139 | 0.357 | 6.2 (7) | 2.28 | 5.69 | 0 | 0 | 2.21 | 64.17 |
| r8 | I_n7c0 | ds1 | 2.70 | 68.96 | 41.98 | 24.22 | 2.76 | 164 | 0.316 | 6.6 (7) | 2.90 | 4.76 | 0 | 0 | 5.01 | 68.85 |
| r8 | I_n7c0 | ds5 | 2.50 | 66.86 | 44.72 | 18.97 | 3.18 | 166 | 0.389 | 6.7 (7) | 2.69 | 5.49 | 0 | 0 | 3.19 | 65.91 |
| r8 | I_n9c0 | ds1 | 2.90 | 70.90 | 44.34 | 24.22 | 2.34 | 247 | 0.335 | 8.5 (9) | 2.69 | 2.90 | 0 | 0 | 3.44 | 70.44 |
| r8 | I_n9c0 | ds5 | 2.40 | 68.44 | 42.18 | 23.24 | 3.01 | 246 | 0.431 | 8.5 (9) | 2.48 | 3.42 | 0 | 0 | 4.88 | 67.44 |
| r9 | J_ref | ds1 | 3.10 | 72.55 | 45.00 | 25.00 | 2.55 | 368 | 0.365 | 11.4 (12) | 2.07 | 2.38 | 0 | 0 | 2.81 | 72.49 |
| r9 | J_ref | ds5 | 2.35 | 71.28 | 44.17 | 23.95 | 3.16 | 371 | 0.452 | 11.4 (12) | 1.97 | 2.17 | 0 | 0 | 3.56 | 71.08 |
| r9 | J_anc1 | ds1 | 3.05 | 72.58 | 45.00 | 25.00 | 2.58 | 368 | 0.368 | 11.4 (12) | 2.07 | 2.38 | 0 | 0 | 2.87 | 72.47 |
| r9 | J_anc1 | ds5 | 2.40 | 70.38 | 44.18 | 23.06 | 3.13 | 364 | 0.448 | 11.3 (12) | 1.76 | 2.69 | 0 | 0 | 3.55 | 70.01 |
| r9 | J_anc2 | ds1 | 3.05 | 72.54 | 44.97 | 25.00 | 2.56 | 368 | 0.366 | 11.4 (12) | 2.07 | 2.38 | 0 | 0 | 3.01 | 72.38 |
| r9 | J_anc2 | ds5 | 2.35 | 70.72 | 43.71 | 23.85 | 3.17 | 367 | 0.452 | 11.3 (12) | 1.86 | 2.28 | 0 | 0 | 3.86 | 70.67 |
| r9 | J_anc1r15 | ds1 | 3.05 | 72.58 | 45.00 | 25.00 | 2.58 | 369 | 0.369 | 11.4 (12) | 2.07 | 2.38 | 0 | 0 | 2.99 | 72.48 |
| r9 | J_anc1r15 | ds5 | 2.35 | 70.99 | 43.84 | 23.99 | 3.16 | 367 | 0.451 | 11.3 (12) | 1.86 | 2.28 | 0 | 0 | 3.77 | 70.62 |
| r9 | J_pmin3 | ds1 | 3.10 | 72.52 | 45.00 | 25.00 | 2.52 | 369 | 0.361 | 11.4 (12) | 2.07 | 2.38 | 0 | 0 | 2.45 | 72.32 |
| r9 | J_pmin3 | ds5 | 2.40 | 70.94 | 45.00 | 22.82 | 3.12 | 368 | 0.446 | 11.4 (12) | 1.86 | 2.48 | 0 | 0 | 2.81 | 70.77 |
| r9 | J_pmin8 | ds1 | 3.05 | 72.57 | 45.00 | 25.00 | 2.57 | 371 | 0.367 | 11.5 (12) | 2.07 | 2.38 | 0 | 0 | 2.86 | 72.47 |
| r9 | J_pmin8 | ds5 | 2.40 | 70.62 | 43.76 | 23.70 | 3.16 | 371 | 0.451 | 11.4 (12) | 1.86 | 2.43 | 0 | 0 | 3.83 | 70.49 |
| r10 | K_d12 | ds1 | 3.10 | 72.55 | 45.00 | 25.00 | 2.55 | 368 | 0.365 | 11.4 (12) | 2.07 | 2.38 | 0 | 0 | 2.81 | 72.49 |
| r10 | K_d12 | ds5 | 2.35 | 71.06 | 43.44 | 24.45 | 3.17 | 368 | 0.453 | 11.3 (12) | 1.97 | 2.17 | 0 | 0 | 4.04 | 70.94 |
| r10 | K_d20 | ds1 | 3.15 | 72.59 | 45.00 | 25.00 | 2.59 | 367 | 0.369 | 11.4 (12) | 2.07 | 2.38 | 0 | 0 | 2.74 | 72.45 |
| r10 | K_d20 | ds5 | 2.35 | 71.28 | 44.17 | 23.95 | 3.16 | 371 | 0.452 | 11.4 (12) | 1.97 | 2.17 | 0 | 0 | 3.56 | 71.08 |
| r10 | K_d99 | ds1 | 3.15 | 72.59 | 45.00 | 25.00 | 2.59 | 365 | 0.370 | 11.3 (12) | 2.07 | 2.38 | 0 | 0 | 2.67 | 72.48 |
| r10 | K_d99 | ds5 | 2.35 | 71.28 | 44.17 | 23.95 | 3.16 | 371 | 0.452 | 11.4 (12) | 1.97 | 2.17 | 0 | 0 | 3.56 | 71.08 |
| r10 | K_d12_mw0 | ds1 | 3.05 | 72.59 | 45.00 | 25.00 | 2.59 | 369 | 0.371 | 11.4 (12) | 2.07 | 2.38 | 0 | 0 | 2.98 | 72.50 |
| r10 | K_d12_mw0 | ds5 | 2.35 | 71.10 | 43.49 | 24.44 | 3.17 | 370 | 0.453 | 11.4 (12) | 1.97 | 2.17 | 0 | 0 | 4.01 | 70.95 |
| final | direct p3.15 | ds1 | 3.15 | 72.59 | 45.00 | 25.00 | 2.59 | 365 | 0.370 | 11.3 (12) | 2.07 | 2.38 | 0 | 0 | 2.67 | - |
| final | direct p2.35 | ds1 | 2.35 | 63.09 | 35.27 | 25.00 | 2.82 | 365 | 0.402 | 11.3 (12) | 2.59 | 2.17 | 0 | 0 | 9.48 | - |
| final | direct p3.15 | ds5 | 3.15 | 62.99 | 45.00 | 15.06 | 2.93 | 374 | 0.418 | 11.5 (12) | 1.66 | 3.31 | 0 | 0 | -2.03 | - |
| final | direct p2.35 | ds5 | 2.35 | 71.28 | 44.17 | 23.95 | 3.16 | 371 | 0.452 | 11.4 (12) | 1.97 | 2.17 | 0 | 0 | 3.56 | - |
| r11 | L_min6 | ds1 | 3.10 | 72.59 | 45.00 | 25.00 | 2.59 | 365 | 0.370 | 11.3 (12) | 2.07 | 2.33 | 0 | 0 | 2.78 | 72.51 |
| r11 | L_min6 | ds5 | 2.40 | 71.12 | 45.00 | 22.98 | 3.14 | 371 | 0.449 | 11.4 (12) | 1.86 | 2.59 | 0 | 0 | 2.89 | 70.61 |
| base_final | direct p3.00 | ds1 | 3.00 | 72.47 | 44.92 | 25.00 | 2.55 | 348 | 0.364 | 11.3 (16) | 1.66 | 2.48 | 12 | 3 | 3.05 | - |
| base_final | direct p2.60 | ds1 | 2.60 | 66.41 | 38.63 | 25.00 | 2.78 | 362 | 0.396 | 11.8 (15) | 1.86 | 2.28 | 17 | 2 | 7.24 | - |
| base_final | direct p3.00 | ds5 | 3.00 | 61.95 | 45.00 | 14.26 | 2.69 | 292 | 0.385 | 9.7 (13) | 1.86 | 3.31 | 3 | 8 | -1.82 | - |
| base_final | direct p2.60 | ds5 | 2.60 | 68.78 | 45.00 | 20.79 | 2.99 | 296 | 0.428 | 10.0 (13) | 2.17 | 2.48 | 1 | 3 | 3.00 | - |
| r12 | F_fw2 | ds1 | 3.20 | 72.35 | 44.73 | 25.00 | 2.62 | 366 | 0.374 | 11.3 (12) | 1.97 | 2.43 | 0 | 0 | 3.17 | - |
| r12 | F_fw2 | ds5 | 2.75 | 68.79 | 45.00 | 20.61 | 3.19 | 374 | 0.455 | 11.5 (12) | 1.97 | 3.00 | 0 | 0 | 2.19 | 67.67 |
| r12 | F_fw3 | ds1 | 3.20 | 72.06 | 44.92 | 24.54 | 2.60 | 363 | 0.371 | 11.4 (12) | 1.86 | 2.48 | 0 | 0 | 3.05 | - |
| r12 | F_fw3 | ds5 | 2.75 | 70.06 | 44.33 | 22.50 | 3.23 | 374 | 0.461 | 11.5 (12) | 1.97 | 2.90 | 0 | 0 | 3.45 | 69.06 |
| r12 | I_n6c45 | ds1 | 2.70 | 68.34 | 43.09 | 20.47 | 4.78 | 115 | 0.286 | 5.6 (6) | 2.69 | 6.31 | 0 | 0 | 4.27 | - |
| r12 | I_n6c45 | ds5 | 2.60 | 65.94 | 45.00 | 15.59 | 5.35 | 109 | 0.329 | 5.5 (6) | 1.97 | 6.11 | 0 | 0 | 2.88 | 64.97 |
| final6 | direct p3.10 | ds1 | 3.10 | 72.59 | 45.00 | 25.00 | 2.59 | 365 | 0.370 | 11.3 (12) | 2.07 | 2.33 | 0 | 0 | 2.78 | - |
| final6 | direct p2.40 | ds1 | 2.40 | 63.57 | 35.77 | 25.00 | 2.80 | 367 | 0.400 | 11.4 (12) | 2.38 | 2.07 | 0 | 0 | 9.15 | - |
| final6 | direct p3.10 | ds5 | 3.10 | 62.91 | 45.00 | 14.96 | 2.95 | 374 | 0.422 | 11.5 (12) | 1.66 | 3.31 | 0 | 0 | -2.20 | - |
| final6 | direct p2.40 | ds5 | 2.40 | 71.12 | 45.00 | 22.98 | 3.14 | 371 | 0.449 | 11.4 (12) | 1.86 | 2.59 | 0 | 0 | 2.89 | - |
