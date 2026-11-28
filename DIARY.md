# DIARY — BC Hacks FSAE EV lift-and-coast challenge

Step-by-step record of all work. Newest entries at the bottom. Dates are absolute.

---

## 2026-11-28 — Session 1

### 1. User request: "how well would a looped transformer do on this?" (link to HF Space dlouapre/looped-transformers)

- Read the article (David Louapre, "Looped Transformers: Thinking twice with the same weights", 25 Nov 2026) via its source file in the Space repo. Key points taken from it:
  - A looped transformer repeats a shared block of layers; depth of computation is decoupled from parameter count.
  - The author's toy experiments (~1M params, chain-following task): reach depends on layers *applied*, not stored; loops add no memorisation capacity (~2 bits/param regardless); at equal compute a non-looped model does as well.
  - Variable-loop training (random 1–6 passes) lets pass count be chosen at test time; a gate between passes keeps norms stable.
- Looked at the project folder. Contents: `readme_bc_hacks_fsae_ev_challenge.md`, `test.py` (official scorer), the challenge brief `.docx`, `Data for Algorithm/` (5 telemetry CSVs of 13,750 rows = 22 laps at 10 Hz, plus `track.csv`, 994 rows at 1 m), `Data for HID opperation/` (3 single-lap CSVs).
- Read the brief (unzipped `word/document.xml`). No ML restriction and no innovation criterion. Deliverables: strategy algorithm + physical/simulated driver interface.
- The scorer (`test.py`): `step(telemetry, track) -> {"lift_cue": 0|1}` at 10 Hz. Per scenario: pace 45 pts (full if ≤ +3 s vs no-cue run, zero at +33 s), energy 25 pts (SoC gain over the no-cue run capped at 25 points, or automatically full if the no-cue run already ends ≥ 25%), chatter 8 pts, spatial F1 7 pts. Hard gates (score 0): final SoC < 2%, terminal voltage < 392 V, power > 75 kW. Public weights 1.0/1.0/1.2/1.2/1.1; hidden 22-lap composite weight 2.5.
- `pandas` was not installed in the global Python (3.13.5). Made a throwaway venv in the session scratchpad with `uv` (numpy, pandas, matplotlib).
- Ran `test.py --public-only --data-dir "Data for Algorithm"` on simple strategies (official scorer numbers):

| Strategy | Weighted /85 | ds1 | ds2 | ds3 | ds4 | ds5 |
|---|---|---|---|---|---|---|
| never cue | 48.22 | FAIL (SoC −1.8%, 387 V) | 78.00 | 78.00 | 78.00 | FAIL (SoC −2.4%, 315 V) |
| cue 10–15 m before brake zone (latched to brake) | 53.30 | 51.28 | 71.14 | 71.14 | 71.14 | FAIL (367 V) |
| cue 10–25 m | 57.05 | 27.71 | 72.71 | 62.56 | 72.71 | 46.38 |
| cue 10–40 m | 30.75 | 29.43 | 29.43 | 35.48 | 29.43 | 29.43 |
| cue 10–85 m | 31.69 | all 31.69 (60–100 s slower, ~93% SoC, 1161 chatter events) | | | | |
| cue only when throttle ≤ 5 in 10–85 m | 45.40 | FAIL | 73.23 | 73.80 | 73.25 | FAIL |

- Answer given: a looped transformer is a poor fit (no multi-hop structure, deterministic known scorer, no labels, gate risk, 1 ms budget). Recommended rule + search.

### 2. User: "im looking to do ML tho"

- Proposed: fast simulator → scenario generator → teacher search → student model → hard safety shield → numpy export. Looped transformer only as a variable-compute showcase.

### 3. User (switched model to claude-fable-5-2): "any better ideas? do research online for better options"

- Web research (6 searches, 3 papers read through sub-agents). Findings:
  - TU/e papers (arXiv 2412.15379, 2603.02339): optimal lift-and-coast is a threshold switch on a "price of energy" co-state; threshold found by bisection, adapted online by PI feedback. No ML in either.
  - "Tiny Recursive Control" (arXiv 2512.16824): ~1.5M-param weight-shared block refining a control plan by simulate → error → correct. No baselines, no equal-compute comparison, no code.
  - Distilling a solver into a network drifts without DAgger; shielded RL is the standard safety pattern.
- Recommendation: learn the energy price (one number), fixed rule turns it into cues, shield on top. Looped planner optional.

### 4. User: "Yes, build it." — and chose "Yes, keep a diary" when asked about DIARY.md

**4.1 Track and data analysis** (command: inline Python over `track.csv` and the 5 CSVs)

- 15 braking zones per lap (start m: 28, 96, 132, 235, 270, 348, 425, 484, 559, 677, 698, 772, 849, 858, 925).
- `dist_to_next_brake_m ≤ 90` on 95.5% of the lap. It exceeds 90 only in three short stretches: 133–145 m, 560–587 m, 926–932 m.
- The spatial-F1 window (10–85 m before a zone, brake = 0) covers 58.2% of all rows.
- All five datasets have identical brake rows (34.1% of rows brake > 0, 31.2% brake > 1), so the driver's brake points are a fixed function of lap distance.
- Share of window rows where the driver is on throttle (> 5%): ds1 94%, ds2 70%, ds3 62%, ds4 69%, ds5 85%.
- Logged energy per lap: ds1 ~0.30 kWh (dies on lap 16), ds2/ds4 ~0.13, ds3 0.30 for laps 1–7 then 0.058, ds5 ~0.21.

**4.2 What the scorer's structure implies** (reasoning from `simulate_trace`, to be confirmed by search)

- Chatter is counted per stretch between `dist > 90` resets, so only 3 resets per lap. More than 2 cue switches per stretch are events; budget is 176 events per 22 laps. One cue pulse per braking zone (15/lap) = 24 events/lap, so the 8 chatter points are gone after ~7 laps. Up to 3 pulses per lap are free.
- Datasets whose no-cue run already ends ≥ 25% SoC (ds2, ds3, ds4) get the 25 energy points for free. There the best plan is to stay quiet: 78 pts from never cueing, more only from F1 without chatter.
- Datasets that end below 25% (ds1, ds5) need +25 SoC points for full energy marks. Time lost grows roughly with the square of coast length while energy saved grows linearly, so many short coasts beat a few long ones. Chatter points are sacrificed there.
- So the key online decision is a forecast: will this stint end ≥ 25% without help? That is where the learned model goes.

**4.3 Environment**

- Created project venv: `uv venv .venv`; installed numpy 2.5.5, pandas 3.1.1, matplotlib, numba 0.68.1.

**4.4 Fast simulator** — `solution/fastsim.py`

