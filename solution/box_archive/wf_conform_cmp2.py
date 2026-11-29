"""wf_conform_cmp2.py <seed0>: fastsim vs the REAL test.py on generated stints written to CSV exactly as final_check.py /
official_suite.py do (time_s, the 12 columns, stint_phase PHASE4_NOISY_HIGH_IR where gen's IR multiplier > 1.1).
Real path: CSV -> test.load_clean_csv -> test.evaluate_scenario('hidden_stress_22lap', ir_scale=1.25), strategy loaded by
test.load_team_strategy; plot_scenario_comparison is replaced by a function that captures both traces and stats
(it only draws, so no number changes). Compared per stint and policy: every stat, every score component, the scorer's
rounded breakdown, the per-row cue sequence and the per-row SoC / voltage / time traces."""
import os, sys, shutil, json, numpy as np, pandas as pd
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
HERE = os.path.dirname(os.path.abspath(__file__))
TMP = os.path.join(HERE, "wf_conform_tmp")
CASES = [("single", None), ("single", None), ("composite", None), ("composite", None), ("endgame", None), ("endgame", None),
         ("endgame", "extreme"), ("composite", "noise")]
def build(seed, kind, mod, track):
    gen.ENDGAME_RANGE = (5.30, 5.60) if mod == "extreme" else (5.05, 5.30)
    sc = gen.random_scenario(np.random.default_rng(seed), track, kind=kind, idx=seed)
    gen.ENDGAME_RANGE = (5.05, 5.30)
    if mod == "noise":   # like review_check's noisy suite: current SD 4 A
        nrng = np.random.default_rng(seed + 7)
        sc.a["bus_current_a"] = np.asarray(sc.a["bus_current_a"]) + nrng.normal(0, 4.0, sc.n)
        sc.cur = sc.a["bus_current_a"].tolist()
    return sc
def parts(st, base):
    dt = st["norm_time_s"] - base["norm_time_s"]
    pace = 45.0 * float(np.clip(1.0 - max(0.0, dt - 3.0) / 30.0, 0, 1))
    b = base["norm_final_soc"]; m = st["norm_final_soc"]
    eff = max(max(0.0, m - b), m if b >= 25.0 else 0.0); en = 25.0 * float(np.clip(min(25.0, eff) / 25.0, 0, 1))
    ch = 8.0 * float(np.clip(1.0 - st["chatter_events"] / max(25.0, st["logged_laps"] * 8.0), 0, 1)); f1 = 7.0 * st["spatial_f1"]
    return dict(time=st["norm_time_s"], soc=m, minv=st["min_v"], maxp=st["max_p_kw"], events=st["chatter_events"], f1raw=st["spatial_f1"],
                pace=pace, energy=en, chatter=ch, f1=f1)
def work(args):
    k, seed = args
    kind, mod = CASES[k]
    off = fs.official(); cap = {}
    def grab(name, ot, mt, os_, ms, pdir):
        cap.update(ot=ot, mt=mt, os=os_, ms=ms); return ""
    off.plot_scenario_comparison = grab
    track = fs.load_track()
    sc = build(seed, kind, mod, track)
    folder = os.path.join(TMP, "c%d" % seed); os.makedirs(folder, exist_ok=True)
    df = pd.DataFrame({c: sc.a[c] for c in fs.Scenario.COLS}); df.insert(0, "time_s", np.arange(len(df)) * 0.1)
    df["stint_phase"] = np.where(sc.phase_ir > 1.1, "PHASE4_NOISY_HIGH_IR", "PHASE1_BASE")
    path = os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv"); df.to_csv(path, index=False)
    tdf = off.load_clean_csv(os.path.join(fs.DATA, "track.csv")); odf = off.load_clean_csv(path)
    out = {"seed": seed, "kind": sc.kind + ("/" + mod if mod else ""), "rows": sc.n, "rows_csv": len(odf),
           "ir125_rows": int((sc.phase_ir > 1.1).sum())}
    fbase = fs.run(sc, track, cues=[0] * sc.n, record=True)
    for pol in ("never", "ours"):
        step = (lambda t, k_: {"lift_cue": 0}) if pol == "never" else off.load_team_strategy(os.path.join(HERE, "team_submission.py"))
        res, _ = off.evaluate_scenario("hidden_stress_22lap", odf, tdf, step, ir_scale=1.25, plots_dir=folder)
        real = parts(cap["ms"], cap["os"]); real["total"] = res.score_total; real["gate"] = res.failure_reason
        if pol == "never": st = fbase
        else: st = fs.run(sc, track, step_fn=h.fresh().step, record=True)
        fr = fs.score(sc, track, st, base=fbase)
        fast = parts(st, fbase); fast["total"] = fr["total"]; fast["gate"] = ",".join(fr["fails"]) or "PASS"
        mt = cap["mt"]; rec = st["rec"]
        out[pol] = {"real": real, "fast": fast, "bd": res.score_breakdown,
                    "cue_mismatch_rows": int(np.sum(mt["lift_cue"].values != rec["cue"].astype(int))),
                    "max_abs_soc_trace": float(np.max(np.abs(mt["soc_pct"].values - rec["soc"]))),
                    "max_abs_volt_trace": float(np.max(np.abs(mt["bus_voltage_v"].values - rec["volt"]))),
                    "max_abs_time_trace": float(np.max(np.abs(mt["time_s"].values - rec["time"]))),
                    "base_trace_soc": float(np.max(np.abs(cap["ot"]["soc_pct"].values - fbase["rec"]["soc"])))}
    shutil.rmtree(folder, ignore_errors=True)
    return out
if __name__ == "__main__":
    s0 = int(sys.argv[1])
    with Pool(8) as pool:
        res = pool.map(work, [(k, s0 + k) for k in range(len(CASES))], chunksize=1)
    keys = ["time", "soc", "minv", "maxp", "events", "f1raw", "pace", "energy", "chatter", "f1", "total"]
    worst = {k: 0.0 for k in keys}; worst_tr = {}
    for r in res:
        print("seed %d %-18s rows %d (csv %d), rows at IR x1.25: %d" % (r["seed"], r["kind"], r["rows"], r["rows_csv"], r["ir125_rows"]))
        for pol in ("never", "ours"):
            R, F = r[pol]["real"], r[pol]["fast"]
            for k in keys: worst[k] = max(worst[k], abs(R[k] - F[k]))
            for k in ("cue_mismatch_rows", "max_abs_soc_trace", "max_abs_volt_trace", "max_abs_time_trace", "base_trace_soc"):
                worst_tr[k] = max(worst_tr.get(k, 0), r[pol][k])
            print("   %-5s real: %s | %s | %s" % (pol, " ".join("%s %.4f" % (k, R[k]) for k in keys), R["gate"], r[pol]["bd"]))
            print("   %-5s fast: %s | %s | cue mismatch rows %d, max|dSoC| %.2e max|dV| %.2e max|dt| %.2e" % (
                pol, " ".join("%s %.4f" % (k, F[k]) for k in keys), F["gate"], r[pol]["cue_mismatch_rows"],
                r[pol]["max_abs_soc_trace"], r[pol]["max_abs_volt_trace"], r[pol]["max_abs_time_trace"]))
    print("MAX ABS DIFF real vs fast (all stints, both policies):", json.dumps({k: float("%.3g" % v) for k, v in worst.items()}))
    print("MAX trace diffs:", json.dumps({k: float("%.3g" % v) for k, v in worst_tr.items()}))
