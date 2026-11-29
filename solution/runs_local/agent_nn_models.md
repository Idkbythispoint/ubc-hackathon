# Neural versions of M2 / M3 / M4: behaviour cloning + DAgger, then evolution strategies

Agent "neural track". Research only: the submission is team_submission.py, which this work never touched.

Two kinds of numbers appear below, and every table says which it is:
- **official**: test.py on the 5 public stints, no pedal key.
- **harness**: our human-in-the-loop harness (human_sim.py). This is NOT the official score.
  The "perfect" level is the official scorer's physics. Check: driver_mode_v2 gives 75.34 and nn_m3_bc gives 75.31 in both test.py and the harness.

SE is the standard error of a mean over stints (or over stint x human-seed runs where stated). "Paired" means the same stints and the same human seeds for both entries (common random numbers).

## 0. Headline (final, 06:10)

- **The BC + DAgger copies match their teachers in every model.**
  - Official: within -0.03 to +0.23 of the teacher.
  - Harness on 100 held-out generated stints: paired difference on runs where both pass is within +-0.16 at every level (most within +-0.11).
- **ES beat BC only for M3, and only with the perfect driver.**
  - nn_m3.py: official 75.61 vs BC 75.31 vs teacher 75.34.
  - Harness, perfect driver, 100 fresh stints: +0.389 +- 0.040 vs BC.
  - It is WORSE than BC under simulated humans: -0.63 / -1.12 / -1.57 at good / typical / tired, on runs where both pass.
- **ES for M4 and M2 found no validated improvement** (0 accepted checkpoints).
  - nn_m4.py / nn_m2.py therefore carry the validated BC networks. They are identical to nn_m4_bc.py / nn_m2_bc.py, and their headers say so.
  - The unvalidated ES centres are shipped separately as nn_m4_es_attempt.py / nn_m2_es_attempt.py.
- **Safety bar NOT met.** No human-aware model, structured or neural, reaches zero gate failures under good / typical / tired.
  - Final teachers on 100 stints (6200200-299): M4 0 / 2 / 2 failed runs, M2 1 / 1 / 2. The neural copies are the same within +-1 run.
  - Known-bad set 5400000-099 at typical:
    - M4: teacher, BC and ES attempt each fail 3 / 100 runs (lowest 373.1-374.6 V).
    - M2: teacher and BC fail 3 / 100, the ES attempt 2 / 100.
    - M3: 5 / 100, ES 6 / 100.
  - All failures are on the voltage gate. The late-driver protection (sh_pw) lives in the hard rules, which the networks share with their teachers.
  - The earlier teacher config (before sh_pw) failed 3 / 6 / 9 of 100 on the same set.

### Official test.py, 5 public stints, no pedal key
| file | weighted | ds1 | ds2 | ds3 | ds4 | ds5 | gates | chatter events ds1..ds5 | slowest avg ms/step |
|---|---|---|---|---|---|---|---|---|---|
| driver_mode_v2.py (M3 teacher) | 75.34 | 72.61 | 80.02 | 73.71 | 80.04 | 70.22 | all PASS | 367/14/172/12/375 | 0.15 |
| **nn_m3_bc.py** | 75.31 | 72.63 | 79.99 | 73.75 | 80.04 | 70.04 | all PASS | 367/14/171/12/373 | 0.17 |
| **nn_m3.py** (ES) | **75.61** | 72.59 | 80.07 | 74.40 | 79.97 | 70.86 | all PASS | 366/14/157/14/365 | 0.18 |
| model4_human.py (M4 teacher) | 75.13 | 72.26 | 80.25 | 73.01 | 80.14 | 69.93 | all PASS | 363/5/171/10/362 | 0.19 |
| **nn_m4_bc.py** = **nn_m4.py** | 75.36 | 72.57 | 80.37 | 73.69 | 79.87 | 70.23 | all PASS | 363/3/169/12/364 | 0.25 |
| nn_m4_es_attempt.py | 75.36 | 72.61 | 80.40 | 74.08 | 80.19 | 69.43 | all PASS | 359/3/157/9/342 | 0.25 |
| model4_human_pedal.py | 75.13 | 72.26 | 80.25 | 73.01 | 80.14 | 69.93 | all PASS | 363/5/171/10/362 | 0.20 |
| **nn_m4_pedal_bc.py** | 75.36 | 72.57 | 80.37 | 73.69 | 79.87 | 70.23 | all PASS | = nn_m4_bc | 0.25 |
| model2_human.py (M2 teacher) | 75.60 | 73.04 | 80.25 | 73.20 | 80.14 | 71.37 | all PASS | 752/5/803/10/891 | 0.15 |
| **nn_m2_bc.py** = **nn_m2.py** | 75.81 | 73.04 | 80.29 | 73.67 | 80.12 | 71.91 | all PASS | 752/5/799/10/883 | 0.19 |
| nn_m2_es_attempt.py | 75.89 | 72.94 | 80.32 | 73.91 | 80.01 | 72.21 | all PASS | 732/4/802/12/874 | 0.19 |
| model2_human_pedal.py | 75.60 | 73.04 | 80.25 | 73.20 | 80.14 | 71.37 | all PASS | 752/5/803/10/891 | 0.15 |
| **nn_m2_pedal_bc.py** | 75.81 | 73.04 | 80.29 | 73.67 | 80.12 | 71.91 | all PASS | = nn_m2_bc | 0.19 |