- Re-implements `simulate_trace` + `evaluate_scenario` on plain Python lists (reuses `test.py`'s own CSV loader). Accepts either a `step` function or a precomputed cue array.
- Check against the official numbers above: never-cue 48.22, window 10–25 m 57.05, window 10–15 m 53.30 — every per-dataset score, SoC, min voltage and chatter count identical.
- Speed: 5 scenarios × (baseline + strategy) in 0.3 s, versus ~20 s for `test.py`.
- Copied the three reference strategies to `solution/baseline_zero.py`, `baseline_window15.py`, `baseline_window25.py`.

**4.5 First coast experiments** — `solution/explore1.py`

- Found the driver's brake onsets (brake > 1 rising edges): 25–29 per lap, positions shift lap to lap. Only ~15 of them sit at the track's braking zones; the rest are mid-corner dabs at low power.
- Uniform "coast k steps (0.1 s each) before every onset" on ds1: k=1 → +6.9 % SoC for +1.5 s; k=2 → +14.0 % / +4.6 s; k=3 → +20.6 % / +8.9 s; k=4 → +26.6 % / +14.3 s. Time cost grows faster than energy, as expected.
- Step-by-step look at one 4-step coast before the 235 m zone (ds1, lap 2): saves 0.113 % SoC, costs 0.024 s. The simulator snaps speed back to the logged value at the first brake row, so a coast that ends at the brake point loses time only during the coast itself.

**4.6 Failed shortcut** — `solution/explore2.py`

- Tried to build per-onset tables (energy, time) from "all onsets coast k" runs and pick lengths with a price. Predicted Δt 0.61 s vs actual 6.39 s on ds1: adjacent onsets interact, so the attribution was wrong. Dropped.

**4.7 Compiled simulator** — `solution/simnb.py`

- numba version of the cue-array simulator: 0.18–0.20 ms per 22-lap run (vs ~30 ms pure Python), max abs difference vs the Python simulator = 0 on all five datasets with a random cue array.

**4.8 Teacher searches** (what is the best achievable score?)

- `teacher.py` — coordinate ascent over one coast length per track zone (15 numbers), objective = score. Local optima: ds1 58.94 (3 zones only, chatter-free), ds2 78.87, ds3 78.62, ds4 78.83, ds5 54.74 (all zones). Weighted 70.33.
- `explore4.py` — per-zone curves measured one zone at a time are exactly additive (predicted = actual to 2 decimals). Price sweep over all 15 zones on ds1: best 57.84 (+16.8 % SoC for +6.0 s, chatter points lost). Most efficient zones: the fast straights at 235, 425, 559, 772 m (≈0.9 % SoC per 2 steps for 0.15–0.19 s over the stint).
- `teacher_q.py` — exact search of the chatter-free structure: one pulse per chatter segment (3 per lap), all 108 zone triples × all coast lengths 0–30 from the additive tables. Best triple 235 / 772 / 132 m: weighted **71.32** (ds1 59.68, ds2–4 78.76, ds5 58.94). So three longer lifts per lap beat short lifts at every corner, because they keep the 8 chatter points.
- `teacher_q2.py` — same with the HMI rule "no cue where corner radius < 40 m". Clean straight before each zone (m): 28:22, 96:35, 132:0, 235:39, 270:11, 348:0, 425:58, 484:3, 559:36, 677:17, 698:0, 772:13, 849:33, 858:0, 925:20. Best triples 235/925/96 (70.90) and 235/849/96 (70.82). **Chosen: 96 m, 235 m, 849 m.** Ceiling with this structure ≈ 70.8 (never-cue 48.22, best static rule 57.05).

**4.9 Decision: policy structure**

- Three cue pulses per lap (zones at 96, 235, 849 m), each latched (one pulse per pass), so chatter is impossible by construction. More zones (425, 559, 28, 925, 677, 772, 270 in that order) are switched on only when the energy need is large.
- Price rule for the pulse length. In this simulator the marginal trade-off works out to: coast when time-to-brake ≤ T* = κ·m·v² / (η·price·E_1%), i.e. kinetic energy over a price of energy. Power cancels out of the formula. This is the co-state threshold of the TU/e papers.
- A learned "brain" sets the price once per lap; a deterministic guard and a voltage shield sit on top.

**4.10 Policy v0** — `solution/team_submission.py` (standalone, no imports beyond `math`), `solution/harness.py`

- 6–8 µs per step (budget 1 ms).
- Fixed-price runs (no brain, no guard), score per dataset:

| price | ds1 | ds2 | ds3 | ds4 | ds5 |
|---|---|---|---|---|---|
| 0.25 | 50.90 | 78.86 | 77.28 | 78.86 | 54.43 |
| 0.5 | 54.75 | 78.71 | 78.87 | 78.71 | 56.01 |
| 1.5 | 58.71 | 78.65 | 78.76 | 78.65 | 53.74 |
| 5.0 | FAIL (SoC 1.6 %) | 78.65 | 78.74 | 78.65 | 53.64 |

- Best fixed price per dataset gives weighted 70.63, against the 70.8 ceiling. So the price is the thing worth learning: ~1.5 for ds1, ~0.25–0.4 for ds2–4, ~0.5 for ds5.
- Bug found and fixed: at very low prices the cue started inside a corner and a radius < 40 m patch then killed the pulse (non-monotonic results). Now a cue may only start inside the clean straight before its zone (`CLEAN_M`).
- Online bookkeeping in the policy: estimate of energy saved (within ~0.3 % SoC of the truth), estimate of time lost (~10 % high), internal resistance from voltage sag (exactly 0.500 / 0.625).

**4.11 SoC guard**

- First version projected "driver keeps consuming like the worst recent lap" with no cap. On ds1 this projects −48 % and the guard went all-in: ds1 fell to 44.3. Reason: ds1's logged car runs out on lap 16, so its early rate cannot continue.
- Fix: the logged car can never use more than its own pack, so the no-cue finish has a floor. From the public data (positive logged energy up to ~5.2 kWh, simulator baseline up to 5.16 kWh) I set `B_FLOOR = −7 %`. Guard target finish SoC 2.8 % (gate is 2.0 %).
- With guard and default price 1.5: ds1 58.72, ds2 78.65, ds3 78.80, ds4 78.65, ds5 55.55 → weighted **70.44**. (An attempt to estimate the floor online from a logged/simulated energy ratio was wrong — logged `cum_energy` counts negative power, my estimate did not — so the floor is a constant.)

**4.12 Ten-zone mode check**

- With the radius rule, switching on all 10 usable zones on ds1 gives at best 54.2 (+14 % SoC, +6.5 s, chatter lost). Three zones give 58.7 at +5.5 % and ~54.7 at +9.8 %. So three zones are better up to a need of about 10 % SoC; beyond that the extra zones win.

**4.13 Scenario generator** — `solution/gen.py`

- Builds 22-lap stints lap by lap from six style pools (attack = ds1 laps 1–15, lift-coast = ds2, push = ds3 laps 1–7, recover = ds3 laps 8–22, noisy = ds4, time-optimal = ds5), with per-phase internal resistance ×1.0 or ×1.25 and a power scale.
- Check: rebuilding ds2 and ds5 lap by lap reproduces their baselines exactly (29.81 %, −2.39 %).
- Bug fixed in `fastsim.baseline`: the cache was keyed by `id(scenario)`, and Python reuses ids, so different scenarios got the same baseline. Now stored on the object. (Public-dataset results above were not affected: those objects stay alive.)
- Three kinds: single-style (25 %), composite of 2–5 phases (35 %), and "endgame" (40 %) = composite rescaled so the logged car finishes nearly empty with high resistance in the last phases, like the hidden test's description. Any plan whose logged energy exceeds 5.3 kWh is rescaled too (not physically possible otherwise).

**4.14 Hindsight labels** — `solution/labels.py` (16 processes)

- For each stint: 11 prices × {0, 3, 7} extra zones with the real policy, keep the best. 96 stints in 47 s.
- First result: single 70.7 hindsight / 70.2 guard-only; composite 67.4 / 66.3; **endgame 52.6 / 29.1 — the guard-only policy failed a gate on 47 % of endgame stints, every time the voltage gate.** Even the hindsight best sat at exactly 392 V.
- Cause: the shield predicts terminal voltage from the power the driver asks for, and I estimated that power as current × a voltage guessed from the simulator's SoC. The logged voltage can differ from that guess by 10–20 %, so power was underestimated and the shield fired too late.
- Fix: the power estimate now calibrates itself online. After every normal step the policy compares the energy the simulator actually booked (from `cum_energy_kwh`, minus the catch-up term it can compute exactly) with its own prediction, and keeps a running ratio `k_pow` over the last ~10 s. The shield also uses the instantaneous resistance and a 4 V margin (was 2 V).

**4.15 Shield hardening at lap and phase jumps**

- After the first calibration fix the voltage-gate failures on endgame stints dropped from 47 % to 6 %. The remaining failures all sat at lap or phase boundaries of generated stints, where the driver style or the internal resistance jumps and the slow running ratio `k_pow` is stale.
- Fix, three parts:
  1. Two-speed calibration: a slow ratio (`k_pow`, EMA 0.99) and a fast one (`k_fast`, EMA 0.85). The shield uses the larger of the two.
  2. A "risky" flag: during the first 25 ticks of a lap, or whenever fast and slow disagree by more than 3 %, the shield adds 10 % to its power estimate (4 % otherwise).
  3. A hard upper bound on any power estimate, `current × (588 − 0.42 × current)`, so a bad ratio can never produce a nonsense number.
- Result: **0 gate failures** in 240 fresh stints, then again 0 in 300 and in 400. (Correction added later: these runs all used seeds from 1000 upward, the same range I later used to choose `derate_hold`, so they were not truly unseen. The honest unseen-seed test is in 4.28 and it did find failures.)

**4.16 Windows multiprocessing crash (my mistake)**

- I ran a multiprocessing script by piping it to Python on standard input. On Windows the worker processes start by re-importing the main script, which is impossible for `<stdin>`, so every worker crashed and was restarted in a loop: 12.9 MB of tracebacks before I stopped the task.
- Rule from then on: every script that uses a process pool lives in a real `.py` file with an `if __name__ == "__main__":` guard.

**4.17 Second label set** — `solution/labels2.py` → `labels_train.pkl`

- 640 generated stints (seeds 20000–20639), now with the guard ON and the shield in its final form, and only the price as the label: 12 prices (0.2, 0.25, 0.3, 0.4, 0.5, 0.65, 0.8, 1.0, 1.25, 1.5, 2.0, 3.0). The extra-zone count was dropped as a label because in the first set 93 of 96 stints preferred 0 extra zones; the guard now decides escalation on its own.
- The policy logs its 18 features at the start of every lap, so each stint gives up to 22 training rows.
- Honest finding from this set: the best price in hindsight for each stint scores 61.44 on average; the best single fixed price scores 61.00. **The whole prize for predicting the price perfectly is +0.44 points.** The score is flat in the price once the guard and shield are in place.

**4.18 The brain** — `solution/train_brain.py`

- Small neural network, 18 inputs → 32 → 16 → 1 output (ReLU), predicting the logarithm of the price once per lap. Inputs: lap progress, laps left, state of charge now and in the "no cue" shadow run, energy per lap (last, mean of 3, mean, max, min), share of time at full throttle and off throttle, peak power, internal-resistance estimate, energy saved so far, time lost so far, and three naive projections of the finish.
- Target: soft label, a softmax (temperature 0.3) over the 12 prices' hindsight scores, turned into an expected log price. Median target price 0.68.
- Trained in numpy (Adam, cosine learning rate from 3e-3, 40 epochs), validation split by stint so laps of one stint never sit on both sides.
- Error in log price: train 0.213, validation 0.280; always predicting the mean gives 0.404. So the network learns something real.
- Weights are written straight into `team_submission.py` as Python lists between the `# <<BRAIN_BEGIN>>` and `# <<BRAIN_END>>` markers; the forward pass is plain Python. The submission imports only `math`, is about 32 kB, and takes 6–8 µs per call (official scorer measured 0.012 ms).
- A copy of the submission from before the weights went in is kept as `solution/team_submission_nobrain.py`.

**4.19 What the brain is worth (measured, not hoped)**

- Public sets (fast simulator): ds1 57.40, ds2 78.68, ds3 78.85, ds4 78.67, ds5 55.73 → weighted **70.25**. Never-cue is 48.22, the best static rule 57.05, the hindsight teacher ceiling about 70.8.
- 400 fresh stints: brain 61.35 (single-style 71.61, composite 64.30, endgame 54.76), 0 gate failures. Fixed price 0.5: 61.22. Fixed price 1.5: 61.02.
- So the brain adds between +0.1 and +0.45 points over a well-chosen constant. The structure (three latched pulses per lap), the SoC guard and the voltage shield carry the result. This is written down plainly so nobody presents the network as the reason for the score.

**4.20 Robustness edits to `team_submission.py`**

- `_num(d, key, default)`: every telemetry and track value goes through a reader that returns the default for a missing key, `None`, a non-number or NaN. A junk packet can no longer crash `step`.
- Playback fallback: if the first packet the policy ever sees is on a lap later than 1 (the live single-lap files start at lap 10, 21 or 22), there is no lap history for the brain's features. In that case the price is a constant: 0.4 if SoC is below 15 %, otherwise 0.7, until two laps of history exist.
- Extra keys in the returned dictionary for the driver display: `cue_reason` ("lift", "derate" or empty), `price`, `low_soc`, `volt_margin_v`, `guard_active`. The scorer only reads `lift_cue`.
- Public score unchanged after these edits: 70.25.
- Side note: a test that fed junk packets and then a lap-22 packet into the same policy object showed a price of 0.05. That is an effect of reusing one object across unrelated packets; the scorer loads a fresh module per scenario. Not chased further.

**4.21 Derate hold (anti-flicker on the voltage cue)** — `solution/compare2.py`

- Idea: once the shield fires, keep the cue on for a few ticks so it does not flicker on/off at 10 Hz.
- Hold 0 / 2 / 4 / 8 ticks: public 70.25 / 70.26 / 70.26 / 70.26; 300 fresh stints 60.71 / 60.78 / 60.80 / 60.80; zero gate failures in all four.
- Chosen default: `derate_hold = 4` (0.4 s). Small gain, steadier light for the driver.

**4.22 Partial-brake rows — decision to leave the shield condition alone**

- The simulator coasts only when cue = 1, throttle > 5 % and brake ≤ 1 %. I considered firing the shield only at brake = 0 so the display never asks for a lift while the brake is touched.
- Counted rows with 0 < brake ≤ 1 and throttle > 5: 1.2–2.3 % of all rows, with power up to 58.5 kW. Those rows can pull the voltage under the gate, so the shield must cover them. Condition stays `brake ≤ 1`.

**4.23 Live single-lap files** — `solution/hid_playback.py`

- Replayed the three files in `Data for HID opperation/` through `step`, row by row, as the live judging will.
- The files are odd inside: 626 rows cover the lap distance about three times (about 6 m per row instead of about 1.6 m).
- Tests 1 and 3: nine short lift pulses, none under braking and none in a tight corner.
- Test 2 (low SoC): ten "derate" rows, three of them with a little brake applied. In raw playback the logged voltage is not produced by my cue, so the resistance estimate means little there; the cue is still the safe side.

**4.24 User messages during the build**

- "You can spawn subagents if you want, not fable subagents tho" → subagents allowed, never on the Fable model.
- "enable remote control on this session then continue" → Remote Control switched on for this session (state "on"). The first attempt was rejected because a hook had added a field to the call; sent again exactly as the hook shaped it, accepted.

**4.25 Official scorer, final file**

- Command (from the project root):
  `.venv/Scripts/python.exe -W ignore test.py --strategy solution/team_submission.py --data-dir "Data for Algorithm" --plots-dir solution/eval_plots --json-out solution/results.json`
- The private judging file is not in the folder, so the scorer ran the five public sets.

| Scenario | Gate | Time orig → mine | End SoC orig → mine | Min V orig → mine | Chatter | Score |
|---|---|---|---|---|---|---|
| ds1_unmanaged | PASS | 1423 → 1429 s | −1.8 → 6.0 % | 387 → 416 V | 0 | 57.40 |
| ds2_lift_coast | PASS | 1422 → 1422 s | 29.8 → 30.2 % | 438 → 439 V | 0 | 78.68 |
| ds3_hard_push | PASS | 1422 → 1424 s | 28.0 → 30.9 % | 446 → 449 V | 0 | 78.85 |
| ds4_noisy_ir | PASS | 1422 → 1422 s | 29.8 → 30.0 % | 423 → 423 V | 0 | 78.67 |
| ds5_time_optimal | PASS | 1422 → 1428 s | −2.4 → 5.4 % | 315 → 401 V | 22 | 55.73 |

- **Weighted auto score 70.26 / 85** (the other 15 points are the live driver-display judging). Identical to my fast simulator, scenario by scenario.
- Note on ds1 and ds5: with no cue both fail a gate (final SoC below 2 %, voltage below 392 V) and score 0, which is why never-cue totals only 48.22; my runs finish at 6.0 % and 5.4 % with 416 V and 401 V minimum.
- Plots are in `solution/eval_plots/`, the full numbers in `solution/results.json`.

**4.26 Independent review**

- Started a review of `team_submission.py` by a separate agent on the Opus model (not Fable, as the user asked), given the code, `test.py` and the challenge text, not my conclusions. Findings and what I did about them follow below.

**4.27 Re-check of the final defaults, and a second opinion**

- `compare2.py 300 '[{}]'` with `derate_hold = 4` as the default: public 57.40 / 78.68 / 78.85 / 78.67 / 55.73 → 70.26; 300 stints: single 70.18, composite 64.21, endgame 54.90, all 60.80, zero gate failures.
- Asked the advisor (stronger reviewer model) before closing. Its points: (1) the hidden-file branch of the official scorer had never been run; (2) my "zero failures" claim used the same seeds I tuned on; (3) the brain may emit prices outside its training range; (4) wait for the independent review; (5) fill the diary gaps. All five acted on below.

**4.28 Unseen seeds: three voltage failures found, cause, fix** — `solution/final_check.py`, `solution/diag_fail.py`

- New script `final_check.py`: 2,000 generated stints from seeds 50000–51999 (never used before), records gate failures and the range of prices used.
- Result with the file as it stood: mean 61.72 (single 71.57, composite 65.80, endgame 54.77), **3 gate failures, all voltage** (seeds 50249, 50944, 51209; minimum 391.3 / 386.0 / 389.7 V). 0.15 % of stints, but each one is a zero.
- Row-by-row trace (`diag_fail.py`): all three happen in the first second of a new lap, in a high-resistance phase, with state of charge between 11 % and 28 %. At the lap seam the logged current and logged power stop matching: e.g. current falls 129.8 → 111.6 A while power rises 53.9 → 58.0 kW (415 V per amp before, 520 V after). My generator stitches laps taken from different points of the public stints, so the logged voltage jumps at every seam. The shield's power estimate was calibrated on the old lap and came out 6 kW low (56.9 vs 62.9 kW). In two cases the shield was already holding the cue on; when the hold ran out it released for one tick to "look", and that single tick dipped under 392 V.
- Whether the real hidden file has such seams is unknown (it is a composite of five named phases). A single bad tick zeroes a scenario worth 2.5 of 8 weight, so I protect against it.
- Fix in `team_submission.py`: at every lap change the fast calibration is wiped and a counter `cal_fresh` is set to 0. Until two new calibration samples have been measured on the new lap, the shield assumes the hard upper bound for power (current × full-pack voltage minus sag), i.e. the worst jump that is physically possible. New options `seam_factor` (0 = hard bound) and `seam_samples` (2). Backup of the file before this change: `solution/team_submission_pre_seam.py`.
- Variants on the same 2,000 stints:

| Variant | Public | 2,000 unseen stints | Gate failures |
|---|---|---|---|
| lap-start rule off | 70.26 | 61.74 | 2 |
| factor 1.30, 2 samples | 70.30 | 61.79 | 0 |
| hard bound, 2 samples (chosen) | 70.30 | 61.79 | 0 |
| factor 1.30, 4 samples | 70.30 | 61.78 | 0 |
| hard bound, 4 samples | 70.30 | 61.78 | 0 |

- The rule costs nothing (the first braking zone is 28 m after the line, so a cautious first few ticks lose almost no time) and the lowest voltage over all 2,000 stints rose from 386.0 V to 396.9 V. Lowest final SoC 2.83 % (gate 2.0 %).

**4.29 Price range of the brain**

- Logged the smallest and largest price used. Generated stints: 0.21 to 1.77, inside the training range 0.2–3.0. Public ds1: up to 6.34, outside it (the old clip allowed 0.05 to 20).
- Added a clamp to the training range (`price_lo = 0.2`, `price_hi = 3.0`). Effect: ds1 57.70 → 57.59, public 70.30 → 70.28, generated stints unchanged (61.79, 0 failures). Kept the clamp: 0.02 points is a cheap price for a bounded output on inputs the network has never seen. (Clamp at 2.0: 70.27.)

**4.30 Hidden-file branch of the official scorer**

- `final_check.py` also writes generated endgame stints as `BC_Hacks_hidden_judging_stress_test.csv` (with a `stint_phase` column) into `solution/_hidden_check/<seed>/` together with a copy of `track.csv` — deliberately NOT into `Data for Algorithm`, where a fake hidden file would change every later official run — and calls `test.py --hidden-only` on it.
- Three stints (before the fixes of 4.28/4.29): official and fast simulator agree to the cent: 54.43, 56.51, 56.45; baseline SoC −2.3 / −3.3 / −1.8 % → 10.2 / 14.9 / 13.9 %; lowest voltage 279 / 256 / 267 V without cue → 400 / 402 / 402 V with it. So the per-phase resistance path of the real scorer works with the submission.

**4.31 Official scorer again, after the fixes of 4.28 and 4.29** (this replaces the table in 4.25 as the current result)

| Scenario | Gate | Time orig → mine | End SoC orig → mine | Min V orig → mine | Chatter | Score |
|---|---|---|---|---|---|---|
| ds1_unmanaged | PASS | 1423 → 1428 s | −1.8 → 6.1 % | 387 → 416 V | 4 | 57.59 |
| ds2_lift_coast | PASS | 1422 → 1422 s | 29.8 → 30.2 % | 438 → 439 V | 0 | 78.68 |
| ds3_hard_push | PASS | 1422 → 1424 s | 28.0 → 30.9 % | 446 → 449 V | 0 | 78.85 |
| ds4_noisy_ir | PASS | 1422 → 1422 s | 29.8 → 30.0 % | 423 → 423 V | 0 | 78.67 |
| ds5_time_optimal | PASS | 1422 → 1428 s | −2.4 → 5.4 % | 315 → 401 V | 22 | 55.68 |

- **Weighted auto score 70.28 / 85.** `solution/results.json` and the plots in `solution/eval_plots/` were regenerated by this run.
- Hidden-file branch again on the three generated stints: official = fast simulator, 54.43 / 56.44 / 56.45, all PASS, lowest voltage 400–402 V.
- Live-lap playback again (`hid_playback.py`): tests 1 and 3 unchanged (9 pulses, no cue under braking or in tight corners). Test 2 (low SoC) now shows 12 derate rows (was 10), 3 with a little brake, because of the more careful lap-start rule; same caveat as in 4.23.

**4.32 Independent review: findings and what I did** (reviewer: separate agent on Opus; about 21 minutes, 44 tool calls; it tested against `test.py`'s own `simulate_trace`)

Nothing found in three categories: no way to crash `step` (it fuzzed every telemetry/track key with missing, None, NaN, ±inf, strings, lists, huge values, laps going backwards or jumping, no `total_laps`); the power gate cannot fail (the scorer clamps power at 75 kW); the returned dictionary cannot be misread. Findings, in its order of severity, with my action:

1. **Guard ignores the measured SoC once the −7 % floor binds** (high). If the true no-cue finish is below −7 %, the guard never reacts. It showed failures on ds1 with power scaled ×1.16 and ×1.22. My checks (`solution/scaled_ds1.py`, `solution/review_check.py`): on my own "extreme" stints (no-cue finish −13 % to −8 %, 600 stints) there was no SoC failure, but scaled ds1 failed already at ×1.08 (finish 1.57 %). The reviewer's suggested fix (drop the floor near the end; my option `floor_release_laps`) did not rescue those cases and cost 0.54 points on the public sets (ds1 57.59 → 54.64), because ds1's last laps really do use less than the recent ones. Lower floors (−9, −11) did not help either. Left off.
   - **What fixed it: a "limp home" rule that uses no projection at all.** Seen in the failing runs: the car ended at 0.86 % in every case, because the voltage shield holds everything once the pack is flat. So: when the measured gate SoC is down to `2.3 % + 0.25 % × laps still to go`, the cue stays on (released only if SoC is 0.4 % above that line again). Coasting costs 0.15 kW, so the 2 % gate cannot be lost from there. Options `limp`, `limp_soc`, `limp_per_lap`; output `cue_reason = "limp"`.
   - Result: scaled ds1 ×1.08 / 1.12 / 1.16 / 1.22 finish at 2.67 / 2.59 / 2.64 / 2.48 % (scores 47.8 / 38.5 / 36.8 / 33.7 instead of 0); scaled ds5 unchanged and fine (2.3–4.6 %). Public 70.28 unchanged, 1,000 normal stints 61.45 unchanged, 600 extreme stints 52.57 unchanged (the rule never triggers there).
2. **A jump in the logged energy counter at a stitched seam poisons the calibration** (medium-high). The scorer books `max(0, Δcum)` in one step; my calibration then pinned `k_pow` at 1.35 for ~40 s and the lap-energy history contained the jump. Fix: any step that books more than 0.003 kWh (about 108 kW) is treated as a counter jump, kept out of both calibrations and out of the lap-energy history (it still counts in the measured SoC).
   - Test `solution/stitch_test.py`, public files stitched at lap 11/12 without re-basing the counter:

| Stitch | Jump | No-cue finish | Before the review fixes | Now |
|---|---|---|---|---|
| ds2 + ds1 | +1.90 kWh | −5.5 % | FAIL SoC (0.81 %) | pass, 2.69 %, score 31.7 |
| ds1 + ds5 | 0 | −20.1 % | FAIL SoC (1.72 %) | pass, 2.57 %, score 50.7 |
| ds3 + ds5 | 0 | −3.2 % | pass, 56.1 | pass, 56.1 |
| ds5 + ds1 | +1.05 kWh | −4.9 % | FAIL SoC (1.83 %) | pass, 2.65 %, score 40.9 |
| ds4 + ds1 | +1.90 kWh | −5.6 % | pass, 48.2 | pass, 54.3 |
| ds2 + ds5 | +0.85 kWh | −3.0 % | pass, 53.6 | pass, 54.0 |

   - This matters: stitching public-style files is a plausible way to build the hidden composite, and the version before the review would have scored 0 on half of these.
3. **Shield input is not conservative under current-sensor noise** (medium). The formula equals the scorer's; but the power estimate comes from the noisy current while the scorer uses clean power. On ds4 the real voltage was up to 3.95 V under my prediction (margin is 4 V); with twice the noise 8.5 V. Added option `cur_hold` (use the largest current of the last N ticks) and clamped the current used in the upper bound at 700 A (above 1,400 A the bound went negative). Choice of `cur_hold` and margin is being measured on the vast.ai box (4.33).
4. **Lap-start rule can hold the derate until the driver lifts** (medium, points only): measured cost was nil in 4.28; ds1 chatter 0 → 4. Left as is.
5. **Latch does not guarantee ≤ 2 switches per chatter segment** (medium, points): derate pulses and escalation zones share segments with the primary pulses (ds5 22 events ≈ 1 point). Added option `derate_bridge` (keep a derate cue on while the driver is briefly off the throttle); being measured on the box.
6. Guard's saving model is optimistic at very low prices (low-medium): not changed; the limp rule now covers the shortfall.
7. **Guard used starting SoC, the gate does not** (low-medium): guard now computes in the gate's own terms, `100 − (22 / logged laps) × energy / pack`. Identical for 22-lap files starting at 100 %.
8. Shadow speed is one step late after a coasting step, so the "time lost" feature reads about 10 % low (low): only a brain input; left.
9. Live single-lap start: baseline SoC is double-counted and the guard does nothing on a single lap (low): the brain is not used for the first two laps after a mid-stint start (fixed fallback price), and the shield and limp rule do not depend on history. Left.

- Files: backup before these edits `solution/team_submission_pre_review.py`. `gen.py` got a module constant `ENDGAME_RANGE` (default unchanged, 5.05–5.30 kWh) so tests can ask for over-budget stints.
- Live-lap playback with the new rules: tests 1 and 3 as before; test 2 (lap 21, SoC 8.1 → 4.6 %): 17 pulses, 10 derate rows, limp not triggered (line is 2.8 % there).

**4.33 User: "do your training and stuff on a vast.ai box"**

- Honest note first: the present workload is small (network trains in seconds, 2,000 stints take ~1.5 minutes on this PC's 16 processes). The box is useful for much larger evaluation sets and a bigger label set.
- Account check (read-only): CLI 1.11.0, credit $37.62, one existing instance of another project (61319800, exited) — not touched.
- Asked the user before renting (it costs money): approved offer 60784337 (64-core EPYC, 113 GB, Denmark, $0.16/h).
  - Instance 63064785 created; it sat at "Preparing GPUs" for ~4.5 minutes, then "Error: GPU error, unable to start instance". Destroyed it (never ran).
- Asked again for a replacement; user: "yes, up to .30/hr, and why arent you using the gpu?"
  - Answer given: the network is tiny (18→32→16→1, ~14,000 rows) and trains in seconds on CPU; the time goes into the simulator with the policy in the loop, which is branching step-by-step code that scales across CPU cores (one stint per core). A GPU would need the simulator and policy rewritten as a batched tensor program; only worth it for a much bigger model or reinforcement learning on millions of stints.
  - Rented offer 44455688: instance **63066133**, 64-core EPYC 7702, ~32 GB RAM, Missouri, $0.182/h, label `bchacks-liftcoast`. Running after ~6 minutes (it showed "resolve host: cloud.vast.ai" while loading).
- User: "send off a subagent to figure this out while you continue experiments locally" → froze a snapshot (`bchacks_snapshot.tgz`: `test.py`, both data folders, `solution/*.py`; `team_submission.py` md5 8b10daeb…) and started a subagent (Opus, not Fable) to: set up Python on the box, reproduce the local reference numbers exactly (public 70.28; 1,000 stints 61.45; 600 extreme 52.57), then run the A/B job for `cur_hold`, `v_guard_margin` and `derate_bridge` on 6,000 normal + 3,000 extreme + 3,000 extra-noise stints, and bring the logs to `solution/vast_results/`.

**4.34 Box set-up report and first A/B job** (subagent on Opus; logs in `solution/vast_results/`)

- Box: Python 3.12.3, venv via `uv` at `/workspace/bchacks/.venv`, numpy 2.5.5, pandas 3.1.1, numba 0.68.1, matplotlib 3.11.2. `Pool(16)` → `Pool(60)` in the box copies only. The container's CPU quota is 61.4 CPUs (the host shows 128), memory limit 21.2 GiB (not the listed 32); peak use 4 GB. GPU: RTX 5070, 12 GB, driver 615.71.
- Verification: the box reproduced the local reference to the printed digit (public 70.28; 1,000 stints 61.45; 600 extreme stints 52.57). 36 s. Throughput about 70 stints/s.
- A/B job 1 (`vast_results/ab_review_options.log`), 6,000 normal + 3,000 extreme + 3,000 noisy-sensor stints (extra noise SD 4 A on the current), seeds 60000+:

| Option | Public | Normal | Extreme | Noise | Voltage failures (normal / extreme / noise) |
|---|---|---|---|---|---|
| baseline | 70.28 | 61.46 | 52.65 | 61.04 | 0 / 2 / 3 |
| `cur_hold` 3 | 70.28 | 61.43 | 52.58 | 61.00 | 0 / 2 / 4 |
| margin 6 V | 70.25 | 61.29 | 52.33 | 60.89 | 0 / 1 / 1 |
| `cur_hold` 3 + margin 6 V | 70.25 | 61.26 | 52.26 | 60.86 | 0 / 1 / 1 |
| margin 8 V | 70.17 | 61.11 | 51.96 | 60.71 | 0 / 1 / 0 |

- No SoC failures anywhere. But the larger samples found voltage failures again, and neither option removes them: a bigger margin costs 0.2–0.35 points and still leaves failures; `cur_hold` does nothing. So these are not "margin" problems.
- My mistake during this step: I uploaded new files and started job 2 while job 1 was still running its last two option sets (the `derate_bridge` rows). The harness re-reads `team_submission.py` for every stint, so those rows would have mixed two code versions. I stopped job 1 (rows above were complete before the upload and are valid) and restarted job 2 alone. A second slip: `pkill -f run_ab` matched my own remote shell and killed it; redone with the `[r]un_ab` pattern.

**4.35 Cause of the remaining voltage failures, and fixes** — `solution/diag_fail.py <suite> <seeds>`

- Reproduced locally (same seeds): extreme 62098, 62858; noise 61484, 61661, 62548.
- Cause A (extreme stints, at 6.5 m after a lap seam): the "fresh calibration" test of 4.28 counted samples. Two samples arrived at very low power (12 and 16 kW, driver barely on the throttle), which satisfied the count but carried too little energy to update the fast calibration (it needs a minimum of measured energy). The next tick was 64 kW with a 25 % jump in power per amp → 384 V. Fix: "fresh" now also requires the same minimum of measured energy that the fast calibration itself needs (`seam_den = 0.0008`), so "fresh" means "the estimate has really been updated on this lap".
- Cause B (noisy stints, mid-lap): power ramps up fast (throttle 42 → 73 % in five ticks) and the noisy current sensor reads low on the decisive tick (107 A when the true value was about 124 A). Taking the maximum of recent readings cannot help on a rising ramp. Checked whether throttle could serve as a second sensor: no, power versus throttle (or throttle × speed) scatters by ±50 %. Fix: new option `cur_ramp` — the shield adds a share of the last rise in current to the reading (a ramp that is under way continues for one more tick).
- The five failing stints: with the freshness fix alone the two extreme ones pass (lowest voltage 401 V) and the three noisy ones still fail; with `cur_ramp = 1.0` all five pass (402–404 V).
- A/B job 2 on the box measures the cost of `cur_ramp` 0 / 0.5 / 1.0, with and without margin 6 V and `derate_bridge` (`run_ab2.sh`).

**4.36 User: "use the gpu for the training round"**

- What I told the user: the gradient training of the network goes to the box's GPU (PyTorch, RTX 5070); the simulator rollouts that make labels and scores are step-by-step Python and stay on the CPU cores unless simulator and policy are rewritten as tensor code.
- New scripts for the training round (in `solution/`):
  - `train_brain_gpu.py` — PyTorch sweep on the GPU: 3 network sizes (32-16, 64-32, 64-64) × 4 label temperatures (0.15, 0.3, 0.6, 1.2) × 3 seeds = 36 networks, validation split by stint, each written as a JSON weight file.
  - `select_brain.py` — picks the network by closed-loop score on generated stints (the embedded network is the reference; a candidate with more gate failures is rejected).
  - `es_train.py` — fine-tunes the chosen network directly against the scorer with an evolution strategy (antithetic pairs, same stints for all candidates, held-out progress curve). Smoke-tested locally (2 generations).
  - `harness.fresh(..., _brain="file.json")` loads replacement weights; `train_brain.py --json` writes weights to a file instead of embedding; `review_check.py` reads its first seed from `SEED0` and prints failing seeds.
  - `round2.sh` — the whole round: option grid → 6,000-stint label set → GPU sweep → closed-loop selection → evolution strategy → final comparison on unseen stints.
- PyTorch (cu128 build, needed for the RTX 50 series) is being installed on the box.

**4.37 A/B job 2 on the box** (`solution/vast_results/ab2_shield_options.log`; same 12,000 stints as job 1; with the freshness fix of 4.35)

| Option | Public | Normal | Extreme | Noise | Voltage failures (normal / extreme / noise) |
|---|---|---|---|---|---|
| freshness fix only | 70.28 | 61.46 | 52.69 | 61.05 | 0 / 0 / 3 |
| `cur_ramp` 0.5 | 70.23 | 61.23 | 52.14 | 60.62 | 0 / 0 / 0 |
| `cur_ramp` 1.0 | 70.20 | 60.79 | 51.08 | 59.85 | 0 / 0 / 0 |
| `cur_ramp` 1.0 + margin 6 V | 70.12 | 60.57 | 50.63 | 59.57 | 0 / 0 / 0 |
| `cur_ramp` 1.0 + `derate_bridge` | 70.22 | 60.85 | 51.24 | 59.93 | 0 / 0 / 0 |

- Decisions:
  - Freshness fix: kept. Extreme failures 2 → 0, no cost (52.65 → 52.69).
  - `cur_ramp`: stays 0 for now. It removes the three noisy-sensor failures (0.1 % of stints with sensor noise about three times what ds4 has) but costs 0.23 points on every normal stint at 0.5 and 0.67 at 1.0. A certain loss of 0.2+ points is worse than a 0.1 % risk on a noise level the data does not show. Smaller settings (0.2, 0.35) are in the round-2 grid in case they are nearly free.
  - `derate_bridge`: on. Small but consistent gain (+0.06 normal, +0.16 extreme, +0.08 noise, +0.02 public), fewer cue switches.
- PyTorch on the box: first install failed with "No space left on device" (12 GB disk; uv's cache, its temp copy and the venv did not fit at once) and left a broken `torch` folder. Reinstalled with the cache on the same filesystem and hard links, cache deleted afterwards: torch 2.11.0+cu128, `cuda.is_available() = True`, RTX 5070, test matmul on the GPU ok. Disk 6.9 of 12 GB used.
- Public with the new defaults (`derate_bridge` on, freshness fix), local fast simulator: 57.59 / 78.68 / 78.85 / 78.67 / 55.77 → 70.30.
- Re-check of the stitched files and scaled stints with the current file: all six stitches pass (scores 31.7 / 50.8 / 56.2 / 40.9 / 54.3 / 54.1), scaled ds1 and ds5 all pass (final SoC 2.3–4.6 %).
- **Round 2 started on the box at 20:07 UTC** (`round2.sh`, `team_submission.py` md5 ce208ef3…): grid → small ramp test → 6,000-stint labels → GPU sweep → closed-loop selection → evolution strategy → final comparison.

**4.38 User: "make a private github repo for this and give access to these two users" (samueljyu07-eng, LY-dev1111)**

- `git init -b main` in this folder. `.gitignore`: `.venv/` (270 MB), `__pycache__/`, `*.pyc`. `.gitattributes`: `*.sh text eol=lf`, so `round2.sh` / `run_ab2.sh` keep LF line endings on checkout from Windows (CRLF would break them on the Linux box).
- Scanned the files (outside `.venv`) for API keys / tokens / passwords / private keys: none found. Largest file `solution/labels_train.pkl`, 27 MB (under GitHub's 100 MB limit).
- First commit `7e89b99`, 80 files.
- `gh` CLI is not installed, so the repo was made in the in-app browser after the user signed in to GitHub there: private repo `Idkbythispoint/BC-Hacks-CSCU-Partnership`, no README/.gitignore/license from GitHub.
- `git push -u origin main` with the stored Windows credentials: ok.
- Settings → Collaborators: invited `samueljyu07-eng` (Samuel Yu) and `LY-dev1111` (Le Yee), default write access. Both show "Pending invite" until they accept.
- Renamed the repo on GitHub to `Idkbythispoint/ubc-hackathon` (user request); `git remote set-url origin` updated, `git ls-remote` ok. Old URL redirects; pending invites carry over.

**4.39 Round 2 on the box: grid, ramp test, labels, GPU sweep, selection, evolution strategy** (logs in `solution/vast_results/r2_*.log`, `es_log.txt`, `round2b.out`)

- Grid (`r2_grid.log`, 4,000 normal + 1,500 extreme stints per setting, policy of 4.37): baseline 70.30 public / 61.38 / 52.80. `kappa` 0.55: 70.24 / 61.30 / 52.77. `kappa` 0.8: 70.31 / 61.43 / 52.80. `t_max` 2.2, 3.0, 3.5, `limp_per_lap` 0.15, `derate_hold` 8: no change at all (the pulses are price-limited, the limp rule never fires on these stints). Zero gate failures everywhere. Nothing adopted.
- Ramp test (`r2_ramp.log`, 6,000 / 3,000 / 3,000 noisy): `cur_ramp` 0.2 → 61.45 / 52.67 / 60.96 with 3 voltage failures in the noisy set (same seeds as before); 0.35 → 61.38 / 52.50 / 60.85 with 1. Not free and not a full fix, so `cur_ramp` stays 0.
- Labels (`r2_labels.log`): 6,000 stints × 12 prices in 848 s. Best fixed price 0.5 → 61.60; hindsight-best price per stint → 61.96. So everything a perfect price brain could add to that policy was 0.36 points (single 72.02 vs 71.9, composite 66.09 vs 65.9, endgame 55.15 vs 54.9).
- User (while this ran): **"use the gpu for the training round"**. Added `train_brain_gpu.py` (PyTorch, 3 sizes × 4 temperatures × 3 seeds = 36 networks on the RTX 5070).
  - First attempt would have taken hours (1.58 M rows, batch 512, 60 epochs). Changed to batch 8192 and 30 epochs, stopped the pipeline and restarted it from the GPU stage as `round2b.sh` at 20:44 UTC.
  - Result (`r2_train_gpu.log`): 36 models in 587 s on cuda, peak GPU memory 839 MB, validation RMSE 0.16–0.22 against 0.26–0.34 for predicting the mean.
- Closed-loop selection (`r2_select.log`, 2,000 unseen stints, seeds 400000+): best new network 62.253 against 62.197 for the embedded one (+0.056), zero gate failures. Public of the top networks 70.17–70.71.
- Evolution strategy on the score (`es_log.txt`, 30 pairs × 60 stints per generation, 60 processes): held-out mean 62.262 at the start, 62.313 after 5 generations, 62.356 after 10, 62.360 after 15, 62.338 after 20, 62.333 after 25. So about +0.07–0.10, inside the ceiling of 0.36 measured above.
- Stopped at generation 28 (21:24 UTC) because the policy changed underneath it (4.42 onwards): the price that network sets now only drives the first lap. Weights kept in `vast_results/sup_best.json` and `es_brain_best.json`, not embedded.
- SSH: the proxy address (`ssh5.vast.ai:24426`) started timing out; the direct address of the machine (`68.188.102.65:17565`) works and is used from here on.

**4.40 User: `/goal` "continue working on and improving this, getting the best scores you can, with the goal being to beat the base policy by 2x"; then "Once you reach 2x, continue working for 4x"; then "Get it as high as you can"**

- "Base policy" = never cue: 48.22 on the public sets (ds1 and ds5 score 0 there because the car runs flat).
- Said to the user: 2× on the public sets alone would be 96.4 of a possible 85, and 4× is impossible on any measure (the cap is 85 points). 2× is only reachable on the full-suite estimate, where the never-cue policy is assumed to fail the hidden stint (≈ 33.15, target 66.30).

**4.41 Small gains on the pulse policy (before the big change)** — all on the local fast simulator, zero gate failures

- "Tail": after a lift pulse the light stays on while the driver brakes or is still off the throttle (the cue changes nothing there, no extra switch, more of the lift window covered): public +0.24.
- `hold_all`: the same hold after any cue (also a voltage derate): +0.04 public, +0.23 on endgame stints.
- `primary_low` (0, 3, 14) with `low_mode_soc` 15: other pulse zones for stints whose no-cue finish is projected below 15 %: +0.11 public, +0.18 normal, +0.43 extreme.
- Tried and dropped: ending a pulse only above 1 % brake (`pulse_end_brk`, negligible), rapid short pulses (about 2 % per second of lap time and all chatter points lost), other zone triples (1, 3, 12 is already near the best for stints with full energy score), a perfect voltage shield (ceiling +1.4 on endgame stints only).
- Public after these: 58.13 / 78.96 / 79.16 / 78.94 / 56.33 → **70.69**. 640 normal stints 62.36, 320 extreme 53.68.

**4.42 Finding: rows where lifting costs no time** (`solution/binscan.py`, `rowrule_oracle.py`, `rowrule2.py`, `rowrule2.out`)

- Scan of 10 m lap bins (coast on every throttle-on row of one bin, every lap): many bins save energy at zero or negative time cost. ds1: 22 bins with more than 3 % per second, together +12.49 % SoC for +0.29 s. ds5: 17 bins, +8.64 % for −1.19 s. ds2: 14 bins, +6.94 % for −0.86 s.
- Why: the simulator pulls our speed towards the logged speed (`v = 0.75 v + 0.25 ref`). Where the logged car is already slowing down faster than a coasting car would, coasting leaves us *above* the logged speed. And any speed lost before a brake row is forgiven, because a brake row snaps our speed back to the logged one.
- Row rule (oracle version, uses the logged speed and power of the row): lift on a row if `energy saved (% SoC) > price × time lost (s)`, where the time lost is the speed gap times the number of rows it survives (until the next brake row, decaying 25 % per row).
  - No limit on switches (chatter score 0): ds1 69.2–71.1, ds5 73.2 at the right price (2.5–4 % per second), against 58.1 and 56.3 for the pulse policy. The stints with full energy score lose (72–73 against 79) because the 8 chatter points are gone.
  - Only the best pulse of each stretch kept (chosen in hindsight; chatter intact): ds1 68.5, ds5 65.0, ds2–4 79.3–79.5; public 74.56 at price 1.5.
- Chatter is all-or-nothing in practice: the row rule switches 80–95 times a lap and the budget is 176 events for the stint, so two laps of it cost all 8 points. Hence two modes: the row rule proper for stints that are clearly short of energy, and one well-placed pulse per stretch everywhere else.
- Advisor consulted before building (per the working rules): asked for the per-file reading above, a combined ceiling before engineering, a plausibility check on the distance counter, separate bookkeeping, and a re-run of all safety suites. All taken on board.

**4.43 What the policy can know online** (checked on the public files)

- Logged speed of the current row: `total_distance_m[i] − total_distance_m[i−1]` divided by 0.1 s reproduces it with an RMS error of 0.041 m/s. `g_long` integration is the fallback (0.16 m/s). The policy scores its own estimate on every row where the true value is known afterwards (non-coast rows) and switches the row logic off if the mean error passes 0.4 m/s (`row_trust`).
  - This also exposed an off-by-one in the old time bookkeeping (it used the current row's logged speed as the previous row's on coast rows).
- New bookkeeping (`save_acc` 2): saved energy now includes the catch-up energy of both runs, the no-cue shadow speed uses the right logged speed. Estimated against true at the end of the public stints: gain 8.55 vs 8.54 %, time 5.33 vs 5.33 s (before: 8.16 vs 8.54 and 5.99 vs 5.51). Public of the unchanged pulse policy 70.69 → 70.74.
- The public files are built from three lap templates (631, 610 and 634 rows) in the same order in all five files, with identical brake traces (25–29 brake applications per lap, many only 1–2 rows long). Lap energy is not constant: ds1 uses 6.4 % per lap for 15 laps and then crawls at 0.44 % (pack empty); ds3 uses 6.4 % for 7 laps and then 1.6 %.
- Three chatter stretches per lap (rows within 90 m of a braking zone): 145–559 m, 587–925 m, 932–132 m. 58 % of rows are in the lift window; 30 % of those have the throttle already off (the cue is free there).

**4.44 Online implementation in `team_submission.py`** (backups: `team_submission_pre_rowrule.py`, `_rowv1.py`, `_rowv2.py`)

- Row value: `_rowval()` (saving, time lost, speeds with and without the lift). Time to the next brake row comes from a *lap memory*: the brake points of the last 8 laps are kept, the remembered lap whose brake points agree with the current lap so far (within 4 m, at most 2 misses) predicts the next one; fallback is the track's braking zones.
  - Brake prediction compared at equal saving (forced row mode): last lap only → ds5 4.8 s lost for 25 %; track zones → 2.6 s; lap memory → 0.3–0.9 s; true brake rows (oracle) → 0.9 s. Lap memory is as good as the oracle.
- **Row mode** (`row_rule`): every row judged on its own, light also on in the lift window when the throttle is off (free), off while braking.
  - Price per lap from a response table: on every lap the policy tallies what each of 14 prices (0.8–30 % per second) would have saved and cost; the next lap's price is the one that saves what is still needed for +25.5 % by the finish, with a correction factor for realised against tabulated saving.
  - The plan assumes the logged car only has energy for `(SoC now − floor) / lap energy` more laps (ds1) and front-loads by 15 %.
  - Never pays more than 1.5 s per percent once more than 3 s are lost (a second costs 1.5 points there), unless the 2 % SoC gate needs it.
  - With time to spare, the weight of the lift-window term is raised (up to 30×).
  - Entered when the no-cue finish projected from the last lap *and* the last two laps is below 25 % + margin (0.5 + 0.08 per lap to go) on two laps in a row (immediately if 6 % below), and the pace is sustainable (finish above the physical floor); or when even 1.6 % per lap from here cannot reach 25 %. Never left once the chatter budget is spent.
- **Learned pulses** (`pulse_learn`, all other stints): a shadow run of the row rule finds the best pulse of each stretch; the next lap (or the remembered lap of the same type) puts its single pulse there. Value = energy (if the no-cue finish may end below 25 %) + lift-window term − price × time; the price follows a per-lap feedback that spends 2.8 s of the free 3 s by the finish. Lap 1 still uses the old zone pulses with the brain's price.
- Mistakes on the way:
  - First version entered row mode on ds2/ds4 from a noisy first-lap projection (23.7 % at 392 m, true 29.8) and on ds3 during the lap in which the driver changed pace: ds2 71.4, ds3 75.0. Fixed with the two-estimate / two-lap confirmation above.
  - Price controller without the energy horizon under-saved on ds1 (19.8 %, then nothing left to save).
  - Price wind-up in the pulse feedback (stuck at 60); capped at 3.

| Public (fast simulator) | ds1 | ds2 | ds3 | ds4 | ds5 | weighted |
|---|---|---|---|---|---|---|
| pulse policy of 4.41 | 58.13 | 78.96 | 79.16 | 78.94 | 56.33 | 70.69 |
| learned pulses only | 64.20 | 80.44 | 80.15 | 80.38 | 63.63 | 74.05 |
| learned pulses + row mode (default) | 69.01 | 80.44 | 80.21 | 80.38 | 74.36 | **77.08** |
| row mode also for unsustainable pace | 73.65 | 80.44 | 75.45 | 80.38 | 74.36 | 76.89 |

- First generated-stint check (local, 32 normal + 16 extreme, seeds 60000+): 71.11 and 69.75 (pulse policy on the same kind of stints: 62.4 and 53.7), zero gate failures.
- Cost to state plainly: in row mode the cue switches 80–95 times a lap. The scorer charges 8 points for that and it is still far ahead on points, but no driver could follow such a light. `row_rule: False` gives the drivable variant (74.05 public).
- Large A/B of old policy / learned pulses / default / row-for-all started on the box (3,000 normal + 1,500 extreme + 1,500 noisy stints each, `ab3_rowrule.log`).

**4.45 False row-mode entry and the fix** (`trace_gen.py 70003`)

- Generated stint 70003 (no-cue finish 29.1 %): two hot laps (5.0 and 4.5 % per lap) inside an otherwise 3.3 % stint pulled both projections below 25 %, row mode was entered and then chased +25 % energy that scores nothing: 69.8.
- Two changes: (1) in row mode with a no-cue finish above 25 % the rule switches to the lift-window objective (`row_energy` false: value = window term − price × time, price by the same time-budget feedback as the pulses); (2) optional `row_use_avg`: the stint-average pace must agree with the recent pace before entry. With both 80.2, with (1) alone 74.35.
- `row_use_avg` has a price: it blocks stints that turn low late (measured below), so it ended up off.

**4.46 Which mode on which stint** (`breakdown.py`, `regret.py`, `regret2.py`, local, seeds 70000–70095)

- `breakdown.py` 160 stints: default (row mode only for sustainable pace) 71.0; `row_sust_only: false` 73.2–73.4 (single 77.6, composite 72.0, endgame 71.9; pace ≈ 43, energy ≈ 24.5–25, chatter ≈ 1.5, lift window ≈ 4).
- `regret.py` 96 stints, same stint under different modes: auto 73.82 · pulses only 67.77 · row mode forced from lap 1 73.75 · sustainable-only 71.54 · best of pulses/row per stint 75.25.
  - Forcing row mode on a healthy stint costs about 5 points (75.3 against 80.4: −8 chatter, +3 lift window). Pulses on a low stint cost about 10.
  - Largest regrets (9–15 points) were stints that turn low late (70000, 70012, 70035, 70038, 70077), blocked by `row_use_avg`.
- `regret2.py` 96 stints, entry variants (all with `row_sust_only: false`):

| variant | all | single | composite | endgame |
|---|---|---|---|---|
| `row_use_avg` on | 73.82 | | | |
| off ("eager") | 74.04 | | | |
| eager, margins 0 / 0 | 74.21 | 78.21 | 72.86 | 72.50 |
| eager, margins 0.3 / 0.03 | 74.10 | | | |
| eager, `row_clear` 3 | 73.98 | | | |

- Adopted: `row_sust_only` false, `row_use_avg` false, margins 0.2 + 0.02 per lap (between the two best; zero margin looked too thin against ds2/ds4, whose true no-cue finish is 29.8 %). Zero gate failures in every variant, lowest voltage 401.3 V, lowest finish 19.15 %.
- `row_derate_hold` 0: the 4 extra ticks a voltage derate is held exist to stop flicker; in row mode the chatter score is gone anyway. 74.12 → 74.15.
- Public with these defaults: [73.65, 80.44, 75.49, 80.38, 74.36] → **76.90** (sustainable-only was 77.04–77.08: ds1 +4.8, ds3 −4.7). The generated stints, which stand in for the hidden one, favour the eager entry by about 2 points, so it stays.

**4.47 Box A/B on the row-rule file of 4.44** (`vast_results/ab3_rowrule.log`; 3,000 normal + 1,500 extreme + 1,500 noisy stints per row, zero gate failures in all 24,000 runs)

| variant | public | normal | extreme | noisy | lowest V | lowest finish |
|---|---|---|---|---|---|---|
| pulse policy of 4.41 | 70.69 | 61.95 | 53.79 | 61.76 | 393.2 | 2.62 % |
| learned pulses only | 74.05 | 67.01 | 60.47 | 66.67 | 393.1 | 3.56 % |
| + row mode, sustainable pace only | 77.04 | 71.24 | 66.90 | 71.03 | 394.3 | 13.10 % |
| + row mode for any low projection | 76.89 | 73.39 | 71.44 | 73.20 | 395.0 | 13.08 % |

- *(A line here claimed 2.2× against the never-cue baseline; that compared against a suite figure that assumes never-cue fails the hidden stint. Corrected in 4.57.)*

**4.48 Where the points still go** (`stints.py 96 70000`, `trace_gen.py`)

- 74 stints in row mode: mean 72.42 (pace 43.28, energy 24.75, chatter 0, lift window 4.39, 3.86 s lost). 22 stints in pulse mode: 79.98 (pace 44.80, energy 25, chatter 7.77, lift window 2.41).
- Three patterns behind the row-mode losses:
  1. *Turning low late* (70000: 10 laps at 1.7 % per lap, then 12 at 4.9 %; 70035: 15 laps at 3.1 %, then 4.8–6.7 %). The pulses have spent the free 3 s on the lift window by then, row mode starts with 5–9 laps left at the 1.5 %/s floor and ends 10–11 s down: 61–62 points. Row mode from lap 1 would have given 70–71, pulses alone 63–65.
  2. *Voltage derates at the end* (70054, 70092, 70038…): 200–380 forced lift ticks in the last 4–5 laps, 1.1–1.6 s per lap, on top of the planned saving; gain ends at 28–36 % where 25 % scores.
  3. *Price follows the pace* (70052, 70037): an eco lap between hot ones makes the plan think little is left to save and the price drops to the floor.
- A stint whose no-cue finish is just above 25 % (70026, 25.5 %) flipped between energy and window objective; in the energy laps the pulse price had been driven down to 0.3 %/s by the feedback and two laps cost 3.3 s: 76.05 where 80 was possible. 70065 (25.3 %) entered row mode on the last lap and lost 5 chatter points for 1.4 % of energy.

**4.49 Tried on these patterns**

- *Blend of last-lap and stint-average response table* (`row_tab_mix` 0.3 / 0.5 / 0.7 / 1.0): 74.17 / 74.09 / 74.02 / 73.91 against 74.15. No gain; left at 0.
- *Lower voluntary target on eight derate-heavy stints* (`seeds.py`): target 25.5 → 70.32, 20 → 71.24, 15 → 70.51. Lower targets mean more derate ticks (301 → 436 on 70054) but less time in total. Worth about +1 on such stints if one could know in advance that derates are coming; before the hot final phase nothing in the telemetry says so. Not adopted.
- *Higher cap on the lift-window weight* (`row_w_max` 100, 300): no change.
- *Window rule for spare time* (cue also on window rows that cost little time, price from a second response table so that the stint ends 2.6 s down; kept as `team_submission_f1or_experiment.py`): works as designed (ds1 1.30 → 2.61 s lost, ds5 1.89 → 2.62 s) but the lift-window score only moves 3.65 → 3.90 and 4.36 → 4.46; public 76.90 → 76.96. About 0.2 points per second, less than the risk of a late derate pushing the stint over 3 s. Dropped.
- *Late-entry guard and pulse time caps* (in the file, off by default until the large comparison is in): `row_min_laps` (no row-mode entry with fewer laps left), `pl_floor_e` (pulses pay at least 1.5 %/s once the time budget is gone, also in energy mode), `pl_lap_cap` (a lap may spend at most this multiple of its share of the time budget). 96 local stints: base 74.15 · min laps 6 / 9 / 12 → 74.23 / 74.31 / 74.32 · floor 74.19 · floor + cap 3 → 74.21 · floor + cap 2 + min laps 9 → 74.36.
- Box: `r3_entry.log`, 1,000 fresh stints (seeds 80000+), eight variants of the above plus entry margins.

**4.50 More small knobs, all inside ±0.1** (96 local stints)

- `row_front` (share of the energy horizon the plan uses: below 1 saves early, above 1 saves late) 0.85 / 1.0 / 1.15 / 1.3 → 74.15 / 74.22 / 74.24 / 74.04; public 76.90 / 76.91 / 76.82 (ds1 no longer reaches 25 % with late saving). Left at 0.85.
- `row_target` 25.2 instead of 25.5: 74.22, public 76.89. Left at 25.5.
- Conclusion: the row-mode controller sits on a plateau; none of these is distinguishable from noise on 96 stints.

**4.51 Advisor consultation and what followed**

- Advice: (1) run the official scorer now, since everything after the row rule rests on the fast simulator matching it; (2) put `row_derate_hold` back to 4 — +0.03 does not pay for a lower voltage minimum when one gate failure zeroes the stint; (3) judge variants with paired per-stint differences on fresh seeds, the 96 local seeds have been looked at too often; (4) score knobs as 0.69 × public + 0.31 × generated; (5) try holding the window-only pulse spend back until mid-stint as insurance against stints that turn low late; (6) then freeze.
- (1) Official run of the row-rule file: **76.90 / 85**, all five PASS, per-stint scores identical to the fast simulator (73.65 / 80.44 / 75.49 / 80.38 / 74.36). `results.json` and `eval_plots/` refreshed.
- (2) `row_derate_hold` back to 4.
- (3) `regret2.py` now prints the mean per-stint difference to the first variant with its paired standard error.
- Box `r3_entry.log`, 1,000 stints, seeds 80000+ (means only): base 73.62 · min laps 9 → 73.70 · min laps 12 → 73.59 · floor + cap 2 → 73.65 · floor + cap 2 + min laps 9 → 73.72 · floor + cap 3 + min laps 12 → 73.61 · margins 0/0 → 73.63 · margins 0.5/0.08 → 73.57.
- Box `r4_entry.log`, 2,000 stints, seeds 90000+, paired against base (73.69):

| variant | difference | paired SE | stints that differ |
|---|---|---|---|
| `row_min_laps` 9 | +0.098 | 0.016 | 63 |
| floor + lap cap 2 | +0.022 | 0.005 | 515 |
| floor + lap cap 2 + min laps 9 | +0.118 | 0.017 | 526 |
| floor + lap cap 2 + min laps 7 | +0.119 | 0.016 | 521 |
| the same + window pulses held back for the first 30 % | +0.074 | 0.016 | 738 |
| `row_derate_hold` 0 | +0.034 | 0.003 | 248 (lowest voltage 398.0 instead of 399.4) |

- (5) Holding the window-only pulses back (`pl_back` 0.3 / 0.45): ds2 80.44 → 79.93–80.13, ds4 80.38 → 79.89–80.01 (the price feedback needs laps to find its level again after the hold), public 76.70–76.79, and worse than no hold on the 2,000 stints. Removed from the file.
- The lap cap on pulse spending costs ds2 0.13 (public 76.86) for +0.02 on generated stints: left off (`pl_lap_cap` 0).
- **Adopted:** `row_min_laps` 7 (no row-mode entry with fewer than 7 laps to go: giving up 8 chatter points needs laps to pay back) and `pl_floor_e` (pulses never pay more than 1 s per 1.5 % once the time budget is gone, also when energy counts). Public unchanged at 76.90.
- Robustness checks on this file: `stitch_test.py` six stitched pairs all pass the gates (60.6–74.6); `scaled_ds1.py` ds1 and ds5 with power scaled ×1.08–1.22 all pass (71.9–74.4, finish 6.4–16.4 %); `hid_playback.py` on the three single-lap HID files gives 9–12 pulses in 3 laps, shortest 7 rows (pulse mode; three laps are too few for row mode).
- Docstring of `team_submission.py` rewritten to describe the row value, the two modes, the brain's remaining role and the shield.
- Running: `final_gate.log` on the box (4,000 normal + 2,000 extreme + 2,000 noisy stints, seeds 100000+, final file and its `row_rule: false` variant) and `final_check.py` locally (hidden-file branch of the official scorer).

**4.52 Validation of the final defaults** (file md5 `009ba80d…`)

- Official scorer again on this file: **76.90 / 85** (ds1 73.65 · ds2 80.44 · ds3 75.49 · ds4 80.38 · ds5 74.36, all PASS).
- `final_check.py` (`final_check_rowrule.out`): 2,000 unseen stints mean 73.83 (single 77.55, composite 73.49, endgame 72.26), zero gate failures, lowest finish 15.84 %, lowest voltage 399.5 V. Three generated stints written out as the hidden file and scored through the official scorer's hidden branch (IR ×1.25 by phase): 74.65 / 73.01 / 68.10, identical to the fast simulator.
- Box `final_gate.log` (seeds 100000+):

| variant | public | 4,000 normal | 2,000 extreme | 2,000 noisy | gate failures | lowest V |
|---|---|---|---|---|---|---|
| final file | 76.90 | 73.71 | 71.42 | 73.60 | 0 / 8,000 | 393.9 (noisy) |
| `row_rule: false` (one pulse per stretch, drivable) | 74.03 | 66.89 | 60.53 | 66.42 | **1** / 8,000 | 390.5 (noisy) |

- The one failure (`diag_fail_cfg.py noise 100130`, pulse-only variant): lap 21, pack resistance 0.625 Ω (power scale 1.27 × IR 1.25), throttle 71 → 82.5 % in one tick, logged power 49.4 → 59.9 kW; the noisy current reading (105 A) was about 10 A below the true value, so the shield predicted 397 V and the simulator saw 390.5 V. The default file passes the same stint (397.4 V) only because its cue pattern differs there; the shield is the same.
- How realistic is that noise? ds4 minus ds2 (same laps, ds4 with sensor noise): current SD 1.88 A (1st percentile −4.0 A, largest 7.4 A), speed SD 1.0 km/h, throttle SD 1.67 %. The noise suite adds SD 4 A on top of the generator's own noise, about 2.3× the real level; a −10 A error does not occur in ds4.
- Shield option that already exists but was off: `cur_ramp` (when the current is rising, assume it rises by that fraction of the last step again). With 0.5 or 1.0 the failing stint passes at 400.9 / 401.5 V and the public score stays 76.90. Box run `ramp_gate.log` on the same 4,000 + 2,000 seeds to price it.

**4.53 Ramp guard priced, tried, and taken out again**

- Box `ramp_gate.log`, same seeds as `final_gate.log`:

| `cur_ramp` | public | 4,000 normal | 2,000 noisy | lowest V (noisy) |
|---|---|---|---|---|
| 0 (final file) | 76.90 | 73.71 | 73.60 | 393.9 |
| 0.5 | 76.90 | 73.58 | 73.27 | 396.9 |
| 1.0 | 76.90 | 73.35 | 72.67 | 398.9 |
| 1.0, `row_rule: false` | 73.98 | 66.18 | 65.11 | 393.9 (no failure) |

- Set to 0.5 at first (3 V more margin under 2.3× noise for 0.13 points on generated stints) and ran the checks on that file: official 76.90, stitched and scaled stints pass, 2,000 extreme stints 70.92 with zero failures (`final_gate2.log`).
- Then `hid_playback.py`: on `hid_test_3_noisy_chatter.csv` the guard fired 23 derate rows (5 extra pulses in 3 laps) where the unguarded shield fires none; the logged bus voltage on those rows was 429–506 V. On the one file meant to show that noise does not make the light chatter, that is the wrong behaviour.
- Reckoning: the default file has no failure in 3,500 noisy stints at 2.3× the noise of ds4 (plus 14,000 others); the guard costs 0.13 points on every hidden-like stint for certain and adds flicker under noise. **Reverted to `cur_ramp` 0**; it stays as an option for anyone who expects a noisier current sensor than ds4's.
- Final file (md5 `b8701526…`, same content as the validated `009ba80d…` apart from line endings; `diff` against the box copy shows only the `cur_ramp` line). Official scorer once more: **76.90 / 85**, all PASS; `results.json` and `eval_plots/` are from this run.

**4.54 Box closed**

- All box logs copied to `solution/vast_results/` (`ab1_stopped.log`, `ab3_rowrule.log`, `r3_entry.log`, `r4_entry.log`, `final_gate.log`, `final_gate2.log`, `ramp_gate.log` added today).
- `vastai destroy instance 63066133 -y` → destroyed. `vastai show instances` lists only 61319800 (ai2c-humans, exited, not touched). Total cost of the box about $0.56 at $0.182/h.

**4.55 Where it stands**

| | public (official) | generated stints | gate failures |
|---|---|---|---|
| never-cue baseline | 48.22 | ≈ 0 on low stints (gates) → suite estimate ≈ 33.2 | — |
| pulse policy before the row rule (4.41) | 70.69 | 61.95 normal / 53.79 extreme / 61.76 noisy | 0 |
| final file | **76.90** | 73.71 normal / 71.42 extreme / 73.60 noisy | 0 / 8,000 (+ 2,000 in `final_check.py`) |

- Suite estimate with the scorer's weights (public 5.5, hidden stand-in 2.5): 0.6875 × 76.90 + 0.3125 × 73.7 ≈ **75.9**. On the public files alone the ratio to never-cue is 1.59×, and 2× there would need 96.4 of 85 possible points. 4× is impossible on any reading. *(The "2.3×" first written here assumed the never-cue policy scores 0 on the hidden stint; see 4.57 for the measured picture.)*
- What the points rest on: in low-battery stints the cue is switched row by row, 80–95 times a lap. The scorer takes its 8 chatter points for that and the stint still gains about 10; a driver could not follow such a light. `row_rule: false` is the followable variant (74.03 public, 66.9 on generated stints, one voltage failure in 8,000 at 2.3× sensor noise).
- The neural network's share is small: it sets the price on lap 1 and on stretches not yet learned. The gains since 4.38 come from the row value, the lap memory of brake points and the response-table price control, none of which is learned offline.
- Not built: the HMI deliverable (15 of the 100 points).
- Nothing committed since `432d08f`; all of today's work is uncommitted in the working tree.

**4.56 Second advisor consultation and last checks**

- Advice: tuning is finished; re-run the stitch and scaling checks on the exact final file (they had last run with `cur_ramp` 0.5, and before that without `row_min_laps` 7 / `pl_floor_e`); correct the table row in 4.55 that attached the 70.69 policy's generated-stint figures to 70.28 (done above); leave the unused knobs (`row_tab_mix`, `pl_lap_cap`, `row_use_avg`) in the file rather than re-validate after removing them; say plainly in the report what the score rests on.
- The advisor's earlier suggestion to hold the window-only pulses back tested worse (4.51) and was dropped; reverting `cur_ramp` was confirmed as the right call.
- Re-run on the final file (md5 `b8701526…`): `stitch_test.py` six pairs pass (61.7 / 73.9 / 74.6 / 74.0 / 60.6 / 64.1, lowest voltage 402 V, lowest finish 7.73 %); `scaled_ds1.py` eight scaled stints pass (71.9–74.4, lowest finish 6.35 %); `hid_playback.py` 9 / 12 / 9 pulses on the three HID laps, no derate rows on the noisy file.

**4.57 The 2× target, measured instead of estimated** (stop-hook feedback: the 2× claim rested on my own estimate of the base policy, not on the official scorer)

- The feedback is right. The only officially measured comparison so far was public: 76.90 against 48.22 = 1.59×. The base figure of 33.15 for the full suite silently assumed that never-cue scores 0 on the hidden stint.
- `official_suite.py 24 130000` (`official_suite_mix.out`): 24 generated stints from the normal generator mix, each written out as `BC_Hacks_hidden_judging_stress_test.csv` next to the five public files, and the **official scorer's full six-scenario suite** run for `baseline_zero.py` (never cue) and for the final `team_submission.py`. Numbers are the scorer's own "Weighted Auto Score".

| stand-in hidden stint | n | never-cue suite | ours suite | ratio |
|---|---|---|---|---|
| never-cue **fails** the hidden gates (all 12 are endgame-type) | 12 | 33.15 | 75.26 | **2.27×** (2.18–2.30) |
| never-cue passes the hidden gates | 12 | 52.96 | 76.16 | 1.44× (1.35–1.53) |
| all | 24 | 43.06 | 75.71 | 1.76× |

  - Our policy passed the gates on all 24 hidden stand-ins (62.5–80.6 on the hidden stint).
- `base_dist.py 1000 100000` (fast simulator, never-cue only): never-cue fails the gates on 100 % of 520 endgame-type stints, 32.7 % of composites, 24.0 % of singles; 65.8 % overall, mean score 24.1.
- What this means for the target:
  - If never-cue **fails** the real hidden stint, its suite score is exactly 33.15 and 2× needs 66.30, i.e. at least 43.0 on the hidden stint from us. We score 62–75 there with no failures in any validation run: 2× holds with margin.
  - If never-cue **passes** the real hidden stint it scores at least 53 there (45 pace + 8 chatter), its suite score is at least 49.71, and 2× would need 99.4 of 85 points. No policy can reach 2× in that case; a perfect 85 would be 1.71×.
  - So whether 2× is met is decided by the hidden file, not by anything left to tune. The file is not in the data directory and cannot be checked here. Its name (stress test) and its last phase (`PHASE5_LOW_SOC_ENDGAME`, IR × 1.25) point to a stint never-cue fails, as it fails ds1 and ds5, but that is an inference.
- Temporary folder `_suite_check` (copies of the public files and plots, ~150 MB) deleted after the run.

**4.58 Second stop-hook feedback: 2× still unverified, and "nothing left to tune" is not an answer to "keep improving"**

- Both points taken. The real hidden file is not here, so 2× on it cannot be shown by anyone without the file. What can be done: (a) tighten the evidence on whether never-cue fails the hidden stint, (b) go back to improving the score.
- (a) From the organizers' own material. The readme (section 4) describes the private judging lap as "Lap 22, 6.5 % → 2.02 % SoC … noisy internal resistance, low-SoC sag (392.8 V), and tight reserve margin". Logged end-of-stint values of the public files against the official never-cue result:

| public file | logged end SoC | logged energy | logged lowest V | official never-cue result |
|---|---|---|---|---|
| unmanaged (ds1) | 0.28 % | 4.699 kWh | 392.0 | **FAIL** (scorer SoC −1.8 %, 387 V) |
| time-optimal (ds5) | 5.00 % | 4.555 kWh | 392.0 | **FAIL** (scorer SoC −2.4 %, 315 V) |
| lift-and-coast (ds2) | 43.30 % | 2.872 kWh | 461.9 | pass, 78.00 |
| hard push (ds3) | 40.72 % | 2.953 kWh | 462.6 | pass, 78.00 |
| noisy (ds4) | 42.45 % | 2.868 kWh | 443.0 | pass, 78.00 |

  - The scorer's own never-cue run ends 2–13 points of SoC below the logged value (it books 9–23 % more energy than the log). A stint that ends at 2.02 % logged SoC lies between ds5 (5.00 %) and ds1 (0.28 %), both of which never-cue fails; to pass, the scorer would have to book at most 6 % more than the log, less than on any public file, and the hidden branch additionally raises the pack resistance by 25 % in its last two phases.
  - So if the private judging lap is the last lap of the hidden 22-lap stint (same lap number, same description as the scorer's `PHASE4_NOISY_HIGH_IR` / `PHASE5_LOW_SOC_ENDGAME`), never-cue fails it, its suite score is 33.15, and 2× needs 43 from us on that stint. That link is the one step I cannot check.
- (b) Back to tuning, with the paired test on fresh seeds each time (local, 16 processes; the box is gone):

| change (seeds) | difference | paired SE |
|---|---|---|
| `row_pmin` 1.25 (140000, n 96) | −0.138 | 0.053 |
| `row_pmin` 1.8 | +0.168 | 0.038 |
| `row_pmin` 2.2 | +0.245 | 0.045 |
| `row_pmin` 2.7 | +0.275 | 0.045 |
| `row_pmin` 3.3 / 4.0 / 5.0 / 7.0 | +0.192 / +0.127 / +0.115 / +0.114 | ≈ 0.05 |
| `row_pmin` 2.0 / 2.5 / 3.0 (150000, n 240) | +0.240 / **+0.335** / +0.281 | 0.039 / 0.046 / 0.048 |
| back from 2.5 to 1.5 (160000, n 200) | −0.291 | 0.045 |
| `row_f1` 0.5 / 1.5 / 2.5 | −0.092 / −0.028 / −0.077 | 0.02–0.04 |
| `pl_dt` 2.65 + hard stop 2.8 | +0.011 | 0.006 |
| with floor 2.5: `row_target` 25.2 · `row_front` 1.0 · `row_min_laps` 5 / 10 | +0.024 · −0.040 · −0.012 / +0.051 | 0.010 · 0.020 · 0.008 / 0.046 |
| `row_w_max` 1 / 8 · `row_eco` 1.2 / 2.0 · `row_clear` 3 / 9 · `row_off` 0.002 (170000, n 200) | −0.004 / +0.005 · 0 / 0 · +0.059 / −0.003 · −0.058 | all within 2 SE except `row_off` |
| `row_tscale` 0.7 / 1.5 / 2.5 / 100 (180000, n 200; pessimism factor on the tabulated seconds behind the floor) | −0.027 / +0.013 / +0.005 / −0.011 | 0.01–0.02 |

- **One real lever found: the time-price floor `row_pmin`.** It is the lowest price (percent of SoC per second) the row mode accepts once the stint is projected to end more than 3 s down. I had set it to 1.5 from the scoring rule (a second costs 1.5 points, a percent earns 1). Measured optimum is about 2.5: +0.34 ± 0.05 overall, +0.49 on endgame-type stints, confirmed on three independent seed sets, public unchanged (76.89–76.92 for 2.2–5.0). The rule's 1.5 is the break-even only if the row's tabulated seconds and percent are exact; the realised exchange is worse (savings beyond the 25 % cap score nothing, and the tabulated time is open-loop), so the nominal floor has to sit higher.
- I was wrong to call the controller tuned out in 4.50: that judgement came from knobs that move the plan, and this one moves the stopping rule, which I had taken from theory and never tested.
- **Adopted `row_pmin` 2.5.** Public (fast simulator) 76.90: ds1 73.65 · ds2 80.43 · ds3 75.49 · ds4 80.38 · ds5 74.39. Previous file kept as `team_submission_rowv5_pmin15.py`. `row_tscale` stays in the file at 1.0 (no effect).
- Local validation chain started on this file (md5 `f7b2770c…`): gate check 1,500 normal + 700 extreme + 700 noisy (seeds 200000+), the official full-suite comparison of 4.57 on the same 24 stand-ins, `final_check.py 300`, stitch, scaling and HID playback.

**4.59 Validation of the `row_pmin` 2.5 file (md5 `f7b2770c…`), all local**

- Official scorer, public data: **76.90 / 85** — ds1 73.65 · ds2 80.43 · ds3 75.49 · ds4 80.38 · ds5 74.39, all PASS (`solution/results.json`, plots in `solution/eval_plots/`). Fast simulator gives the same five numbers.
- Gate check `review_check.py '[{}]' 1500 700 700` on seeds 200000+ (`final2_gate.out`):

| suite | n | mean | gate failures | lowest final SoC | lowest V |
|---|---|---|---|---|---|
| normal | 1,500 | 73.87 | 0 | 11.34 % | 399.6 |
| extreme | 700 | 71.85 | 0 | 13.24 % | 398.9 |
| noisy (current SD 4 A) | 700 | 73.80 | 0 | 11.77 % | 395.3 |

- `final_check.py 300` (`final2_check.out`): all 74.04 (single 77.79, composite 73.58, endgame 72.94), 0 gate failures, lowest V 400.3. Official hidden branch against the fast simulator on three stints: 74.64 / 72.89 / 70.02 in both.
- Stitched public files (`final2_stitch.out`): all six pass, 60.0–74.6 (three of them fail outright with the pre-row-mode policy). Scaled ds1/ds5 ×1.08–1.22 (`final2_scaled.out`): all pass, 71.9–74.4. HID playback (`final2_hid.out`): 9 / 12 / 9 pulses, shortest 7 rows, derate rows 0 / 16 / 0 (none on the noisy file).
- Official full-suite comparison on the 24 stand-in hidden stints of 4.57, this file (`official_suite_final.out`):

| group | n | never-cue suite | ours suite | ratio |
|---|---|---|---|---|
| never-cue FAILS the hidden gates | 12 | 33.15 | 75.31 | **2.27×** (2.18–2.30) |
| never-cue passes the hidden gates | 12 | 52.96 | 76.22 | 1.44× (1.35–1.53) |
| all | 24 | 43.06 | 75.76 | 1.76× |

  Our policy passes the hidden gates on all 24. The 2× statement therefore still stands or falls with whether never-cue fails the real hidden stint (evidence for that in 4.58 (a); not checkable without the file).
- Where the remaining points are (`stints.py 96 70000`, `stints_pmin25.out`): mean 74.50. Row-mode stints (n 73) 72.88: pace 44.17, chatter 0.00 (given up by design), F1 4.40. Pulse stints (n 23) 79.66: pace 44.99, chatter 8.00, F1 2.36 of 7 with 2.83 of the 3 free seconds used. Worst stints are derate-heavy endgame types (70038 60.3, 70054 65.8, 70076 67.3) and composites that turn low late (63–66).
- Perfect-knowledge shield (`oracle_shield.py 96`, endgame-type stints): policy 72.34 with 77 forced-lift ticks per stint (lowest V 400.8); a shield that knows the row's true power and resistance 73.63 with 17 ticks (lowest V 392.3); policy with `v_guard_margin` 2 V 72.65 (398.5 V); policy with derate hold 0 72.45. So the shield's caution costs about 1.3 points on endgame-type stints, and the margin and hold knobs recover only 0.1–0.3 of it. The rest sits in the power estimate itself (calibration factor, +4 %/+10 %, and a blanket +1.8 kW allowance for catch-up power).

**4.60 Looking for the next lever: shield parts, and hindsight ceilings for both modes**

- *Shield, split into parts.* `oracle_shield.py` now has an `oracle_mode` (research hook in the policy, never set in the submission): give the shield only the true power, only the true resistance, or only the true catch-up power. 96 endgame-type stints (seeds 80000+):

| shield knows | total | forced-lift ticks | lowest V |
|---|---|---|---|
| nothing extra (the policy) | 72.34 | 77 | 400.8 |
| everything, margin 0.3 V | 73.61 | 18 | 392.3 |
| true power only | 73.24 | 37 | 398.2 |
| true resistance only | 72.73 | 61 | 398.5 |
| true catch-up power only | 72.34 | 77 | 400.8 |

  - The idea I had announced (replace the blanket +1.8 kW catch-up allowance by the computed value) is worth exactly nothing: on the rows where the shield decides, the car is always more than 0.27 m/s behind the logged speed, so the scorer's catch-up term is at its 12 kW cap and the blanket is the true value. Dropped.
  - `probe_shield.py` (same stints, 17,124 rows within 25 V of the cutoff): true logged power over the policy's estimate has mean 0.9966, SD 0.0113 outside the "risky" rows (99.9th percentile 1.042, largest 1.049, against the 1.04 allowance) and SD 0.036 on risky rows (largest 1.27, against 1.10). That spread is the sensor noise between logged current and logged power on the same row; the policy cannot see the row's power before answering, so this part of the +0.9 is not recoverable.
  - The resistance estimate is exact: the ratio of true to used resistance is 0.9804 on every row, i.e. the only error is the policy's own ×1.02 factor. (The scorer computes the bus voltage it reports from the same resistance it then uses on that row.) Made a knob, `r_factor` (default 1.02, behaviour unchanged). Removing it is the same trade as a smaller voltage margin: about 1.3 V of headroom for about +0.4 on endgame-type stints. Measured below.
- *Scorer re-read* (chatter, window and speed rules, `test.py` lines 236–300) against the policy: nothing new. The lift window is `10 ≤ dist ≤ 85 m and brake == 0`; chatter stretches (`dist ≤ 90 m`) are long, 130–250 rows, because the braking zones are less than 90 m apart, so a lap has only three stretches (145–558 m, 587–923 m, 932–131 m) with three to five windows each. One pulse per stretch therefore reaches only one cluster of window rows; a second pulse costs 2 events = 0.09 points and a typical cluster of free rows (driver already off the throttle, 7–18 rows) is worth 0.01–0.02.
- `fp_break.py` (where the lift-window errors are): ds2 TP 1,907 / FP 1,054 (847 of them rows with brake > 0 inside a pulse) / FN 6,098 (1,758 of them free rows the single pulse cannot reach). ds1 (row mode) TP 3,032 / FP 598 / FN 4,973, no free row missed.
- *Hindsight ceiling for pulses* (`hind_pulse.py`: every interval of every stretch simulated with the scorer's dynamics, the best one per stretch taken at a time price, the file scored exactly):
  - ds2 (pulse stint): best 80.80 at 1.89 s lost (lift-window 2.80), about 80.9–81.0 if the full 2.8 s were used; the policy scores 80.43 (2.43). `hind_cmp.py` shows the policy's pulses sit where the hindsight ones do in two of three stretches. So pulse mode is within about 0.4–0.5 of what one interval per stretch can give with full knowledge of the file.
  - ds1 (energy stint), with the saved energy in the objective: best 70.85 (gain 18.1 % for 4.5 s). Row mode scores 73.65 on it. One interval per stretch cannot match the flicker even in hindsight, so giving up the 8 chatter points there is right.
  - Side result: intervals alone can gain time (ds2 −3.06 s with 800 window rows, ds1 −2.6 s with +5.8 % SoC), the effect of 4.42.
- ds3 (75.49, below never-cue's 78.00) is the known price of the eager row-mode entry (4.4x: sustainable-only entry gives ds3 +4.7 and ds1 −4.8 and loses about 2 points on the generated stints). During the first seven laps ds1 and ds3 use the same energy per lap to within 1–4 % (0.3227 / 0.3214 kWh on lap 1, 0.3368 / 0.3326 on lap 2) and have identical brake traces, so the energy projection that drives the entry decision cannot separate them. *(Correction after the advisor asked for the evidence: I first wrote that the laps are the same. They are not; the throttle differs on 73 % of the rows (ds3 78 % where ds1 has 66 %, different lift points), current correlation 0.81.)* A rule keyed on those throttle traces would be fitted to two files, and the generated stints are cut from the same two files, so it could only be validated in a circle. Left as it is.
- *Resistance allowance measured* (`regret2.py 240 210000`, paired against the default):

| variant | difference | paired SE | lowest V in the sample |
|---|---|---|---|
| default (`r_factor` 1.02, margin 4 V) | – | – | 400.0 |
| `r_factor` 1.01 | +0.045 | 0.010 | 399.2 |
| `r_factor` 1.00 | +0.101 | 0.020 | 397.2 |
| `v_guard_margin` 3 V | +0.033 | 0.008 | 399.2 |

  +0.10 on the generated stints is about +0.03 on the suite (weight 2.5 of 8), bought with 2.8 V of the worst-case headroom on the one gate that zeroes the hidden stint. Not taken; `r_factor` stays 1.02.
- **No change adopted in this round.** The submission's behaviour is that of 4.59 (the file gained the `r_factor` knob at its old value and the research-only `oracle_mode` hook). What is left on the table, as far as I can measure it: about 0.4 on pulse stints (hindsight placement), about 0.1 on energy stints for voltage headroom I am not willing to spend, 0.2 points per spare second in row mode (4.5x, dropped for the risk of running over 3 s), and the ds3-type misclassification that cannot be known in time.
- File md5 after adding the knob and the research hook: `15cf9960…`; official scorer on it: 76.90 (ds1 73.65 · ds2 80.43 · ds3 75.49 · ds4 80.38 · ds5 74.39), identical to 4.59. `final_check.py 300` re-run on this file as an equality check (result below).
- Equality check: `final_check.py 300` on the new file (`final3_check.out`) is byte-identical to the run on the validated file (`final2_check.out`). The full validation chain of 4.59 ran on the behaviour-identical predecessor `f7b2770c…`. Shipping file saved as `team_submission_rowv6_final.py`.
- *Row mode against hindsight* (advisor: the one mode I had not bounded). `row_ceiling.py 60 220000`: every stint run with the adaptive price and with the row price held constant at each of the 14 grid values (research override `row_price_override`):

| stints that use row mode | n | adaptive | best constant per stint (hindsight) | best single constant |
|---|---|---|---|---|
| endgame-type | 60 | 71.37 | 71.60 (+0.23 ± 0.08) | 70.81 at 2.7 (−0.56 ± 0.12) |
| composite | 43 | 72.69 | 72.56 (−0.13 ± 0.08) | 72.07 at 2.7 (−0.61 ± 0.10) |
| both | 103 | 71.92 | 72.00 (+0.08 ± 0.06) | 71.34 at 2.7 (−0.58 ± 0.08) |

  The adaptive price beats every constant price on 48 of 103 stints and is within 0.08 ± 0.06 of picking the best constant in hindsight. The price control is done; what is left in row mode is not in the price.
- User answered "yes" to the standing question "Commit today's work to the repository?" → committed (no push). User also switched on multi-agent orchestration (ultracode); subagents stay non-Fable as instructed earlier.
