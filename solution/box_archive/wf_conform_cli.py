"""wf_conform_cli.py <seed>: one generated endgame stint (IR rows in laps >= 18 labelled PHASE5_LOW_SOC_ENDGAME) through the
UNSTUBBED official command line (test.py --hidden-only, plots and JSON on), against fastsim on the in-memory stint."""
import os, sys, json, shutil, subprocess, numpy as np, pandas as pd
import fastsim as fs, gen, harness as h
HERE = os.path.dirname(os.path.abspath(__file__)); seed = int(sys.argv[1])
folder = os.path.join(HERE, "wf_conform_tmp", "cli%d" % seed); os.makedirs(folder, exist_ok=True)
shutil.copy(os.path.join(fs.DATA, "track.csv"), folder)
track = fs.load_track(); sc = gen.random_scenario(np.random.default_rng(seed), track, kind="endgame", idx=seed)
df = pd.DataFrame({c: sc.a[c] for c in fs.Scenario.COLS}); df.insert(0, "time_s", np.arange(len(df)) * 0.1)
ir = sc.phase_ir > 1.1
df["stint_phase"] = np.where(ir & (df["lap"].values >= 18), "PHASE5_LOW_SOC_ENDGAME", np.where(ir, "PHASE4_NOISY_HIGH_IR", "PHASE1_BASE"))
df.to_csv(os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv"), index=False)
js = os.path.join(folder, "out.json")
p = subprocess.run([sys.executable, "-W", "ignore", os.path.join(fs.ROOT, "test.py"), "--strategy", os.path.join(HERE, "team_submission.py"),
                    "--data-dir", folder, "--hidden-only", "--plots-dir", os.path.join(folder, "plots"), "--json-out", js],
                   capture_output=True, text=True, encoding="utf-8", errors="ignore")
d = json.load(open(js))["scenarios"][0]
r = fs.score(sc, track, fs.run(sc, track, step_fn=h.fresh().step))
print("PHASE5 rows %d, PHASE4 rows %d" % ((df.stint_phase == "PHASE5_LOW_SOC_ENDGAME").sum(), (df.stint_phase == "PHASE4_NOISY_HIGH_IR").sum()))
print("official CLI:", {k: d[k] for k in ("failure_reason", "orig_time_s", "sim_time_s", "orig_final_soc_pct", "final_soc_pct", "min_voltage_v", "max_power_kw", "chatter_events", "spatial_f1", "rebudget_rmse_kwh", "avg_step_ms", "score_total", "score_breakdown")})
print("fastsim     : total %.4f soc %.4f base %.4f minV %.4f events %d f1 %.4f fails %s" % (r["total"], r["soc"], r["base_soc"], r["min_v"], r["events"], r["f1"] / 7, r["fails"]))
print("plots:", sorted(os.listdir(os.path.join(folder, "plots"))))
shutil.rmtree(folder, ignore_errors=True)
