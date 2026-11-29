# Models pitch sheet: four networks and their four teachers

BC Hacks '26, FSAE EV lift and coast. Talk at 1 p.m., 2026-11-29.

- "Official (test.py)": the judges' `test.py` on the five public stints, perfect instant driver. The hidden stint (weight 2.5) is in none of these numbers.
- "Our simulated driver": our own harness, not the official score. "Generated stints" are our 100 held-out stints (seeds 7300000 to 7300099).

## Pitch in a sentence

We trained four small neural networks, each copied from a hand-built teacher, that tell an FSAE EV driver when to lift and coast, each planning for a different driver, from the scorer's perfect one to a late, tired human.

Say this plainly: the file we submitted is `team_submission.py`, the hand-built Model 1, at 76.92 official (test.py).

## All eight models

BC = behaviour cloning, ES = evolution strategies. Sim columns: our simulated driver on the five public stints, weighted as test.py, not the official score.

| Model | Type | Plans for | Official (test.py) | Sim good | Sim typical | Sim tired | Inputs | Key rule |
|---|---|---|---|---|---|---|---|---|
| Model 1 neural, `nn_perfect.py` | Neural: BC, then ES | Perfect driver | 76.97 | 56.74 | 51.46 | 47.76 | 42 features from Model 1's code | Network makes the per-row cue; shield stays code |
| Model 2 neural, `nn_m2.py` | Neural: BC + DAgger | Late driver who misses cues | 75.81 | 74.34 | 73.43 | 71.97 | 50 features, incl. learned driver delays | Up to 30 blocks a lap, each at least 6 rows |
| Model 3 neural, `nn_m3.py` | Neural: BC + DAgger, then ES | Perfect driver, followable light | 75.61 | 69.39 | 63.87 | 56.20 | 50 features from Model 3's code | At most 12 blocks a lap, blocks and gaps at least 6 rows (0.545 s) |
| Model 4 neural, `nn_m4.py` | Neural: BC + DAgger | Late driver, followable light | 75.36 | 73.32 | 72.70 | 71.89 | 50 features, incl. learned driver delays | Model 3's block rules plus delay learning |
| Model 1, `team_submission.py` (submitted) | Hand-built (a small net sets the lap-1 price) | Perfect driver | 76.92 | 58.54 | 54.22 | 48.41 | Official telemetry and track keys | Row value = energy saved + lift-window credit minus price x seconds lost |
| Model 2, `model2_human.py` | Hand-built | Late driver who misses cues | 75.60 | 74.35 | 73.66 | 72.24 | Official keys; driver action read from the energy counter | Up to 30 blocks a lap; blocks start early by the learned delay, at most 0.8 s |
| Model 3, `driver_mode_v2.py` | Hand-built | Perfect driver, followable light | 75.34 | 69.81 | 64.64 | 57.15 | Official telemetry and track keys | At most 12 blocks a lap, blocks and gaps at least 6 rows |
| Model 4, `model4_human.py` | Hand-built | Late driver, followable light | 75.13 | 73.42 | 72.83 | 71.85 | Official keys; energy counter | Model 3's block rules plus Model 2's delay learning |

All networks use official keys only. Never cueing scores 48.22 official (test.py) and fails the gates on ds1 and ds5. All eight models pass every gate officially.

## How each network differs from its teacher

Paired numbers below are our simulated driver on generated stints, network minus teacher.

**Model 1.** BC, then ES on the perfect-driver score. No DAgger. Paired: +0.105 ± 0.022 with the perfect driver, -2.38 ± 0.61 at typical.
- Hook: "Our network edges out the file we submitted, 76.97 against 76.92 official, and we can show it got there by exploiting the scorer's perfect driver."

**Model 2.** BC plus DAgger. ES never found a validated gain, so `nn_m2.py` is the BC network. Paired at typical: +0.22 ± 0.18, a match within noise.
- Hook: "Planning for a late driver costs 1.16 official points against Model 1 neural. With our simulated typical driver on generated stints it scores 64.34, against 43.45 for Model 1 neural."

**Model 3.** BC plus one DAgger round, then ES; we ship generation 72. Paired: +0.44 ± 0.05 with the perfect driver, -0.97 ± 0.10 at typical, -1.38 ± 0.30 at tired.
- Hook: "A light a person can follow: no cue block under half a second on ds1, for 1.36 official points less than Model 1 neural."

**Model 4.** BC plus DAgger. ES found no new best, so `nn_m4.py` is the BC network. Paired at typical: +0.04 ± 0.05, a match.
- Hook: "Model 4 does both. With our simulated tired driver on the public stints it scores 71.89, against 47.76 for Model 1 neural."

