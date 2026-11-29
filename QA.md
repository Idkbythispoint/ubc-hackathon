# Q&A prep for the judges

BC Hacks '26, FSAE EV lift and coast. Presentation at 1 p.m.

How to read this file:
- "Official" means the judges' `test.py` on the five public stints, with its perfect, instant driver.
- "Our simulated driver" means our own harness (`solution/human_sim.py`). It is not the official score. Say so every time you quote one of its numbers.
- Our simulated-driver numbers come in two sets: the five public stints, and 100 generated stints (seeds 7300000 to 7300099) that we never used for tuning. Name the set when you quote a number.
- "Check before saying" means the files do not answer the question. Confirm it with the team before you say anything.

## If you only remember five things

1. Model 1, the submission, scores 76.92 of 85 officially, and every gate passes. Never cueing scores 48.22 and fails the charge and voltage gates on ds1 and ds5.
2. Pace (45) and energy (25) are full on all five public stints. The only points we leave are ergonomics, and on low-charge stints we give up the chatter points on purpose because the energy is worth more.
3. Model 1's best cue flickers: 1,647 chatter events on ds1. A cue a person can follow (Models 2 to 4) costs 1.3 to 1.8 official points (75.13 to 75.60).
4. With our simulated typical driver on generated stints, not the official score, Model 2 scores 64.12 and Model 1 scores 45.83. No model reaches zero voltage-gate failures with a late driver, so we do not call any model human-robust.
5. The hidden stint (weight 2.5 of 8.0) is unseen. We validated on held-out generated stints and dropped changes that helped only the public files.

## The score and the hidden stint

### 1. What is your score, and what does it mean?
Model 1 scores 76.92 of 85 on the five public stints in the official `test.py`, and every gate passes. Per stint that is 73.65, 80.44, 75.49, 80.43 and 74.40 for ds1 to ds5. Never cueing scores 48.22, so we are 1.60 times the baseline. The highest possible public ratio is 85 divided by 48.22, which is 1.76 times.
Source: README.md; solution/runs_local/final/results_table.txt; DIARY.md 4.64 (ratio arithmetic)

### 2. Where are the points you did not get?
All of them are in ergonomics. Officially, pace is 45 of 45 and energy is 25 of 25 on all five public stints. Ergonomics for Model 1 is 3.65 on ds1, 10.44 on ds2, 5.49 on ds3, 10.43 on ds4 and 4.40 on ds5, out of 15.
Source: DIARY.md 4.78

### 3. On ds3 you score lower than never cueing. Why?
That is true: officially we score 75.49 on ds3, and never cueing scores 78.00. For its first seven laps ds3 looks like a low-charge stint, so Model 1 switches to its row-by-row mode and gives up the 8 chatter points. We accept that loss because the same choice wins on ds1, ds5 and any low-charge hidden stint (question 11 has the numbers).
Source: DIARY.md 4.65; web/presentation/presentation_data.js (baseline); README.md

### 4. The hidden stint counts 2.5 times. How do you expect to do on it?
We have not seen it, and nobody on the team can check the result in advance. Its weight is 2.5 out of a total of 8.0, and `test.py` raises its pack resistance by 1.25 times in its noisy and low-charge phases. On 24 of our own stand-in hidden stints, an earlier version of Model 1 (76.90 public) passed the gates on all 24. Those are our stand-ins, not the real file.
Source: test.py lines 59 to 67 and 206; DIARY.md 4.57 and 4.59

### 5. What happens if the hidden stint is low-charge?
Then Model 1 runs its row-by-row mode from early in the stint, as it does on ds1 and ds5, where it scores 73.65 and 74.40 officially. In our gate checks on generated stints (1,500 standard, 700 extreme and 700 with sensor noise), Model 1 had zero gate failures, and the lowest voltage was 395.5 V. On our stand-ins where never cueing fails the hidden gates, the earlier 76.90 version scored 75.31 over the full six-stint suite and never cueing scored 33.15. We do not know that the hidden stint is low-charge, so we treat this as one of two possible cases.
Source: DIARY.md 4.59 and 4.62; web/presentation/presentation_data.js (extraGates)