Raw results: runs_local/nnx/official_*.json.
- Pedal files without the driver_lift key (test.py) switch to the no-pedal model: its observation (pedal_fb energy) and its network.
  - The no-pedal network is inlined as NET_FB.
  - Per-stint official scores are identical to nn_m4_bc / nn_m2_bc.
  - Before this fallback was added, nn_m4_pedal_bc scored 75.17 in test.py, playing its own network on the energy path.
- Shipped-file check: all eight distinct files were run through ha_eval.py (public stints, typical, 2 human seeds, pedal key on for the pedal files). All 80 runs equal the nnx_eval numbers below exactly (runs_local/nnx/haeval_files_check.json).

### Harness, public stints (weighted as test.py), 5 human seeds, mean over seeds +- SE over seeds
| model | net | perfect | good | typical | tired |
|---|---|---|---|---|---|
| M3 | teacher (driver_mode_v2) | 75.340 | 69.822 +- 0.082 | 64.795 +- 0.188 | 56.904 +- 0.414 |
| M3 | BC (nn_m3_bc) | 75.311 | 69.716 +- 0.075 | 64.603 +- 0.040 | 56.948 +- 0.245 |
| M3 | ES (nn_m3) | 75.609 | 69.402 +- 0.049 | 63.927 +- 0.081 | 56.113 +- 0.208 |
| M4 | teacher (model4_human) | 75.130 | 73.395 +- 0.053 | 72.877 +- 0.063 | 71.959 +- 0.102 |
| M4 | BC (nn_m4_bc) | 75.357 | 73.287 +- 0.058 | 72.671 +- 0.196 | 72.030 +- 0.142 |
| M4 | ES attempt (nn_m4_es_attempt) | 75.365 | 73.544 +- 0.035 | 72.988 +- 0.187 | 72.179 +- 0.120 |
| M4 pedal | teacher (model4_human_pedal, with driver_lift) | 74.654 | 73.528 +- 0.036 | 72.946 +- 0.037 | 71.481 +- 0.130 |
| M4 pedal | BC (nn_m4_pedal_bc, with driver_lift) | 74.529 | 73.528 +- 0.042 | 72.836 +- 0.077 | 71.541 +- 0.152 |
| M2 | teacher (model2_human) | 75.601 | 74.292 +- 0.059 | 73.630 +- 0.102 | 72.290 +- 0.108 |
| M2 | BC (nn_m2_bc) | 75.814 | 74.314 +- 0.054 | 73.450 +- 0.095 | 72.105 +- 0.067 |
| M2 | ES attempt (nn_m2_es_attempt) | 75.890 | 74.291 +- 0.039 | 73.513 +- 0.078 | 72.501 +- 0.088 |
| M2 pedal | teacher (model2_human_pedal, with driver_lift) | 75.667 | 74.366 +- 0.054 | 73.548 +- 0.069 | 71.763 +- 0.135 |
| M2 pedal | BC (nn_m2_pedal_bc, with driver_lift) | 75.561 | 74.337 +- 0.045 | 73.551 +- 0.051 | 71.848 +- 0.095 |

- All runs on public stints passed the gates.
- "perfect" in the pedal rows has the driver_lift key present, so it is not the official number.
- Raw results: runs_local/nnx/pubf_*.json / .log.

