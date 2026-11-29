# Presenter notes (glance sheet)

## Open with this (20 s)
- Battery must last 22 laps. Coasting before a brake zone saves energy for almost no lap time.
- We built a light on the wheel that tells the driver **when to lift**, 10 times a second.
- **Submitted file = hand-built Model 1, 76.92 / 85.** The network trained from it scores 76.97.
- Never cue = 48.22, and it **fails the gates** on ds1 and ds5.

## Key numbers (official test.py)
| | Score |
|---|---|
| Model 1 hand-built (**submitted**) | **76.92** |
| Model 1 neural | 76.97 (in-sample) |
| Model 2 neural | 75.81 |
| Model 3 neural | 75.61 |
| Model 4 neural | 75.36 |
| Never cue | 48.22 |

- 1.60x never cue on the public stints. All gates pass for every model.
- Hidden stint counts **2.5x**; nobody has seen it.
- Scoring: pace 45, energy 25, chatter 8, lift window 7, driver display 15 (judges).

## The idea in one line
**value = energy saved + lift-window credit − price × seconds lost → lift if > 0**
- Price = exchange rate between battery and lap time, re-fitted every lap.
- Stint ends above 25 %? One clean lift per corner. Below 25 %? Every row decided on its own.

## The four models (who they plan for)
1. **Perfect driver.** Best official score. Flickers too fast for a human.
2. **Late driver who misses cues.** Learns the driver's delay from the energy counter, lifts that much earlier.
3. **Followable light.** Max 12 blocks a lap, each ≥ 0.55 s.
4. **Both** 2 and 3.

## Neural versions
- Network (2 x 64 tanh) makes the **final lift decision**; hand-built code computes its inputs.
- Trained by **behaviour cloning** (copy the teacher) → **DAgger** (net drives, teacher corrects) → **evolution strategies** on the score (Models 1 and 3).
- Model 1 neural's gain was found after the submission freeze, so the hand-built file stayed the entry.

## Neural vs hand-built gains
**Say:** "Every network beats its hand-built version on the official scorer, by 0.05 to 0.27 points."

Official test.py, five public stints:
| Model | Hand-built | Neural | Gain |
|---|---|---|---|
| 1 | 76.92 | 76.97 | **+0.05** |
| 2 | 75.60 | 75.81 | **+0.21** |
| 3 | 75.34 | 75.61 | **+0.27** |
| 4 | 75.13 | 75.36 | **+0.23** |

- Model 1 neural trained on public rows, so its +0.05 is in-sample.

Held-out generated stints, network minus hand-built (our simulated driver, NOT official):
| Model | Perfect driver | Typical human |
|---|---|---|
| 1 | +0.105 ± 0.022 | −2.38 ± 0.61 |
| 2 | — | +0.22 ± 0.18 (a match) |
| 3 | +0.44 ± 0.05 | −0.97 ± 0.10 |
| 4 | — | +0.04 ± 0.05 (a match) |

- **The point:** tuning on the score (Models 1 and 3) gains a little for a perfect driver and loses with a human. Models 2 and 4 match their teachers with a human.

## Safety on top of the network (cannot be overridden)
- **Voltage shield:** predicts pack voltage; below 396 V → forced lift, held so it doesn't flicker.
- **Limp home:** charge below 2.3 % + 0.25 % per lap left → light stays on.
- **Charge guard:** projected finish under 2.8 % → price drops, more lifts.
- **Block rules** (Models 3, 4): min block and gap 6 rows, max 12 a lap.
- **Late-driver margin** (Models 2, 4): shield checks earlier for a slow driver.

## Human driver (our simulated driver, NOT official)
- Reaction 0.3–0.6 s, misses 1–7 % of cues, from published reaction-time studies.
- Typical driver, public stints: M1 54.22 → **M2 73.66**, M4 72.83. Networks: 51.46 / 73.43 / 63.87 / 72.70.
- Point: **a followable cue costs ~1.4–1.6 official points and wins far more with a real human.**

## Demo (3D page)
1. Pick **ds5**, Ghost = **Never cue (baseline)**, Play.
2. Never cue hits the **392 V cutoff on lap 21**; ours finishes.
3. Press **C** for the driver's view. Show the **ESP32 wheel** live.
4. Backup: local copy (`python -m http.server` in web/) or the mp4.

## Say before they ask (honest limits)
- 76.97 is in-sample (network saw public rows). Held-out gain is small.
- test.py is a simplified car; no real driver has used it yet.
- Models 3 and 4 take up to ~155 ms on one step at a lap start (mean < 0.25 ms; submission peak 4 ms).
- With a late simulated driver, every model still fails the voltage gate on a few hard generated stints.
- Models 3 and 4 still go over the chatter budget on ds1 and ds5.

## Quick answers
- **Why submit Model 1 if a human can't follow it?** The scorer assumes a perfect driver; Models 2 to 4 are for the real car.
- **Overfit to 5 stints?** We chose changes on hundreds of generated stints, not the public five.
- **Why is ds3 below never cue?** It looks like a low-charge stint for 7 laps; the same choice wins on ds1 and ds5.
- **Is the 3D demo real?** Every position and number comes from the judges' own simulate_trace.
- **AI tools?** Yes, allowed by the rules: Claude Code wrote much of the code. We set direction, chose approaches, checked scores, built the wheel.
- **Theme (Afterlife)?** Coasting spends momentum the car already has; protecting the pack keeps it alive for later; past laps' data tunes the next.

## Close (impact, 20 s)
- Next: test with a real driver, haptic pedal that pushes back at the lift point, fall back to Model 1 while the driver keeps up.
- Works for any EV endurance stint where energy runs out before the race does.