## How Model 1 works

### 6. In one sentence, how does Model 1 decide?
Every 0.1 s it asks whether a lift on this row is worth it: energy saved, plus lift-window credit, minus a price times the seconds lost. If the value is positive, it cues a lift. The file imports only `math` and returns `{"lift_cue": 0 or 1}`.
Source: README.md ("How it works")

### 7. What is the "price", and how does it learn it?
The price is the exchange rate between battery charge and lap time. A small neural network sets it on lap 1. After that, the model re-fits it each lap by replaying the last lap with 14 candidate prices and keeping the one that paid best. The scoring rule implies a break-even of 1.5 (a second costs 1.5 points and a percent of charge earns 1), but on generated stints a floor of 2.5 in row mode tested better.
Source: web/presentation/presentation_data.js (m1s card); DEVPOST.md; DIARY.md 4.58 and 4.79

### 8. What are the two modes?
Everything rests on one forecast: will this stint finish above 25 % charge with no cue? If yes, the energy points are already full, so the model gives one clean lift per braking approach and keeps the chatter points. If no, every saved percent scores, so it decides each row on its own value.
Source: README.md; DEVPOST.md

### 9. Why give up the chatter points?
The chatter score is 8 times (1 minus events divided by 176), and on ds1 our row mode makes 1,647 counted events, so that score is 0. Officially, the version that keeps the chatter points (one block per straight) scores 63.21 on ds1, because it loses 16 energy points, against 73.65 for row mode. Even with full hindsight, a few-block cue only ties row mode on ds1 and is 4 to 6 points worse on ds5.
Source: test.py lines 237 to 245 and 628 to 629; DIARY.md 4.67 and 4.69

### 10. How are chatter events counted?
`test.py` counts cue switches only while the car is within 90 m of the next braking zone. The first two switches in each approach are free, and every switch after that is one event. The budget is 8 events a lap, which is 176 for 22 laps.
Source: test.py lines 237 to 245 and 628

### 11. Why can't ds3 be identified early?
For its first seven laps ds3 uses the same energy per lap as ds1 to within 1 to 4 %, and the brake traces are identical. Its driver slows down only from lap 8. Officially, waiting 8 laps before entering row mode raises ds3 from 75.49 to 80.21, but drops ds1 to 68.61 and ds5 to 68.95, so the weighted score falls from 76.92 to 75.94. The throttle traces do differ, but a rule built on them would be fitted to two files.
Source: DIARY.md 4.60 and 4.65

### 12. How does it keep the hard gates?
Three rules sit on top of the cue. A forced lift fires when pack voltage is predicted to come within 4 V of the 392 V cutoff. A guard protects the 2 % charge gate, and there is a last-resort "limp home" cue. Officially, all five public stints pass, and on 100 held-out generated stints with a perfect driver Model 1 had zero failures and a lowest voltage of 398.75 V.
Source: README.md; solution/runs_local/final/results.json (m1s gen perfect)

### 13. What is `first_row_cue`? Isn't that gaming the scorer?
It is scorer bookkeeping, not driving strategy, and the README says so. `test.py` books the log's starting energy counter as the energy used on row 0 unless that row is braking, or cued with the throttle above 5 %. On the public files the counter starts at 0 to 0.0016 kWh, so the cue changes nothing there. It would matter only if the hidden file's counter starts above zero, and we cannot check that.
Source: test.py lines 260 to 276; README.md ("Honest limits"); DIARY.md 4.62

### 14. Is it fast enough for 10 Hz?
Yes. In one process, the submission's mean step is 0.033 ms and its slowest single step is 4.1 ms. The challenge rule asks for "well under 100 ms" a step.
Source: solution/runs_local/final/results.json (meta.step_timing_single_process); readme_bc_hacks_fsae_ev_challenge.md line 65