### Harness, generated held-out stints 6200200-6200299 (n = 100 stints, human seed 0)
Full tables with min V and both-pass pairing: runs_local/nnx/final_tables.md.
Each cell is mean +- SE, then [failed runs / 100].

| model | net | perfect | good | typical | tired |
|---|---|---|---|---|---|
| M3 | teacher | 69.675 +- 0.584 [0] | 61.429 +- 1.538 [5] | 55.496 +- 1.579 [6] | 49.233 +- 1.453 [5] |
| M3 | BC | 69.658 +- 0.583 [0] | 61.414 +- 1.535 [5] | 56.135 +- 1.479 [5] | 49.164 +- 1.458 [5] |
| M3 | ES | 70.046 +- 0.565 [0] | 61.375 +- 1.405 [4] | 55.074 +- 1.488 [5] | 47.675 +- 1.488 [5] |
| M4 | teacher | 68.410 +- 0.642 [0] | 64.447 +- 0.848 [0] | 62.220 +- 1.262 [2] | 60.789 +- 1.285 [2] |
| M4 | BC | 68.305 +- 0.647 [0] | 63.924 +- 1.055 [1] | 62.816 +- 1.091 [1] | 60.826 +- 1.284 [2] |
| M4 | ES attempt | 68.121 +- 0.674 [0] | 63.420 +- 1.236 [2] | 62.333 +- 1.261 [2] | 60.961 +- 1.288 [2] |
| M4 pedal | teacher | - | 64.550 +- 0.846 [0] | 62.250 +- 1.267 [2] | 60.102 +- 1.420 [3] |
| M4 pedal | BC | - | 64.090 +- 1.051 [1] | 62.903 +- 1.095 [1] | 59.947 +- 1.418 [3] |
| M2 | teacher | 69.567 +- 0.603 [0] | 64.705 +- 1.057 [1] | 63.449 +- 1.094 [1] | 61.037 +- 1.300 [2] |
| M2 | BC | 69.662 +- 0.597 [0] | 64.715 +- 1.049 [1] | 63.479 +- 1.092 [1] | 61.131 +- 1.296 [2] |
| M2 | ES attempt | 69.803 +- 0.594 [0] | 65.209 +- 0.834 [0] | 63.609 +- 1.086 [1] | 61.290 +- 1.288 [2] |
| M2 pedal | teacher | - | 64.945 +- 1.043 [1] | 63.034 +- 1.259 [2] | 61.148 +- 1.291 [2] |
| M2 pedal | BC | - | 65.014 +- 1.034 [1] | 63.589 +- 1.088 [1] | 61.026 +- 1.285 [2] |

#### Paired differences on the same set (runs where both pass; n = 94-100)
| comparison | perfect | good | typical | tired |
|---|---|---|---|---|
| M3 BC vs teacher | -0.017 +- 0.023 | -0.015 +- 0.042 | +0.059 +- 0.061 | -0.073 +- 0.086 |
| **M3 ES vs BC** | **+0.389 +- 0.040** | -0.628 +- 0.087 | -1.117 +- 0.118 | -1.567 +- 0.157 |
| M4 BC vs teacher | -0.105 +- 0.075 | +0.021 +- 0.051 | +0.031 +- 0.089 | -0.005 +- 0.113 |
| M4 ES attempt vs BC | -0.184 +- 0.088 | +0.061 +- 0.054 | +0.084 +- 0.062 | +0.138 +- 0.112 |
| M2 BC vs teacher | +0.095 +- 0.051 | -0.009 +- 0.075 | +0.029 +- 0.093 | +0.097 +- 0.127 |
| M2 ES attempt vs BC | +0.141 +- 0.070 | -0.064 +- 0.063 | +0.132 +- 0.091 | +0.162 +- 0.124 |
| M4 pedal BC vs teacher | - | +0.102 +- 0.057 | +0.104 +- 0.067 | -0.160 +- 0.089 |
| M2 pedal BC vs teacher | - | +0.070 +- 0.056 | -0.012 +- 0.074 | -0.125 +- 0.096 |

Notes on these tables:
- The M2 / M4 "ES attempt" rows are within about 2 SE of BC everywhere. They were NOT accepted on validation, and this set must not be used to pick them, so BC stays the recommendation.
- Determinism across machines: the box and local runs gave identical teacher totals on 12 of 12 checked stints. Teacher and BC rows ran locally, ES rows on the box.

