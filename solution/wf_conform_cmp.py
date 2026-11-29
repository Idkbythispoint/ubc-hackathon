"""wf_conform_cmp.py <seed0> : fastsim vs the real test.py logic on generated stints written to CSV like final_check.py.
For each stint: never-cue and team_submission.py, every score component from both, and the max abs difference.
The real path: CSV -> test.load_clean_csv -> test.evaluate_scenario (ir_scale 1.25, the hidden entry; plotting stubbed out)
with a step from test.load_team_strategy. Plot generation does not affect any number."""
import os, sys, shutil, json, numpy as np, pandas as pd
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
TMP = os.path.join(HERE, "wf_conform_tmp")
CASES = [("single", None), ("single", None), ("composite", None), ("composite", None), ("endgame", None), ("endgame", None),
         ("endgame", "extreme"), ("composite", "noise")]
def build(seed, kind, mod, track):
    if mod == "extreme": gen.ENDGAME_RANGE = (5.30, 5.60)
    else: gen.ENDGAME_RANGE = (5.05, 5.30)
    sc = gen.random_scenario(np.random.default_rng(seed), track, kind=kind, idx=seed)
    if mod == "noise":
        nrng = np.random.default_rng(seed + 7)
        sc.a["bus_current_a"] = np.asarray(sc.cur) + nrng.normal(0, 4.0, sc.n); sc._prep_cur = True
        sc.cur = sc.a["bus_current_a"].tolist()
    return sc
def parts(st, base, logged):
    dt = st["norm_time_s"] - base["norm_time_s"]
    pace = 45.0 * float(np.clip(1.0 - max(0.0, dt - 3.0) / 30.0, 0, 1))
    b = base["norm_final_soc"]; m = st["norm_final_soc"]
    eff = max(max(0.0, m - b), m if b >= 25.0 else 0.0); en = 25.0 * float(np.clip(min(25.0, eff) / 25.0, 0, 1))
    ch = 8.0 * float(np.clip(1.0 - st["chatter_events"] / max(25.0, logged * 8.0), 0, 1)); f1 = 7.0 * st["spatial_f1"]
    return dict(time=st["norm_time_s"], soc=m, minv=st["min_v"], maxp=st["max_p_kw"], events=st["chatter_events"], f1raw=st["spatial_f1"],
                pace=pace, energy=en, chatter=ch, f1=f1)
def work(args):
    k, seed = args
    kind, mod = CASES[k]
    off = fs.official(); off.plot_scenario_comparison = lambda *a, **kw: ""
    track = fs.load_track()
    sc = build(seed, kind, mod, track)
    folder = os.path.join(TMP, str(seed)); os.makedirs(folder, exist_ok=True)
    df = pd.DataFrame({c: sc.a[c] for c in fs.Scenario.COLS}); df.insert(0, "time_s", np.arange(len(df)) * 0.1)
    df["stint_phase"] = np.where(sc.phase_ir > 1.1, "PHASE4_NOISY_HIGH_IR", "PHASE1_BASE")
    path = os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv"); df.to_csv(path, index=False)
    tdf = off.load_clean_csv(os.path.join(fs.DATA, "track.csv")); odf = off.load_clean_csv(path)
    # fastsim on the in-memory scenario (what every validation script uses) and on the CSV re-read
    fsc = fs.load_scenario(os.path.basename(path), data_dir=folder)
    out = {"seed": seed, "kind": sc.kind + ("/" + mod if mod else ""), "rows": sc.n, "rows_csv": len(odf)}
    fbase = fs.baseline(sc, track)
    for pol in ("never", "ours"):
        # real
        step = (lambda t, k_: {"lift_cue": 0}) if pol == "never" else off.load_team_strategy(os.path.join(HERE, "team_submission.py"))
        res, _ = off.evaluate_scenario("hidden_stress_22lap", odf, tdf, step, ir_scale=1.25, plots_dir=folder)
        o_tr, o_st = off.simulate_trace(odf, tdf, lambda t, k_: {"lift_cue": 0}, ir_scale=1.25)
        step2 = (lambda t, k_: {"lift_cue": 0}) if pol == "never" else off.load_team_strategy(os.path.join(HERE, "team_submission.py"))
        m_tr, m_st = off.simulate_trace(odf, tdf, step2, ir_scale=1.25)
        real = parts(m_st, o_st, m_st["logged_laps"]); real["total"] = res.score_total; real["gate"] = res.failure_reason
        real["bd"] = res.score_breakdown
        # fast (in-memory generated scenario)
        if pol == "never": st = fs.run(sc, track, cues=[0] * sc.n)
        else: st = fs.run(sc, track, step_fn=h.fresh().step)
        fr = fs.score(sc, track, st, base=fbase)
        fast = parts(st, fbase, st["logged_laps"]); fast["total"] = fr["total"]; fast["gate"] = ",".join(fr["fails"]) or "PASS"
        # fast on CSV re-read
        st2 = fs.run(fsc, track, cues=[0] * fsc.n) if pol == "never" else fs.run(fsc, track, step_fn=h.fresh().step)
        fr2 = fs.score(fsc, track, st2)
        out[pol] = {"real": real, "fast": fast, "fast_csv_total": fr2["total"],
                    "cue_rows_equal": None if pol == "never" else int(np.sum(m_tr["lift_cue"].values != np.asarray(st.get("rec", {}).get("cue", m_tr["lift_cue"].values))))}
    shutil.rmtree(folder, ignore_errors=True)
    return out
if __name__ == "__main__":
    s0 = int(sys.argv[1])
    with Pool(8) as pool:
        res = pool.map(work, [(k, s0 + k) for k in range(len(CASES))], chunksize=1)
    keys = ["time", "soc", "minv", "maxp", "events", "f1raw", "pace", "energy", "chatter", "f1", "total"]
    worst = {k: 0.0 for k in keys}
    for r in res:
        print("seed %d %-18s rows %d (csv %d)" % (r["seed"], r["kind"], r["rows"], r["rows_csv"]))
        for pol in ("never", "ours"):
            R, F = r[pol]["real"], r[pol]["fast"]
            d = {k: abs(R[k] - F[k]) for k in keys}
            for k in keys: worst[k] = max(worst[k], d[k])
            print("   %-5s real : %s | gate %s | official breakdown %s" % (pol, " ".join("%s %.4f" % (k, R[k]) for k in keys), R["gate"], R["bd"]))
            print("   %-5s fast : %s | gate %s | fast-from-CSV total %.4f" % (pol, " ".join("%s %.4f" % (k, F[k]) for k in keys), F["gate"], r[pol]["fast_csv_total"]))
    print("MAX ABS DIFF real vs fast over all stints and both policies:", json.dumps({k: float("%.3g" % v) for k, v in worst.items()}))
