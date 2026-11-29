"""wf_crash_data: file-level mutations run through test.py's own simulate_trace (authoritative).
Each case: mutated dataframe -> never-cue run + fresh-module strategy run; exceptions are NOT caught
inside the loop (test.py does not catch them either), so a crash shows as 'EXC'.
usage: wf_crash_data.py [case-substring ...]"""
import sys, traceback, json
import numpy as np, pandas as pd
from multiprocessing import Pool


def concat(parts):
    """Concatenate dataframes, keeping total_distance_m and cum_energy_kwh continuous."""
    out = []; td = 0.0; ce = 0.0
    for p in parts:
        p = p.copy()
        p["total_distance_m"] = p["total_distance_m"] - p["total_distance_m"].iloc[0] + td + 2.0
        p["cum_energy_kwh"] = p["cum_energy_kwh"] - p["cum_energy_kwh"].iloc[0] + ce
        td = float(p["total_distance_m"].iloc[-1]); ce = float(p["cum_energy_kwh"].iloc[-1])
        out.append(p)
    return pd.concat(out, ignore_index=True)


def mutate(case, df):
    rng = np.random.default_rng(__import__('zlib').crc32(case.encode()) % 9000 + 310000)
    d = df.copy()
    L = d["lap"].astype(int)
    if case == "clean": return d
    if case.startswith("nan_"):              # nan_<col>_<frac>
        _, col, frac = case.split("_", 2)[0], "_".join(case.split("_")[1:-1]), float(case.split("_")[-1])
        msk = rng.random(len(d)) < frac
        d.loc[msk, col] = np.nan; return d
    if case == "cur_nan_laps8_9": d.loc[L.isin([8, 9]), "bus_current_a"] = np.nan; return d
    if case == "cur_nan_all": d["bus_current_a"] = np.nan; return d
    if case == "cur_zero_laps8_12": d.loc[L.between(8, 12), "bus_current_a"] = 0.0; return d
    if case == "start_lap6": return d[L >= 6].reset_index(drop=True)
    if case == "start_midlap": return d.iloc[300:].reset_index(drop=True)
    if case == "laps10": return d[L <= 10].reset_index(drop=True)
    if case == "laps15": return d[L <= 15].reset_index(drop=True)
    if case == "laps30":
        b = d[L <= 8].copy(); b["lap"] = b["lap"] + 22; return concat([d, b])
    if case == "laps44":
        b = d.copy(); b["lap"] = b["lap"] + 22; return concat([d, b])
    if case == "laps66":
        b = d.copy(); b["lap"] = b["lap"] + 22; c = d.copy(); c["lap"] = c["lap"] + 44; return concat([d, b, c])
    if case == "lap0based": d["lap"] = d["lap"] - 1; return d
    if case == "lap_reset_at12": d.loc[L >= 12, "lap"] = d.loc[L >= 12, "lap"] - 11; return d
    if case == "lap_double": d["lap"] = d["lap"] * 2; return d
    if case == "lap_skip_5":  d.loc[L >= 5, "lap"] = d.loc[L >= 5, "lap"] + 1; return d
    if case == "lap_repeat_5":
        return concat([d[L <= 5], d[L == 5], d[L > 5]])
    if case == "lap_late_flip":   # lap number increments 20 rows after the distance wraps
        idx = np.where(np.diff(L.values) != 0)[0] + 1
        for k in idx: d.loc[k:k + 19, "lap"] = L.iloc[k - 1]
        return d
    if case == "lapd_noise2": d["lap_distance_m"] = d["lap_distance_m"] + rng.normal(0, 2.0, len(d)); return d
    if case == "lapd_back_spikes":
        msk = rng.random(len(d)) < 0.01; d.loc[msk, "lap_distance_m"] -= 30.0; return d
    if case == "lapd_over_len": d.loc[L == 10, "lap_distance_m"] += 994.0; return d
    if case == "lapd_neg": d.loc[L == 10, "lap_distance_m"] -= 994.0; return d
    if case == "stop20s_lap10":
        k = int(np.where(L.values == 10)[0][200])
        blk = d.iloc[[k] * 200].copy()
        for c in ("speed_kmh", "throttle_pct", "dc_power_kw", "bus_current_a", "g_long"): blk[c] = 0.0
        return concat([d.iloc[:k], blk, d.iloc[k:]])
    if case == "speed_zero_sparse":
        msk = rng.random(len(d)) < 0.01; d.loc[msk, "speed_kmh"] = 0.0; return d
    if case == "speed_neg_sparse":
        msk = rng.random(len(d)) < 0.01; d.loc[msk, "speed_kmh"] = -20.0; return d
    if case == "phases_composite":
        ph = np.where(L <= 6, "PHASE1_A", np.where(L <= 12, "PHASE2_B", np.where(L <= 16, "PHASE3_C",
             np.where(L <= 19, "PHASE4_NOISY_HIGH_IR", "PHASE5_LOW_SOC_ENDGAME"))))
        d["stint_phase"] = ph; return d
    if case.startswith("curblk_"):     # curblk_<lap>_<rows>_<nan|zero>: block of bad current from the start of <lap>
        _, lp, nr, kind = case.split("_")
        k0 = int(np.where(L.values == int(lp))[0][0])
        d.loc[k0:k0 + int(nr) - 1, "bus_current_a"] = np.nan if kind == "nan" else 0.0; return d
    if case.startswith("curnoise_"):   # curnoise_<sigma A>
        d["bus_current_a"] = d["bus_current_a"] + rng.normal(0, float(case.split("_")[1]), len(d)); return d
    if case.startswith("curnansp_"):   # curnansp_<frac>: sparse NaN current
        msk = rng.random(len(d)) < float(case.split("_")[1]); d.loc[msk, "bus_current_a"] = np.nan; return d
    if case.startswith("socstart_"): d["soc_pct"] = d["soc_pct"] - (float(d["soc_pct"].iloc[0]) - float(case.split("_")[1])); return d
    if case == "cur_sign_flip": d["bus_current_a"] = -d["bus_current_a"]; return d
    if case == "cur_nan_lap10_on": d.loc[L >= 10, "bus_current_a"] = np.nan; return d
    if case == "cur_zero_lap10_on": d.loc[L >= 10, "bus_current_a"] = 0.0; return d
    if case == "lap_flicker":      # 3 rows reading lap-1 shortly after every lap change, and one mid-lap glitch
        idx = np.where(np.diff(L.values) != 0)[0] + 1
        for k in idx: d.loc[k + 5:k + 7, "lap"] = L.iloc[k - 1]
        return d
    if case == "lap_glitch_mid":   # one row per lap reads lap+1 in the middle of the lap
        idx = np.where(np.diff(L.values) != 0)[0] + 1
        for k in idx: d.loc[k + 300, "lap"] = L.iloc[k] + 1
        return d
    if case == "phase_midlap":     # composite phases, seams in mid-lap (resistance x1.25 from mid lap 17)
        pos = np.arange(len(d)) / len(d)
        d["stint_phase"] = np.where(pos < 0.27, "PHASE1_A", np.where(pos < 0.52, "PHASE2_B", np.where(pos < 0.75, "PHASE3_C",
                           np.where(pos < 0.88, "PHASE4_NOISY_HIGH_IR", "PHASE5_LOW_SOC_ENDGAME")))); return d
    if case == "phase_nophase": d["stint_phase"] = "nominal"; return d
    if case == "totd_nan_all": d["total_distance_m"] = np.nan; return d
    if case == "totd_const": d["total_distance_m"] = 0.0; return d
    if case == "glong_nan_totd_nan": d["total_distance_m"] = np.nan; d["g_long"] = np.nan; return d
    if case == "thr_nan_all": d["throttle_pct"] = np.nan; return d
    if case == "brk_nan_all": d["brake_pct"] = np.nan; return d
    if case == "soc_start60": d["soc_pct"] = d["soc_pct"] - 40.0; return d
    if case == "cum_reset_at12":
        d.loc[L >= 12, "cum_energy_kwh"] = d.loc[L >= 12, "cum_energy_kwh"] - float(d.loc[L == 12, "cum_energy_kwh"].iloc[0]); return d
    if case == "totd_reset_each_lap":
        d["total_distance_m"] = d["lap_distance_m"]; return d
    raise KeyError(case)