### Safety check: known-bad stints 5400000-5400099, typical, human seed 0 (n = 100)
| model | net | mean +- SE | failed runs | lowest V |
|---|---|---|---|---|
| M4 | teacher | 62.931 +- 1.387 | 3 | 373.1 |
| M4 | BC | 62.923 +- 1.385 | 3 | 374.6 |
| M4 | ES start network dag2 (old-config BC) | 62.847 +- 1.384 | 3 | 372.7 |
| M4 | ES attempt (nn_m4_es_attempt) | 63.054 +- 1.388 | 3 | 374.6 |
| M2 | teacher | 63.219 +- 1.358 | 3 | 375.2 |
| M2 | BC (= ES best = nn_m2) | 63.279 +- 1.359 | 3 | 374.1 |
| M2 | ES attempt (nn_m2_es_attempt) | 63.919 +- 1.207 | 2 | 375.6 |
| M3 | teacher (driver_mode_v2) | 56.710 +- 1.503 | 5 | 380.5 |
| M3 | BC | 56.719 +- 1.499 | 5 | 381.2 |
| M3 | ES | 55.522 +- 1.611 | 6 | 380.4 |

All failures are on the voltage gate. None of these models is human-robust by the zero-failure bar.

## 1. Architecture (the same for all models)

### Core file
- **nnx_core.py** is a copy of human_aware.py. It is rebuilt from the current teacher by **nnx_build.py**.
- Parity with the teacher files was checked by **nnx_check.py** with the network off: 0 mismatches.
  - Final teacher files: public ds1 and generated stint 6200000.
  - Earlier teachers: also 6200001.
  The cases were driver_mode_v2 (perfect), model4_human (typical, tired), model4_human_pedal (typical), model2_human (good), model2_human_pedal (tired) and human_aware defaults.

### What the network decides
- ONE decision is replaced: the per-row **desired cue** of the planner replay and the lap-1 latch.
- The network is a 50 -> 64 -> 64 -> 1 tanh MLP. It runs as a numpy forward pass at run time, with its weights inlined in the exported file. torch is used only for training.
- Speed: the slowest public stint averages 0.18-0.25 ms per step in test.py for the shipped files, against the 100 ms limit.

### Hard rules kept on top of the network (unchanged teacher code)
- The block state machine: min_on / min_off / maxb. The anti-flicker rule is therefore structural.
- cand_v10's protective cues: limp and derate.
- The voltage shield and keep_v.
- The last-lap end rule.
- The late-driver protection of the final teachers (sh_pw 5, sh_where shield, sh_arm 10).

### Features (50)
All features are computed by the teacher on the current row:
- **Row value terms:** val, save, loss, fv, plus a flag for whether the row is actionable.
- **Price and lap state:** log price, lam, lap-1 flag.
- **Plan geometry of the matched lap:** distance to the next planned block's start and end, block length, distance since the last planned end, in-block flag.
- **Learned driver delays:** in rows and in metres, plus da / db net of the learned lead.
- **Output-run state:** light on, run length, run >= min_on / min_off, blocks used / maxb, can-start, cap ok.
- **Current output block:** cumulative and drawdown of the row values.
- **Car and track:** dnb, lift-window flag, brake, throttle, speed, sin / cos of track position, lap fraction.
- **Driver observation:** observed applied action on the previous row (from driver_lift for the pedal models, otherwise inferred from the energy counter) and cue mismatch.
- **Approach and voltage:** switches in this braking approach, danger flag, voltage margin to the derate, SoC.
- **Budgets:** booked energy / time, chatter budget used, far-from-brake flag.
- **Other flags:** protective flag, end zone, number of delays seen.

### Training
- **BC:** row-weighted BCE. Weight 1 on rows where the desired cue can change the output; 0.05 on rows a hard rule decides anyway.
  Adam with OneCycle, 24-30 epochs, on GPU (box RTX 5070 or the local RTX 4070).
- **DAgger:** the network drives and the teacher labels every visited state. This is collected on the right levels (human mix plus perfect) and the network is retrained on all data.
- **ES (nnx_es.py):**
  - Antithetic Gaussian ES over all 7489 weights: 8 pairs, sigma 0.02, Adam lr 0.003, L2 pull 0.5 toward the BC weights, rank-shaped fitness.
  - Fitness is the mean harness score over 8-9 fresh generated stints per generation. Chatter and gates are inside the score (a failed gate scores 0).
  - Common random numbers: the same stints, levels and human seeds for every candidate.
  - Levels: m3 perfect; m2 and m4 good / typical / tired, cycled over the stints.
  - Every 4 generations the centre is validated on 6200000+ (m3: 60 stints; m2 / m4: 40 stints x 3 levels, human seed 0).
  - A new best is kept only with no more gate failures than BC and a paired gain over BC of more than 1.5 SE.

