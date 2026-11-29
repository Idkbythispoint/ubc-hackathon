"""wf_conform_nan.py: does fastsim match test.py when a telemetry column has missing values (sensor dropouts)?
test.py's load_clean_csv only drops rows with NaN in time_s / lap_distance_m / speed_kmh / soc_pct, so NaN in
bus_current_a, dc_power_kw, cum_energy_kwh, throttle_pct, brake_pct, g_* reaches simulate_trace.
Cases are built from ds4 (noisy) and a generated endgame stint (seed 320100), 0.3 % of rows blanked at random."""
import os, sys, numpy as np, pandas as pd
import fastsim as fs, gen, harness as h
HERE = os.path.dirname(os.path.abspath(__file__))
off = fs.official(); off.plot_scenario_comparison = lambda *a, **kw: ""
track = fs.load_track(); tdf = off.load_clean_csv(os.path.join(fs.DATA, "track.csv"))
def score_real(df, ir, pol):
    step = (lambda t, k: {"lift_cue": 0}) if pol == "never" else off.load_team_strategy(os.path.join(HERE, "team_submission.py"))
    seen = []
    def wrap(t, k):
        seen.append(t["bus_voltage_v"]); return step(t, k)
    res, _ = off.evaluate_scenario("x", df, tdf, wrap, ir_scale=ir, plots_dir=".")
    return res, min(seen)
def score_fast(df, ir, pol):
    sc = fs.Scenario(df, name="x", ir_scale=ir)
    seen = []
    m = h.fresh()
    def wrap(t, k):
        seen.append(t["bus_voltage_v"]); return m.step(t, k)
    st = fs.run(sc, track, cues=[0] * sc.n) if pol == "never" else fs.run(sc, track, step_fn=wrap)
    r = fs.score(sc, track, st)
    return r, (min(seen) if seen else None), (sum(1 for v in seen if v != v))
base_ds4 = off.load_clean_csv(os.path.join(fs.DATA, "BC_Hacks_noisy_data.csv"))
for col in ("bus_current_a", "cum_energy_kwh", "dc_power_kw"):
    rng = np.random.default_rng(320200)
    df = base_ds4.copy(); idx = rng.choice(np.arange(1, len(df)), size=int(0.003 * len(df)), replace=False)
    df.loc[idx, col] = np.nan
    for pol in ("never", "ours"):
        R, vmin_real = score_real(df, 1.25, pol)
        F, vmin_fast, nnan = score_fast(df, 1.25, pol)
        print("ds4 NaN in %-14s %-5s | real: %s total %.2f soc %.2f minV %.1f bd %s, lowest telemetry V seen %.2f | fast: fails %s total %s soc %s minV %s, telemetry V NaN rows %s" % (
            col, pol, R.failure_reason, R.score_total, R.final_soc_pct, R.min_voltage_v, R.score_breakdown, vmin_real,
            F["fails"], F["total"], F["soc"], F["min_v"], nnan), flush=True)