CASES = ["clean", "nan_bus_current_a_0.05", "nan_throttle_pct_0.05", "nan_brake_pct_0.05", "nan_g_long_0.05",
         "nan_total_distance_m_0.05", "nan_cum_energy_kwh_0.05", "nan_dc_power_kw_0.05", "nan_g_lat_0.05",
         "cur_nan_laps8_9", "cur_nan_all", "cur_zero_laps8_12",
         "start_lap6", "start_midlap", "laps10", "laps15", "laps30", "laps44", "laps66",
         "lap0based", "lap_reset_at12", "lap_double", "lap_skip_5", "lap_repeat_5", "lap_late_flip",
         "lapd_noise2", "lapd_back_spikes", "lapd_over_len", "lapd_neg",
         "stop20s_lap10", "speed_zero_sparse", "speed_neg_sparse", "phases_composite", "soc_start60",
         "cum_reset_at12", "totd_reset_each_lap", "cur_sign_flip", "cur_nan_lap10_on", "cur_zero_lap10_on",
         "lap_flicker", "lap_glitch_mid", "phase_midlap", "phase_nophase", "totd_nan_all", "totd_const",
         "glong_nan_totd_nan", "thr_nan_all", "brk_nan_all"]
DS = [x for x in __import__("os").environ.get("WF_DS", "ds1_unmanaged,ds3_hard_push,ds5_time_optimal").split(",")]