### Seeds
- Training stints: 7050000-7099999 only.
- Validation: 6200000-6200139.
- Final evaluation: 6200200-6200299.
- Never used: the public files (except the final reporting) and 7300000-7300099.

## 2. Teachers (final, from the structured agent, 04:14)

| model | teacher file | CONFIG |
|---|---|---|
| M3 | driver_mode_v2.py | obs cue, lead 0 |
| M4 | model4_human.py | human_aware + obs energy, lead 1, lead_cap 0.8, sh_pw 5, sh_where shield, sh_arm 10 |
| M4 pedal | model4_human_pedal.py | same, obs pedal (official runs: falls back to energy) |
| M2 | model2_human.py | M4 + nmax 30, maxb 30 |
| M2 pedal | model2_human_pedal.py | same, obs pedal |

### Earlier teachers (what the first rounds used)
- Before 04:14 the M4 teacher was human_aware.py with default CONFIG.
- The M2 teacher was the fallback named in the task: human_aware with min_on 3, min_off 3, pmin 3, nmax 24, maxb 24.
- Both were abandoned when the final teachers appeared.
- Their nets and numbers are listed in section 6 as history only. The shipped files use the final teachers.

### Data (rows recorded at keep 0.3-0.35; w=1 = rows where the desired cue matters)
| set | driver | stints | levels | rows (w=1) |
|---|---|---|---|---|
| bc_m3 | teacher | 440 (7050000-439) | perfect | 1,598,803 (1,527,088) |
| dag1_m3 | BC net | 300 (7053000-299) | perfect | 1,094,733 (1,047,160) |
| bc_m4 + bc_m4_perf (old cfg) | teacher | 440 + 150 | humans / perfect | 1,580,936 + 545,013 |
| dag1_m4 + dag1_m4_perf (old cfg) | net | 300 + 100 | humans / perfect | 1,086,861 + 361,586 |
| dag3_m4 + dag3_m4_perf (final cfg) | dag2 net | 200 (7093000-199) + 60 | humans / perfect | 828,906 + 253,576 |
| dag3_m4p (final cfg, pedal) | dag3 net | 150 (7095000-149) | humans | 623,962 |
| bc2_m2 + bc2_m2_perf (final cfg) | teacher | 300 (7090000-299) + 100 | humans / perfect | 1,107,885 + 373,546 |
| dag2b_m2 + perf (final cfg) | bc2 net | 200 (7092000-199) + 60 | humans / perfect | 738,725 + 228,008 |
| dag2b_m2p (final cfg, pedal) | dag2b net | 150 (7096000-149) | humans | 551,434 |

### Shipped networks
| model | network | trained on |
|---|---|---|
| M3 | dag1_m3 | bc_m3 + dag1_m3 |
| M4 | dag3_m4 | all M4 data, old and final cfg |
| M4 pedal | dag3_m4p | dag3_m4 fine-tuned on dag3_m4 + dag3_m4_perf + dag3_m4p |
| M2 | dag2b_m2 | bc2 + dag2b, final cfg only |
| M2 pedal | dag2b_m2p | dag2b fine-tuned with dag2b_m2p |

### Held-out row accuracy (rows where the cue matters; "edges" = rows where the label differs from the current light)
| network | held-out set | accuracy | edges accuracy |
|---|---|---|---|
| m3 BC (h64) | teacher-driven stints | 0.99696 | 0.948 |
| m3 dag1 | teacher-driven stints | 0.99701 | 0.968 |
| m4 dag2 | teacher-driven stints | 0.99684 | 0.974 |
| m2 dag2b | teacher-driven stints | 0.99620 | 0.985 |
| dag3_m4 | net-driven stints (harder) | 0.99156 | 0.843 |

One change mattered: adding the two "net of the lead" features (da - lon, db - loff) raised M4's edge accuracy from 0.788 to 0.953.

## 3. Training curves (summary)

