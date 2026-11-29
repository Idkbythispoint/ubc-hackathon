"""wf_conform_short.py: stint scaling branch (logged_laps != 22): real evaluate_scenario vs fastsim on
(a) generated stint 320030 cut to laps 1-7, (b) hid_test_2 (one lap numbered 21 -> logged_laps 21, scale 22/21), (c) generated
stint 320031 with laps 9-22 only (lap numbers kept: logged_laps 22 but 14 laps of rows)."""
import os, glob, dataclasses, numpy as np, pandas as pd
import fastsim as fs, gen, harness as h
HERE = os.path.dirname(os.path.abspath(__file__))
off = fs.official(); off.plot_scenario_comparison = lambda *a, **k: ""
track = fs.load_track(); tdf = off.load_clean_csv(os.path.join(fs.DATA, "track.csv"))
def todf(sc):
    df = pd.DataFrame({c: sc.a[c] for c in fs.Scenario.COLS}); df.insert(0, "time_s", np.arange(len(df)) * 0.1)
    df["stint_phase"] = np.where(sc.phase_ir > 1.1, "PHASE4_NOISY_HIGH_IR", "PHASE1_BASE"); return df
a = todf(gen.random_scenario(np.random.default_rng(320030), track, kind="composite", idx=1)); a = a[a.lap <= 7].reset_index(drop=True)
b = off.load_clean_csv(glob.glob(os.path.join(fs.ROOT, "Data for HID opperation", "hid_test_2*"))[0])
c = todf(gen.random_scenario(np.random.default_rng(320031), track, kind="endgame", idx=1)); c = c[c.lap >= 9].reset_index(drop=True)
for tag, df, ir in (("7 laps", a, 1.25), ("hid_test_2", b, 1.25), ("laps 9-22", c, 1.25)):
    for pol in ("never", "ours"):
        step = (lambda t, k_: {"lift_cue": 0}) if pol == "never" else off.load_team_strategy(os.path.join(HERE, "team_submission.py"))
        r = dataclasses.asdict(off.evaluate_scenario("x", df, tdf, step, ir_scale=ir, plots_dir=".")[0])
        sc = fs.Scenario(df, ir_scale=ir, phase_ir=(np.where(df.stint_phase.astype(str).isin(["PHASE4_NOISY_HIGH_IR", "PHASE5_LOW_SOC_ENDGAME"]), 1.25, 1.0)
                                                   if df.stint_phase.astype(str).str.startswith("PHASE").any() else None))
        st = fs.run(sc, track, cues=[0] * sc.n) if pol == "never" else fs.run(sc, track, step_fn=h.fresh().step)
        f = fs.score(sc, track, st)
        print("%-10s %-5s logged_laps %d | real: %s time %.2f soc %.2f minV %.2f ev %d f1 %.3f total %.2f | fast: %s time %.2f soc %.2f minV %.2f ev %d total %.4f" % (
            tag, pol, st["logged_laps"], r["failure_reason"], r["sim_time_s"], r["final_soc_pct"], r["min_voltage_v"], r["chatter_events"], r["spatial_f1"], r["score_total"],
            ",".join(f["fails"]) or "PASS", st["norm_time_s"], f["soc"], f["min_v"], f["events"], f["total"]), flush=True)
