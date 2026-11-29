"""wf_conform_hidstint.py: a 22-lap stand-in hidden file stitched from the organizers' three public HID laps (their own lap
generator; no regen rows; energy counter ~3-6x the integral of dc_power, 26-54 % of it on brake>1 rows).
Laps 1-9 = hid_test_1 (PHASE1_BASE 1-5, PHASE2 6-9), laps 10-20 = hid_test_3 (PHASE3 10-14, PHASE4_NOISY_HIGH_IR 15-20),
laps 21-22 = hid_test_2 (PHASE5_LOW_SOC_ENDGAME). time and distance continuous.
  A: as the HID files: soc0 77.917 %, counter starts at 1.113 kWh, soc follows the counter
  B: soc0 100 %, counter from 0
  C: as A but the energy-counter steps rescaled so the logged stint ends at 2.02 % (judging-lap description)
  D: soc0 77.917 %, counter from 0, rescaled to end at 2.02 % logged
  E: soc0 100 %, counter from 0, rescaled to end at 2.02 % logged (the premise of DIARY 4.58 (a))
Each is scored by the REAL evaluate_scenario (hidden entry, ir_scale 1.25) for never-cue and team_submission.py,
and by fastsim from the same CSV."""
import os, glob, shutil, dataclasses, numpy as np, pandas as pd
import fastsim as fs, harness as h
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = os.path.join(HERE, "wf_conform_tmp")
off = fs.official(); off.plot_scenario_comparison = lambda *a, **k: ""
track = fs.load_track(); tdf = off.load_clean_csv(os.path.join(fs.DATA, "track.csv"))
H = {k: off.load_clean_csv(glob.glob(os.path.join(fs.ROOT, "Data for HID opperation", "hid_test_%d*" % k))[0]) for k in (1, 2, 3)}
def phase(L):
    return "PHASE1_BASE" if L <= 5 else "PHASE2_RACE" if L <= 9 else "PHASE3_RACE" if L <= 14 else "PHASE4_NOISY_HIGH_IR" if L <= 20 else "PHASE5_LOW_SOC_ENDGAME"
def build(soc0, ce0, target_end=None):
    parts = []; t0 = 0.0
    for L in range(1, 23):
        src = H[1] if L <= 9 else H[3] if L <= 20 else H[2]
        d = src.copy(); n = len(d)
        d["time_s"] = t0 + np.arange(n) * 0.1; t0 = d["time_s"].iloc[-1] + 0.1
        d["lap"] = L; d["total_distance_m"] = (L - 1) * 993.85 + d["lap_distance_m"]
        ce = d["cum_energy_kwh"].values; d["dE"] = np.r_[0.0, np.diff(ce)]
        d["stint_phase"] = phase(L); parts.append(d)
    df = pd.concat(parts, ignore_index=True)
    dE = df["dE"].values
    if target_end is not None:
        dE = dE * ((soc0 - target_end) / 100 * 5.04) / dE.sum()
    df["cum_energy_kwh"] = ce0 + np.cumsum(dE)
    df["soc_pct"] = soc0 - (df["cum_energy_kwh"] - ce0) / 5.04 * 100
    return df.drop(columns=["dE"])
for tag, soc0, ce0, tgt in (("A", 77.917, 1.113, None), ("B", 100.0, 0.0, None), ("C", 77.917, 1.113, 2.02), ("D", 77.917, 0.0, 2.02), ("E", 100.0, 0.0, 2.02)):
    df = build(soc0, ce0, tgt)
    folder = os.path.join(TMP, "hid" + tag); os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv"); df.to_csv(path, index=False)
    odf = off.load_clean_csv(path)
    print("%s: rows %d laps %d | logged soc %.3f -> %.3f, logged counter %.4f -> %.4f kWh, logged min V %.1f" % (
        tag, len(odf), odf.lap.max(), odf.soc_pct.iloc[0], odf.soc_pct.iloc[-1], odf.cum_energy_kwh.iloc[0], odf.cum_energy_kwh.iloc[-1], odf.bus_voltage_v.min()))
    for pol in ("never", "ours"):
        step = (lambda t, k_: {"lift_cue": 0}) if pol == "never" else off.load_team_strategy(os.path.join(HERE, "team_submission.py"))
        r = dataclasses.asdict(off.evaluate_scenario("hidden_stress_22lap", odf, tdf, step, ir_scale=1.25, plots_dir=folder)[0])
        fsc = fs.load_scenario(os.path.basename(path), data_dir=folder)
        st = fs.run(fsc, track, cues=[0] * fsc.n) if pol == "never" else fs.run(fsc, track, step_fn=h.fresh().step)
        fr = fs.score(fsc, track, st)
        print("   %-5s REAL %s | time %.2f->%.2f soc %.2f->%.2f minV %.2f events %d F1 %.3f score %.2f %s | fastsim %.2f" % (
            pol, r["failure_reason"], r["orig_time_s"], r["sim_time_s"], r["orig_final_soc_pct"], r["final_soc_pct"], r["min_voltage_v"],
            r["chatter_events"], r["spatial_f1"], r["score_total"], r["score_breakdown"], fr["total"]), flush=True)
    shutil.rmtree(folder, ignore_errors=True)
