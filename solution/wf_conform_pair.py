"""wf_conform_pair.py <n> <seed0>: paired comparison team_submission.py vs wf_conform_variant.py (row-0 cue when throttle > 5)
on generated stints (normal gen mix), Pool 8; then the HID-stitched stand-ins A/C/E and the offset variant V3 of seed 320100
through the REAL evaluate_scenario for both files."""
import os, sys, glob, dataclasses, numpy as np, pandas as pd
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
HERE = os.path.dirname(os.path.abspath(__file__)); VAR = os.path.join(HERE, "wf_conform_variant.py")
def work(seed):
    track = fs.load_track(); sc = gen.random_scenario(np.random.default_rng(seed), track, idx=seed)
    out = [seed, sc.kind]
    for p in (None, VAR):
        r = fs.score(sc, track, fs.run(sc, track, step_fn=h.fresh(path=p).step)); out += [r["total"], len(r["fails"]), r["min_v"], r["soc"]]
    return out
if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2])
    with Pool(8) as pool:
        res = pool.map(work, range(s0, s0 + n), chunksize=2)
    d = np.array([r[6] - r[2] for r in res])
    print("generated n %d seeds %d-%d: base %.3f variant %.3f diff %+.4f paired SE %.4f | gate fails %d / %d | lowest V %.1f / %.1f | lowest SoC %.2f / %.2f | stints changed %d" % (
        n, s0, s0 + n - 1, np.mean([r[2] for r in res]), np.mean([r[6] for r in res]), d.mean(), d.std(ddof=1) / np.sqrt(n),
        sum(r[3] for r in res), sum(r[7] for r in res), min(r[4] for r in res), min(r[8] for r in res), min(r[5] for r in res), min(r[9] for r in res),
        int(np.sum(np.abs(d) > 1e-9))), flush=True)
    off = fs.official(); off.plot_scenario_comparison = lambda *a, **k: ""
    track = fs.load_track(); tdf = off.load_clean_csv(os.path.join(fs.DATA, "track.csv"))
    Hd = {k: off.load_clean_csv(glob.glob(os.path.join(fs.ROOT, "Data for HID opperation", "hid_test_%d*" % k))[0]) for k in (1, 2, 3)}
    def phase(L):
        return "PHASE1_BASE" if L <= 5 else "PHASE2_RACE" if L <= 9 else "PHASE3_RACE" if L <= 14 else "PHASE4_NOISY_HIGH_IR" if L <= 20 else "PHASE5_LOW_SOC_ENDGAME"
    def hidstint(soc0, ce0, target_end=None):   # same construction as wf_conform_hidstint.py
        parts = []; t0 = 0.0
        for L in range(1, 23):
            d = (Hd[1] if L <= 9 else Hd[3] if L <= 20 else Hd[2]).copy(); n_ = len(d)
            d["time_s"] = t0 + np.arange(n_) * 0.1; t0 = d["time_s"].iloc[-1] + 0.1
            d["lap"] = L; d["total_distance_m"] = (L - 1) * 993.85 + d["lap_distance_m"]
            d["dE"] = np.r_[0.0, np.diff(d["cum_energy_kwh"].values)]; d["stint_phase"] = phase(L); parts.append(d)
        df = pd.concat(parts, ignore_index=True); dE = df["dE"].values
        if target_end is not None: dE = dE * ((soc0 - target_end) / 100 * 5.04) / dE.sum()
        df["cum_energy_kwh"] = ce0 + np.cumsum(dE); df["soc_pct"] = soc0 - (df["cum_energy_kwh"] - ce0) / 5.04 * 100
        return df.drop(columns=["dE"])
    def offv3(seed, kind):     # same construction as V3 in wf_conform_offset.py
        sc = gen.random_scenario(np.random.default_rng(seed), track, kind=kind, idx=seed)
        df = pd.DataFrame({c: np.asarray(sc.a[c], dtype=float) for c in fs.Scenario.COLS}); df.insert(0, "time_s", np.arange(len(df)) * 0.1)
        f = 3.83 / float(np.sum(sc.dE)); df["bus_current_a"] *= f; df["dc_power_kw"] *= f
        df["cum_energy_kwh"] = np.cumsum(np.asarray(sc.dE) * f) + 1.113; df["soc_pct"] = 77.917 - (df["cum_energy_kwh"] - df["cum_energy_kwh"].iloc[0]) / 5.04 * 100.0
        ir = sc.phase_ir > 1.1
        df["stint_phase"] = np.where(ir & (df["lap"].values >= 18), "PHASE5_LOW_SOC_ENDGAME", np.where(ir, "PHASE4_NOISY_HIGH_IR", "PHASE1_BASE"))
        return df
    for tag, df in (("HID-A", hidstint(77.917, 1.113)), ("HID-C", hidstint(77.917, 1.113, 2.02)), ("HID-E", hidstint(100.0, 0.0, 2.02)),
                    ("V3-320100", offv3(320100, "single")), ("V3-320103", offv3(320103, "endgame"))):
        line = []
        for lab, p in (("base", os.path.join(HERE, "team_submission.py")), ("variant", VAR)):
            r = dataclasses.asdict(off.evaluate_scenario("hidden_stress_22lap", df, tdf, off.load_team_strategy(p), ir_scale=1.25, plots_dir=".")[0])
            line.append("%s %s %.2f (soc %.2f->%.2f minV %.1f %s)" % (lab, r["failure_reason"], r["score_total"], r["orig_final_soc_pct"], r["final_soc_pct"], r["min_voltage_v"], r["score_breakdown"]))
        print("REAL %-10s | %s" % (tag, " | ".join(line)), flush=True)