## Trade-offs

**Perfect-driver score against a light a person can follow.**
- Official chatter events, five stints added up (test.py; budget 176 a stint): Model 1 5,370 neural and 5,608 hand-built; Model 2 2,449 and 2,461; Models 3 and 4 911 to 940.
- Cue blocks on ds1 over 22 laps (our harness, perfect level, seed 0): Model 1 884 neural and 893 hand-built, of which 584 and 600 are under 0.5 s, about 40 a lap. Model 2 457 to 458. Models 3 and 4 252 to 253, about 11.5 a lap. Models 2 to 4 have zero blocks under 0.5 s.
- Official cost of the followable light (test.py), like for like: networks 1.36 (Model 3) to 1.61 (Model 4) below Model 1 neural; hand-built 1.58 (Model 3) to 1.79 (Model 4) below the submission.

**Official points given up for robustness.** Model 2 costs 1.16 official points (network against network) or 1.32 (hand-built against hand-built). Our simulated driver, generated stints, hand-built Model 2 minus Model 1, paired: -4.19 ± 0.25 with the perfect driver, +18.29 ± 1.05 at typical, +22.36 ± 1.10 at tired.

**Neural against hand-built.**
- Learned: the per-row cue, from features the teacher computes (price, energy budget, lap memory, and for Models 2 and 4 the learned driver delays). The teacher's own decision is not an input.
- Kept as code: the voltage shield, the 2 % charge guard, the limp-home cue, the block rules and the late-driver margin. The safety shield is never learned.
- ES: small gains with the perfect driver only, on Models 1 (+0.105 ± 0.022) and 3 (+0.44 ± 0.05). With a simulated human both lost points. On Models 2 and 4 it found nothing.

## Which model wins where

- **Best official:** Model 1 neural, 76.97 official (test.py). The submitted hand-built Model 1 is 76.92.
- **Best with a late or tired human:** Model 2, either version (our simulated driver). Public stints, hand-built ahead: typical 73.66 against 73.43, tired 72.24 against 71.97. Generated stints, network ahead within noise: typical 64.34 against 64.12, tired 62.14 against 61.89.
- **Fewest gate failures on generated stints:** Model 2 neural (our simulated driver): 1, 3 and 5 failed runs of 300 at good, typical and tired; hand-built Model 2 1, 4 and 7. Most: Model 3, up to 15 of 300. All are voltage-gate failures. Every model fails 0 of 100 with the perfect driver.
- **Fastest step (single-process timing, not a score):** the submission, mean 0.033 ms, slowest 4.1 ms. Fastest network: Model 1 neural, 0.05 ms and 4.04 ms.

## Limitations to say first

1. Official numbers cover the five public stints only; the hidden stint (weight 2.5 of 8.0) is unseen. Model 1 neural also trained on public rows, so its 76.97 is in-sample.
2. Every human-driver number is our simulated driver. Its reaction times come from published studies, but no real driver has tested it.
3. No model reaches zero voltage-gate failures with a simulated late driver, so we call none human-robust.
4. The networks are not end to end: they replace only the per-row cue, and planner and shield are code. The "hand-built" submission contains a small network for the lap-1 price.
5. Model 3 and 4 files have single steps of 151 to 156 ms against a "well under 100 ms" rule (mean 0.25 ms or less). Models 3 and 4 still log 363 to 367 official chatter events on ds1, over the 176 budget.

## Likely judge questions

**Why submit the hand-built model if the network scores higher?** The gain is 0.05 official and was measured after the team froze the submission (DIARY 4.76). With our simulated typical driver the network is 2.38 ± 0.61 lower than its teacher.

**Is the network doing anything, or is it the teacher?** It makes every per-row cue, from features the teacher's code computes, with the shield on top. That is why the BC copy matches: 76.93 official against 76.92.

**Why does Model 2 beat Model 4 if Model 4 does both?** Model 2 may use 30 blocks a lap instead of 12. For the hand-built pair: 75.60 against 75.13 official, and 1.15 ± 0.39 ahead with our simulated typical driver on generated stints, paired.

**Why didn't ES help Models 2 and 4?** One failed stint costs about 60 points, while candidates differed by about 0.2 to 0.4, so failures drowned the signal. We kept the BC networks.

**Which one would you put on a real car?** None yet, because none reaches zero voltage-gate failures with our simulated late driver. If a human drives, Model 2 is the one we would put forward.
