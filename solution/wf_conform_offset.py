"""wf_conform_offset.py <seed0> <n>: a hidden file that does not start at 100 % SoC with a zeroed energy counter
(public HID lap 1 starts at soc 77.917 % with cum_energy_kwh 1.113 kWh). test.py books max(0, cum_energy_kwh[0]) at row 0
and starts its internal SoC at soc_pct[0], so the starting counter is debited from an SoC that already excludes it.
Variants of each generated stint, all written to CSV and scored by the REAL evaluate_scenario (and by fastsim from the CSV):
  V0 soc0 100,    counter as gen (starts ~0)
  V1 soc0 77.917, counter as gen (starts ~0)
  V2 soc0 77.917, counter + 1.113 kWh (HID lap-1 start)
  V3 as V2, but current / power / energy steps scaled so the logged stint uses 3.83 kWh (77.9 % -> 2 %, physically consistent)
  V4 as V1 (counter from 0), scaled like V3
IR rows in laps >= 18 are labelled PHASE5_LOW_SOC_ENDGAME, other IR rows PHASE4_NOISY_HIGH_IR, the rest PHASE1_BASE.
Also records the policy's mode choice (first lap in row mode) and its first lap-energy figure (fastsim, same file)."""
import os, sys, shutil, numpy as np, pandas as pd
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = os.path.join(HERE, "wf_conform_tmp")
KINDS = ["single", "composite", "endgame", "endgame", "composite", "single"]
VARS = [("V0", 100.0, 0.0, False), ("V1", 77.917, 0.0, False), ("V2", 77.917, 1.113, False), ("V3", 77.917, 1.113, True), ("V4", 77.917, 0.0, True)]
def work(args):
    seed, kind = args
    off = fs.official(); off.plot_scenario_comparison = lambda *a, **k: ""
    track = fs.load_track(); tdf = off.load_clean_csv(os.path.join(fs.DATA, "track.csv"))
    sc = gen.random_scenario(np.random.default_rng(seed), track, kind=kind, idx=seed)
    out = []
    for tag, soc0, off0, resc in VARS:
        folder = os.path.join(TMP, "o%d%s" % (seed, tag)); os.makedirs(folder, exist_ok=True)
        df = pd.DataFrame({c: np.asarray(sc.a[c], dtype=float) for c in fs.Scenario.COLS}); df.insert(0, "time_s", np.arange(len(df)) * 0.1)
        if resc:
            f = 3.83 / float(np.sum(sc.dE))
            df["bus_current_a"] *= f; df["dc_power_kw"] *= f; df["cum_energy_kwh"] = np.cumsum(np.asarray(sc.dE) * f)
        df["cum_energy_kwh"] = df["cum_energy_kwh"] + off0
        df["soc_pct"] = soc0 - (df["cum_energy_kwh"] - df["cum_energy_kwh"].iloc[0]) / 5.04 * 100.0
        ir = sc.phase_ir > 1.1
        df["stint_phase"] = np.where(ir & (df["lap"].values >= 18), "PHASE5_LOW_SOC_ENDGAME", np.where(ir, "PHASE4_NOISY_HIGH_IR", "PHASE1_BASE"))
        path = os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv"); df.to_csv(path, index=False)
        odf = off.load_clean_csv(path)
        rr = {}
        for pol in ("never", "ours"):
            step = (lambda t, k_: {"lift_cue": 0}) if pol == "never" else off.load_team_strategy(os.path.join(HERE, "team_submission.py"))
            res, _ = off.evaluate_scenario("hidden_stress_22lap", odf, tdf, step, ir_scale=1.25, plots_dir=folder)
            rr[pol] = __import__('dataclasses').asdict(res)
        fsc = fs.load_scenario(os.path.basename(path), data_dir=folder)
        m = h.fresh(); modes = []; lastlap = [0]
        def st_(t, k_):
            o = m.step(t, k_)
            if t["lap"] != lastlap[0]:
                lastlap[0] = t["lap"]; modes.append(int(m._POLICY.row_mode))
            return o
        fst = fs.run(fsc, track, step_fn=st_); fr = fs.score(fsc, track, fst)
        P = m._POLICY
        first_row = next((i + 1 for i, x in enumerate(modes) if x), None)
        e1 = P.lap_hist[0]["e"] if P.lap_hist else float("nan")
        out.append((seed, sc.kind, tag, rr["never"], rr["ours"], fr["total"], first_row, e1))
        shutil.rmtree(folder, ignore_errors=True)
    return out
if __name__ == "__main__":
    s0 = int(sys.argv[1]); n = int(sys.argv[2])
    with Pool(6) as pool:
        res = pool.map(work, [(s0 + i, KINDS[i % len(KINDS)]) for i in range(n)], chunksize=1)
    import json
    json.dump(res, open("wf_conform_offset_%d.json" % s0, "w"))
    for block in res:
        for seed, kind, tag, N, O, ftot, fr_lap, e1 in block:
            print("%d %-9s %s | never: %s soc %.2f minV %.1f score %.2f | ours: %s soc %.2f minV %.1f score %.2f %s | fastsim-from-CSV ours %.2f | row mode from lap %s, lap-1 energy %.4f kWh" % (
                seed, kind, tag, "PASS" if N["passed_gate"] else "FAIL", N["final_soc_pct"], N["min_voltage_v"], N["score_total"],
                "PASS" if O["passed_gate"] else "FAIL(" + O["failure_reason"] + ")", O["final_soc_pct"], O["min_voltage_v"], O["score_total"], O["score_breakdown"],
                ftot, fr_lap, e1), flush=True)