## The human-driver models

### 15. Why submit Model 1 if a human can't follow it?
The official scorer assumes a perfect driver who follows every switch instantly, and Model 1 scores highest under those rules: 76.92 against 75.13 to 75.60 for Models 2 to 4. We say plainly that a person cannot follow its cue. That is why we built Models 2 to 4 and the filtered driver display. If the judges care about a human driver, Model 2 is the one we would put forward.
Source: README.md; solution/runs_local/final/results_table.txt

### 16. What do Models 2, 3 and 4 do differently?
Model 3 is held to an anti-flicker rule: at most 12 cue blocks a lap, and every block and gap at least 6 rows (0.545 s). Model 2 plans for a late driver who misses cues, allows up to 30 blocks a lap, and learns the driver's delay. Model 4 combines both: Model 3's block rules plus Model 2's driver learning.
Source: README.md; web/presentation/presentation_data.js (model cards)

### 17. Why do the human-aware models score lower officially?
`test.py`'s driver never errs, so the human-aware layer can only cost points there. Officially, most of the loss is on ds5, where energy drops to 21.83 to 22.66 of 25 because the block limit allows fewer lifts, and on ds3, where pace drops to 43.48 to 44.45 on Models 2 and 4 from the late-driver margin. On our 100 generated stints with a perfect driver, Model 1 also leads Model 2 by 4.19, plus or minus 0.25.
Source: DIARY.md 4.79; solution/runs_local/final/results.json (meta.paired_gen)

### 18. How do Models 2 and 4 know the driver missed a cue without a pedal sensor?
They read the official energy counter. If a row should have drawn more than 0.25 Wh but added less than half of that, the driver coasted. The model learns the lift and release delays as the median of the last 9 blocks and starts each block that much earlier, up to 0.8 s. A missed block counts as energy not saved, and later laps make it up.
Source: DIARY.md 4.74; web/presentation/presentation_data.js (m2s card)

### 19. Is the pedal input cheating?
No. The pedal files read an extra `driver_lift` key that the official data does not have, and the page marks them "added input". Official scoring never uses it: without the key they run as their no-pedal partners, with identical official per-stint scores. With our simulated driver the pedal added nothing over the energy counter, and with the key present they failed one generated stint even with the perfect driver.
Source: README.md; solution/runs_local/final/results_table.txt (checks); DIARY.md 4.75 and 4.77

### 20. Some models take over 100 ms on a step. Is that allowed?
The challenge readme says a step "must execute well under 100 ms", and the slowest single steps of the Model 3 and Model 4 files (and their neural versions) are 151 to 156 ms on a laptop. Those slow steps happen at lap starts, when the lap planner runs. Their mean is 0.25 ms or less, and `test.py` records the mean but does not score it. These files are extras, not the submission: the submission peaks at 4.1 ms, and the Model 2 files at 40 to 43 ms.
Source: solution/runs_local/final/results.json (meta.notes, step_timing_single_process); solution/runs_local/agent_structured.md; readme_bc_hacks_fsae_ev_challenge.md line 65

### 21. Why does Model 2 beat Model 4 if Model 4 does both?
The larger block budget wins. With our simulated typical driver on the 100 generated stints, not the official score, Model 2 minus Model 4 is 1.15, plus or minus 0.39, paired on the same stints and driver draws. Officially Model 2 is also ahead, 75.60 against 75.13.
Source: solution/runs_local/final/results.json (meta.paired_gen); web/presentation.html (Lessons)

### 22. Would you put any of these on a real car with a real driver today?
Not yet. With our simulated drivers on generated stints, every model broke the voltage gate on a few low-charge stints where the perfect driver stays clear. With the typical driver, the failed runs out of 300 were 12 for Model 1, 4 for Model 2, 15 for Model 3 and 7 for Model 4. The late-driver margin in Models 2 and 4 cuts the failures, but none reaches zero.
Source: solution/runs_local/final/results_table.txt; DIARY.md 4.77