### BC (last epoch; held-out stints, rows where the cue matters)
- m3: 24 epochs. Loss 0.009, accuracy 0.99696. Closed loop on 60 stints (6200100-159), perfect driver, vs teacher: -0.178 +- 0.215.
- m3 after one DAgger round (dag1): -0.013 +- 0.026.
- m4 (old-config teacher):
  - BC on human data only: edge accuracy 0.788. With the two lead-net features and perfect-driver data added: 0.953.
  - Closed loop on 40 stints x 4 levels vs teacher. BC: perfect -0.298 +- 0.184, typical -2.099 +- 1.193. DAgger 1: +0.034 +- 0.092 and -0.004 +- 0.096.
- Final-config M4, closed loop on 40 stints x 3 levels (6200100-139), paired vs teacher:

  | network | good | typical | tired |
  |---|---|---|---|
  | dag2 | +0.258 +- 0.109 | -0.090 +- 0.127 | -0.578 +- 0.237 |
  | dag3 (shipped) | +0.158 +- 0.101 | +0.049 +- 0.131 | -0.180 +- 0.192 |
  | dag3c | +0.110 +- 0.129 | +0.044 +- 0.115 | -0.157 +- 0.175 |

  dag3 was picked on this set, which is disjoint from the final set.
- Training logs: runs_local/nnx/*_train.log. Collection logs: runs_local/nnx/collect_*.log.

### ES (nnx_es.py; logs in runs_local/nnx/es_m3/, es_m4b/, es_m2b/, es_m4_oldcfg/)

#### M3: 78 generations, 20 box workers, about 83 s per generation, 2.1 h
Validation gain over BC on 60 stints at the perfect driver:
| generation | gain over BC |
|---|---|
| 4 | +0.047 +- 0.023 |
| 8 | +0.051 +- 0.031 |
| 20 | +0.112 +- 0.046 |
| 32 | +0.180 +- 0.043 |
| 44 | +0.309 +- 0.059 |
| 56 | +0.364 +- 0.053 |
| 72 (best, shipped) | +0.438 +- 0.061 |
| 76 | +0.428 +- 0.056 |

- Fresh held-out set (6200200-299): +0.389 +- 0.040 vs BC.
- ES optimised the perfect-driver objective only, and it traded away human robustness (section 0).

#### M4 (final config): 29 generations, 22 workers, about 80 s per generation
- Started from dag2, the old-config BC network.
- Validation: 40 stints x 3 levels; BC itself had 2 failed runs of 120.
- Gain over BC on validation: -0.60 at generation 4, -0.31 at 28. There was never a new best.

#### M2 (final config): 28 generations, 21 workers, about 56 s per generation
- Validation gain over BC: -0.018 +- 0.062 at generation 4, +0.506 +- 0.507 at 12 (one failure flip, rejected), -0.009 +- 0.083 at 24. There was never a new best.

#### M4 (old config, abandoned at 04:30 when the final teacher appeared): 28 generations
- Best at generation 12: +1.526 +- 0.833 vs BC with 16 failed runs of 120, as many as the teacher.
- That gain is failure flips, not a real improvement. Kept only as a record.

#### Why ES did not help M2 / M4
- The per-candidate fitness differences (|F+ - F-| about 0.2-0.4) are swamped by failure flips. One failed stint costs about 60 points.
- About 30 generations x 144 stints was too little signal for 7489 weights.
- For M3 (perfect driver, no failures) the same budget gave a clear gain.

## 4. History: the earlier teachers (not shipped)
- **Old M4 (human_aware defaults), on 6200200-299:**
  - Teacher fails 3 / 6 / 9 of 100 runs at good / typical / tired; dag2 fails 2 / 6 / 10.
  - Both-pass paired dag2 vs teacher: -0.001 +- 0.047, -0.004 +- 0.066, +0.119 +- 0.091.
  - Official, old-config dag2: 75.10. Old-config pedal network: 75.35.
- **Fallback M2 (min_on 3, nmax 24), on 6200200-299:**
  - Teacher fails 4 / 6 / 5 of 100 runs; BC fails 3 / 6 / 5.
  - Both-pass paired BC vs teacher: +0.000 +- 0.062, -0.116 +- 0.089, +0.104 +- 0.101.
  - Official BC: 75.87.
  - Raw: fin_m4_bc.json, fin_m2_bc.json, official_*_oldcfg.json.
- **Protection sweep on the old M4 teacher** (30 failing runs plus 41 passing runs; safety_m4_a/b.json):
  - sh_lead 1 cut failures from 30 to 2, but cost -11.9 on passing stints (66.63 -> 54.77).
  - The structured agent's sh_pw 5 / sh_arm 10 / shield-only setting is what the final teachers use.

## 5. Files

### Shipped (solution/)
Every exported file is nnx_core.py with CFG and NET inlined: numpy only, plus cand_v10.py in the same folder.
| file | contents |
|---|---|
| nn_m3_bc.py | M3 BC + DAgger, network dag1_m3 |
| nn_m3.py | M3 ES, best validated checkpoint (generation 72) |
| nn_m4_bc.py | M4 BC + DAgger, network dag3_m4 |
| nn_m4.py | M4 deployed model: the same network as nn_m4_bc.py, because ES found no validated improvement |
| nn_m4_es_attempt.py | M4 ES centre after 28 generations, NOT validated |
| nn_m4_pedal_bc.py | M4 pedal BC, network dag3_m4p, with fallback NET_FB = dag3_m4 |
| nn_m2_bc.py | M2 BC + DAgger, network dag2b_m2 |
| nn_m2.py | M2 deployed model: the same network as nn_m2_bc.py |
| nn_m2_es_attempt.py | M2 ES centre after 24 generations, NOT validated |
| nn_m2_pedal_bc.py | M2 pedal BC, network dag2b_m2p, with fallback NET_FB = dag2b_m2 |

### Pipeline (solution/)
| file | role |
|---|---|
| nnx_core.py | neural core: human_aware + network hook + feature recorder |
| nnx_build.py | rebuilds the core from the teacher |
| nnx_check.py | parity check |
| nnx_lib.py | models, run, weights I/O |
| nnx_collect.py | BC / DAgger data |
| nnx_bc_train.py | torch, training only |
| nnx_es.py | ES |
| nnx_export.py | writes the shipped files |
| nnx_eval.py | harness evaluation |
| nnx_report.py | tables |
| nnx_safety.py | config sweep on chosen cases |

### Results (solution/runs_local/nnx/)
- Networks: *.json.
- ES runs: es_m3/, es_m4b/, es_m2b/, es_m4_oldcfg/.
- Evaluations: official_*.json, pubf_*.json, fin_*.json, saf_*.json, sel_m4.json, haeval_files_check.json, final_tables.md.
- Earlier-teacher results: old_cfg/. These carry model names m4 / m2; do not merge them with the final tables.
- Data: *.npz, which are gitignored. Some data lives only on the box at /workspace/nnx (bc_m3, bc_m4, dag1_* and others) and can be regenerated with nnx_collect.py.

## 6. Not done / caveats
- **No ES for the pedal variants.** nn_m4_pedal.py and nn_m2_pedal.py were not made; only the *_pedal_bc.py files exist.
- **M2 / M4 ES gave no validated gain.** nn_m4.py / nn_m2.py are the BC networks; the ES centres are in *_es_attempt.py.
- **M3 ES is a perfect-driver specialist.** It is the best neural M3 under the official scorer, but it loses 0.6-1.6 points against BC under simulated humans.
- **The zero-failure safety bar is not met** by any human-aware model, structured or neural (section 0). The networks inherit the teachers' hard-rule protection and add no protection of their own.
- **One validation ran on hseed 0 only.** The human-level ES validation and the 6200200-299 final set use one human seed per stint, so the SE is over 100 stints. Public-stint tables use 5 seeds.
- **ES training stints:** M3 used 7060000-7060623 and the abandoned old-config M4 run also started at 7060000 (harmless, different models); final M4 used 7065000+, M2 7070000+. All training seeds are inside 7050000-7099999. Never used: 7300000-7300099 and, for tuning, the public files.
- **team_submission.py is untouched** (md5 8f2f99a65d5b2b0f4af1375e23caea8c checked at 06:10).
- **The networks match the 04:14 teachers.** md5 at 06:10:

  | file | md5 |
  |---|---|
  | human_aware.py | 081fa676... |
  | model4_human.py | ecea2ea8... |
  | model2_human.py | 5c4e4de4... |
  | model4_human_pedal.py | 2b25c611... |
  | model2_human_pedal.py | f33f399c... |
  | driver_mode_v2.py | 0a2931b3... |
  | cand_v10.py | 727612a0... |

  If a teacher's CFG changes, re-export with nnx_export.py and re-evaluate.
