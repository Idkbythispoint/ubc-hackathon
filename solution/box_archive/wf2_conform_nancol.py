"""wf2_conform_nancol.py <seed0> <n>: which NaN column makes fastsim diverge from test.py? For n generated stints, 2 % NaN cells
in ONE column at a time (bus_current_a, dc_power_kw, cum_energy_kwh, throttle_pct, brake_pct, g_lat, g_long, total_distance_m),
written to CSV with stint_phase; REAL evaluate_scenario vs fastsim.load_scenario on the same CSV, never-cue and ours."""
import os, sys, shutil, json, numpy as np, pandas as pd
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = "/tmp/wf2_conform_nan"
COLS = ["bus_current_a", "dc_power_kw", "cum_energy_kwh", "throttle_pct", "brake_pct", "g_lat", "g_long", "total_distance_m"]
def work(args):
    seed, col = args
    off = fs.official(); cap = {}
    off.plot_scenario_comparison = lambda name, ot, mt, os_, ms, pdir: cap.update(ms=ms, os=os_) or ""
    track = fs.load_track(); tdf = off.load_clean_csv(os.path.join(fs.DATA, "track.csv"))
    sc = gen.random_scenario(np.random.default_rng(seed), track, idx=seed)
    d = pd.DataFrame({c: sc.a[c] for c in fs.Scenario.COLS}); d.insert(0, "time_s", np.arange(sc.n) * 0.1)
    d["stint_phase"] = np.where(sc.phase_ir > 1.1, "PHASE4_NOISY_HIGH_IR", "PHASE1_BASE")
    rng = np.random.default_rng(seed * 31 + COLS.index(col))
    idx = rng.choice(np.arange(1, sc.n), size=int(0.02 * sc.n), replace=False); d.loc[idx, col] = np.nan
    folder = os.path.join(TMP, "%d_%s" % (seed, col)); os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv"); d.to_csv(path, index=False)
    odf = off.load_clean_csv(path); fsc = fs.load_scenario(os.path.basename(path), ir_scale=1.25, data_dir=folder)
    out = []
    for pol in ("never", "ours"):
        step = (lambda t, k: {"lift_cue": 0}) if pol == "never" else off.load_team_strategy(os.path.join(HERE, "team_submission.py"))
        res, _ = off.evaluate_scenario("hidden_stress_22lap", odf, tdf, step, ir_scale=1.25, plots_dir=folder)
        fb = fs.run(fsc, track, cues=[0] * fsc.n)
        st = fb if pol == "never" else fs.run(fsc, track, step_fn=h.fresh().step)
        fr = fs.score(fsc, track, st, base=fb)
        out.append((seed, sc.kind, col, pol, res.score_total, res.failure_reason[:40], res.final_soc_pct, res.min_voltage_v,
                    round(fr["total"], 3), ",".join(fr["fails"]) or "PASS", fr["soc"], fr["min_v"]))
    shutil.rmtree(folder, ignore_errors=True)
    return out
if __name__ == "__main__":
    s0, n = int(sys.argv[1]), int(sys.argv[2])
    with Pool(16) as pool:
        res = pool.map(work, [(s, c) for s in range(s0, s0 + n) for c in COLS], chunksize=1)
    for col in COLS:
        rr = [x for r in res for x in r if x[2] == col]
        worst = max(abs(x[4] - x[8]) for x in rr); gd = sum(1 for x in rr if (x[5] == "PASS") != (x[9] == "PASS"))
        print("%-17s n %d  max |real total - fast total| %.3f  gate disagreements %d" % (col, len(rr), worst, gd))
        for x in rr:
            print("     %d %-9s %-5s real %6.2f %-40s soc %7.2f minV %6.1f | fast %7.3f %-10s soc %s minV %s" % (x[0], x[1], x[3], x[4], x[5], x[6], x[7], x[8], x[9], x[10], x[11]))