## Neural versions

### 23. What does the neural version add over the hand-built one?
Mostly, it shows that the hand-built policy can be learned by a small network. The network replaces only the per-row cue decision, and the safety shields stay as code. The behaviour-cloned networks match their teachers: Model 1's copy scores 76.93 officially against 76.92, and its validation accuracy was 0.99854. Evolution strategies on top helped only the perfect driver.
Source: DIARY.md 4.76; solution/runs_local/final/results_table.txt

### 24. `nn_perfect.py` scores 76.97, higher than your submission. Why not submit it?
Officially it is 0.05 higher, and on 300 held-out generated stints it was 0.125 higher, plus or minus 0.014, with a perfect driver. We found that gain after we had frozen the submission. It also learned to exploit the perfect driver: with our simulated typical driver on generated stints, not the official score, it is 2.38 lower than Model 1, plus or minus 0.61.
Source: DIARY.md 4.76 and 4.77; solution/runs_local/final/results.json (meta.paired_gen)

### 25. How much does the network inside the submission contribute?
Not much, and we say so. It sets the price on lap 1 and on stretches the model has not learned yet. When we measured it on an early version of the policy (70.25 public), it added 0.1 to 0.45 points over a well-chosen constant price. The structure, the per-lap price control and the shields carry the score.
Source: DIARY.md 4.19 and 4.55

### 26. Why did RL not help Models 2 and 4?
We ran evolution strategies for both and found no gain that held on validation, so `nn_m2.py` and `nn_m4.py` carry the behaviour-cloned networks. For Model 3, evolution strategies gained 0.44, plus or minus 0.05, with the perfect driver, but lost 0.97, plus or minus 0.10, with our simulated typical driver on generated stints. Tuning on a perfect driver does not transfer to a human.
Source: DIARY.md 4.77; solution/runs_local/final/results.json (meta.paired_gen)

## Validation and honesty

### 27. Did you overfit the five public stints?
We tried not to, and we can show the test. We tested changes paired against the current file on fresh generated stints, and the final numbers use 100 stints (seeds 7300000 to 7300099) never used for tuning. We dropped changes that helped only the public files: one lift-window change was worth about 0.1 publicly but about 0.02 worse per stint on generated stints. The limit is that the generated stints are cut from the same public files.
Source: DIARY.md 4.67 and 4.75; web/presentation.html (Limits)

### 28. How do you know the simulated driver is realistic?
We don't know it fully, and we say so. The lift reaction times and miss rates rest on published measurements, for example 0.45 s and 3 % misses for a typical driver. The release reaction and the shortest lift are our own extrapolations, and the "tired" level is a stress setting. With all errors off, the harness reproduces `test.py` to within 0.006 points per stint on all 12 non-pedal files. No real driver has tested it yet.
Source: solution/runs_local/agent_research_human.md sections 1 and 3; solution/runs_local/final/results_table.txt (line 1)

### 29. Where do the driver reaction numbers come from?
For a good driver we started from a simple visual reaction time of about 0.21 to 0.23 s (Woods et al. 2015) and added time for the foot and the driving task. Typical uses the 0.5 s perception part of Green's anticipated braking figure, and tired uses in-drive detection times of 0.57 to 0.60 s (Merat et al. 2015). Miss rates of 3 % and 7 % come from detection-response studies (Ranney et al. 2019, NHTSA).
Source: solution/runs_local/agent_research_human.md; web/presentation/presentation_data.js (research)

### 30. How different is `test.py` from the real car?
`test.py` is a simplified model of the car, so our scores are a guide, not a real-car result. For example, when the cue is on and the throttle is above 5 %, it replaces the logged power with a simple coast model. A real test with a driver is the next step.
Source: README.md ("Honest limits"); test.py lines 265 to 282