def job(a):
    case, name = a
    from wf_crash_common import load, fresh_module, evaluate
    df, ir = load(name)
    try:
        d = mutate(case, df)
    except Exception as e:
        return dict(case=case, ds=name, status="MUTATE-ERR " + repr(e))
    m = fresh_module(__import__('os').environ.get('WF_PATH') or None)
    try:
        r, tr, orig = evaluate(d, ir, m.step)
    except Exception as e:
        tb = [f"{fr.name}:{fr.lineno}" for fr in traceback.extract_tb(e.__traceback__)[-4:]]
        return dict(case=case, ds=name, status="EXC", err=f"{type(e).__name__}: {str(e)[:100]}", tb=tb)
    P = m._POLICY
    return dict(case=case, ds=name, status="ok", rows=len(d), laps=int(d["lap"].max()), r=r,
                pol=dict(total_laps=P.total_laps, first_lap=P.first_lap, row_mode=P.row_mode, n_row=P.n_row, n_limp=P.n_limp,
                         n_derate=P.n_derate, ref_err=round(P.ref_err, 3)))


if __name__ == "__main__":
    sel = sys.argv[1:]
    cases = [c for c in CASES if not sel or any(s == c for s in sel)] + [c for c in sel if c.startswith(('curblk_', 'curnoise_', 'curnansp_', 'socstart_'))]
    jobs = [(c, n) for c in cases for n in DS]
    res = []
    with Pool(4) as pool:
        for x in pool.imap_unordered(job, jobs, chunksize=1):
            res.append(x)
            if x["status"] != "ok":
                print(f"{x['case']:<26} {x['ds']:<17} {x['status']} {x.get('err','')} {x.get('tb','')}", flush=True)
                continue
            r = x["r"]
            print(f"{x['case']:<26} {x['ds']:<17} laps {x['laps']:3d} score {r['total']:6.2f} "
                  f"{'FAIL '+','.join(r['fails']) if r['fails'] else 'pass'} base {r['base_soc']:6.2f} soc {r['soc']:6.2f} minV {r['min_v']:5.1f} "
                  f"dt {r['dt']:+5.2f} ev {r['ev']:4d} f1 {r['f1']:.3f} ms {r['step_ms']:.3f} | {x['pol']}", flush=True)
    json.dump(res, open("wf_crash_data_out.json", "w"), default=str)
