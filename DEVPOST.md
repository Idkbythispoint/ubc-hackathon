# Devpost submission text (copy each block into its field)

## Elevator pitch

A dashboard light that tells an FSAE EV driver when to lift off the throttle, so a 22-lap endurance stint finishes with battery and voltage to spare for almost no lap time. Built for the official scorer and for real human drivers.

## About the project

````markdown
## Inspiration

In FSAE endurance the battery has to last 22 laps. Coasting before a braking zone saves energy for very little lap time, but the driver needs to know when to do it. The challenge gave us the judges' simulator, `test.py`, and logged stints from a real car. We wanted a cue that scores well on the official scorer and that a real person could follow.

## What it does

Our code answers one question ten times a second: should the driver lift now? The function is `step(telemetry, track)` and returns `{"lift_cue": 0 | 1}`. When the cue is on, the car coasts.

The submission (Model 1) scores **76.92 out of 85** on the five public stints in the official `test.py`, and every safety gate passes. Never cueing scores 48.22, and on two of the stints it fails the 2 % charge and 392 V gates.

| Stint | Score |
|---|---|
| ds1 unmanaged | 73.65 |
| ds2 lift and coast | 80.44 |
| ds3 hard push | 75.49 |
| ds4 noisy, high resistance | 80.43 |
| ds5 time optimal | 74.40 |

## How we built it

Every row, the model prices a lift:

$$ \text{value} = \text{energy saved} + \text{lift-window credit} - p \times \text{seconds lost} $$

- **Price \\( p \\).** It is the exchange rate between battery and lap time. The model re-fits it every lap by replaying the last lap with a set of candidate prices and keeping the one that paid best.
- **One forecast.** If the stint would end above 25 % charge anyway, the energy points are already full, so the cue stays quiet: one clean lift per braking approach. If it would end below 25 %, every saved percent scores, so each row is decided on its own value.
- **Brake memory.** Brake points from earlier laps tell the model how far the next braking zone is.
- **Safety shield.** A forced lift when pack voltage is predicted to come close to the 392 V cutoff, a guard for the 2 % charge gate, and a last-resort limp-home cue.

Then we asked what happens with a real driver. The official scorer assumes a driver who follows every switch of the light instantly. We built our own simulated driver with reaction delays of 0.3 to 0.6 s, missed cues of 1 to 7 % and a shortest possible lift, using numbers from published reaction-time studies. That gave three more models:

| Model | Plans for | Official score | Our simulated typical driver |
|---|---|---|---|
| 1, the submission | a perfect driver | 76.92 | 45.8 |
| 2 | a late driver who misses cues; it adapts afterwards | 75.60 | 64.1 |
| 3 | a light a human can follow: at most 12 lift blocks a lap | 75.34 | 56.3 |
| 4 | both | 75.13 | 63.0 |

The simulated-driver column is our own test on generated stints, not an official score.

Models 2 and 4 read the car's energy counter to see whether the driver really lifted, learn the driver's delay and start each lift that much earlier. Each model also has a neural version: a small network trained in PyTorch by behaviour cloning and DAgger, with evolution strategies tried on top, and run in NumPy at race time.

We also built a driver display. The lamp goes dark the moment the brake is touched, bridges short gaps so it does not strobe, and keeps battery and voltage warnings on separate steady lamps. It drives an ESP32 steering-wheel unit over Web Serial, and a 3D race viewer replays every stint from the judges' own simulator.

## Challenges we ran into

- **The best cue for the scorer flickers.** On low-charge stints Model 1 switches the light between brake taps, more than 1,600 times a stint. The scorer's driver follows that, and a person cannot. A cue a human can follow costs 1.3 to 1.8 official points.
- **Telling stints apart early.** The hard-push stint looks like a low-charge stint for the first 7 laps. Waiting to be sure cost more on the other stints than it gained.
- **Late drivers and the voltage gate.** With our simulated drivers, every model broke the voltage gate on a few generated stints where the perfect driver stays clear. The late-driver margin in Models 2 and 4 cuts the failures but does not remove them, so we do not call any model human-robust.
- **Staying honest about the hidden stint.** It counts 2.5 times and nobody has seen it, so we avoided tuning to the five public files.

## Accomplishments that we're proud of

- 76.92 / 85 on the official scorer, against 48.22 for never cueing, with every gate passed.
- Four models, each in a hand-built and a neural version, all evaluated on the official scorer and on our simulated driver.
- A live 3D demo: on ds5 the no-cue car hits the 392 V cutoff on lap 21, and ours finishes.

## What we learned

- The whole strategy rests on one forecast (will this stint end above 25 %?) and one learned number (the price of energy).
- A scorer that assumes a perfect driver rewards cues no human can follow. Planning for the human costs official points and wins them back once a person drives.

## What's next for this project

- A perfect-driver fallback for Models 2 and 4: drive like Model 1 while the driver follows the light without delay, and switch back the moment they slip.
- A haptic throttle pedal that pushes back at the lift point, so the driver feels the cue sooner than they see it.
- Testing the display with a real driver, so the simulated-driver numbers can be checked.
````

## Built with

python, numpy, pandas, matplotlib, pytorch, numba, javascript, three.js, html, css, esp32, web-serial

## "Try it out" links

- https://github.com/Idkbythispoint/ubc-hackathon
- https://idkbythispoint.github.io/ubc-hackathon/presentation.html (presentation; live once GitHub Pages is turned on)
- https://idkbythispoint.github.io/ubc-hackathon/ (3D race viewer)

## Video demo link

`solution/demo/race_demo_ds1.mp4` is in the repo. Devpost needs a YouTube, Vimeo or similar link, so upload it there first.