### 31. Did you use AI tools?
Yes. The rules allow AI-assisted development tools. We used Claude Code (an AI coding assistant) and its sub-agents to write and run much of the code, the training and evaluation scripts and the presentation page. We set the direction, chose between approaches, checked the official scores and built and tested the ESP32 wheel. DIARY.md logs each step. (Team: read this through and change it if it does not match how you worked.)
Source: none (team answer)

## The driver display and hardware

### 32. What does the driver actually see, and does it flicker?
The lamp lights only on a real instruction from the model and goes dark on the same frame the brake is touched or the corner gets tighter than 40 m. It bridges cue gaps of up to 0.4 s and does not relight within 0.5 s. On the three HID test laps it gave 6, 7 and 6 flashes of 0.3 to 0.5 s, with zero frames lit while braking or in a tight corner. Battery and voltage warnings are separate steady lamps.
Source: web/presentation.html (Driver display); DIARY.md 4.63

### 33. So the lamp is not the cue the scorer scored?
Correct, for Model 1. The filter changes only what the driver sees, and the scored car still follows the raw cue, so the lamp is lit on some rows where the car is not coasting. On ds1 in the race viewer, the viewer's first lamp rule gave 467 flashes and our filter gives 163. Models 3 and 4 remove that mismatch at the source.
Source: web/presentation.html (Driver display); DIARY.md 4.64

### 34. Is the 3D demo real data?
The numbers and positions are. Every car is run through the judges' own `simulate_trace` in `test.py`, and the points in the race data equal the official ones on all five stints. On ds5 the never-cue car hits the 392 V cutoff on lap 21, and Model 1 finishes. The track shape is the organisers' track.csv. The EV1 car model was made by our team; the venue props are CC0 assets listed in web/ASSETS.md.
Source: DIARY.md 4.64 and 4.66; DEVPOST.md

### 35. Does it run on real hardware?
The race viewer can feed an ESP32 steering-wheel unit over Web Serial at 10 Hz. We built and tested it on an ESP32 board and show it live on stage. The firmware is in hardware/. The screen version ran live in a browser with 626 of 626 frames received, none missed, and the latest frame 1.06 ms late.
Source: web/presentation.html (Driver display); DIARY.md 4.63

### 36. How will the display handle the private judging lap, which ends near 2 % charge?
We made stand-ins of that lap from HID test 2, shifted to 6.5 % falling to 2.02 % charge and a 392.8 V low point, with added noise. The lamp gave 10 flashes, the shortest 2 frames, with no rule breaks. The voltage warning changed 4 times in 62 s and the low-charge warning once.
Source: DIARY.md 4.63

## Future work and safety

### 37. What would you do next?
First, a perfect-driver fallback for Models 2 and 4: drive like Model 1 while the driver follows the light with no delay, and switch back the moment they slip. We did not build it before the talk. Second, a haptic throttle pedal. Third, a test with a real driver, so we can check the simulated-driver numbers.
Source: DEVPOST.md ("What's next"); DIARY.md 4.79

### 38. Tell us about the TENS or EMS idea. Is it safe?
It is only an idea for future work. Nothing is built or tested, and we would not demo it while anything is being driven. Safety would come first: EMS rather than TENS settings, on the tibialis anterior muscle, with a driver override and a kill switch, checks for medical contraindications, and the slow block rates of Models 3 and 4. Whether FSAE rules allow it: Check before saying.
Source: DIARY.md 4.79

### 39. Why a haptic pedal?
A pedal that pushes back at the lift point lets the driver feel the cue instead of having to see it. We see it as the safer version of the TENS idea. It is future work, and we have no measurements for it.
Source: DEVPOST.md ("What's next"); DIARY.md 4.79

## The theme "Afterlife"

### 40. How does this fit the "Afterlife" theme?
Coasting spends momentum the car already has instead of new battery. Keeping the pack from running flat keeps it healthy for later use. And we reuse recorded telemetry from past stints to tune the strategy.
Source: README.md ("Theme: Afterlife")
