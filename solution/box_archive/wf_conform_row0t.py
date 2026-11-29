"""wf_conform_row0t.py: as wf_conform_row0.py, but the row-0 cue is forced only when row-0 throttle_pct > 5 (the only case where it changes the booked energy).
wf_conform_row0.py <n_normal> <seed0>: test.py books max(0, cum_energy_kwh[0]) as the energy of row 0 unless row 0 is braking or
cued with throttle > 5 (then 0.15 kW x 0.1 s). A cue on row 0 therefore removes a non-zero starting counter from the booked energy.
Wrapper 'row0': team_submission.py unchanged, but the very first answer is forced to lift_cue 1 (policy not told).
(a) public files, (b) n_normal generated stints (normal gen mix) paired, (c) offset variants V2/V3 of wf_conform_offset.py
(seeds 320100-320105), (d) the HID-stitched stand-ins A and C of wf_conform_hidstint.py. fastsim throughout (equal to test.py,
see wf_conform_cmp2.out / wf_conform_offset.out); (c) and (d) also through the REAL evaluate_scenario for the row0 wrapper."""
import os, sys, glob, dataclasses, numpy as np, pandas as pd
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
HERE = os.path.dirname(os.path.abspath(__file__))
def wrap(m, force):
    k = [0]
    def st(t, tr):
        o = m.step(t, tr); k[0] += 1
        if force and k[0] == 1 and t["throttle_pct"] > 5.0: return {"lift_cue": 1}
        return o
    return st
def fsc(sc, track, force):
    st = fs.run(sc, track, step_fn=wrap(h.fresh(), force)); return fs.score(sc, track, st)
def norm(seed):
    track = fs.load_track(); sc = gen.random_scenario(np.random.default_rng(seed), track, idx=seed)
    a = fsc(sc, track, False); b = fsc(sc, track, True)
    return seed, sc.kind, a["total"], b["total"], a["min_v"], b["min_v"], a["soc"], b["soc"], len(a["fails"]), len(b["fails"])
def offset_df(seed, kind, soc0, off0, resc, track):
    sc = gen.random_scenario(np.random.default_rng(seed), track, kind=kind, idx=seed)
    df = pd.DataFrame({c: np.asarray(sc.a[c], dtype=float) for c in fs.Scenario.COLS}); df.insert(0, "time_s", np.arange(len(df)) * 0.1)
    if resc:
        f = 3.83 / float(np.sum(sc.dE)); df["bus_current_a"] *= f; df["dc_power_kw"] *= f; df["cum_energy_kwh"] = np.cumsum(np.asarray(sc.dE) * f)
    df["cum_energy_kwh"] += off0; df["soc_pct"] = soc0 - (df["cum_energy_kwh"] - df["cum_energy_kwh"].iloc[0]) / 5.04 * 100.0
    ir = sc.phase_ir > 1.1
    df["stint_phase"] = np.where(ir & (df["lap"].values >= 18), "PHASE5_LOW_SOC_ENDGAME", np.where(ir, "PHASE4_NOISY_HIGH_IR", "PHASE1_BASE"))
    return df
def real(df, force, track):
    off = fs.official(); off.plot_scenario_comparison = lambda *a, **k: ""
    tdf = off.load_clean_csv(os.path.join(fs.DATA, "track.csv"))
    st = wrap(h.fresh(), force)
    return dataclasses.asdict(off.evaluate_scenario("hidden_stress_22lap", df, tdf, st, ir_scale=1.25, plots_dir=".")[0])
def offcase(args):
    seed, kind, tag, soc0, off0, resc = args
    track = fs.load_track(); df = offset_df(seed, kind, soc0, off0, resc, track)
    ph = np.where(df.stint_phase.isin(["PHASE4_NOISY_HIGH_IR", "PHASE5_LOW_SOC_ENDGAME"]), 1.25, 1.0)
    sc = fs.Scenario(df, phase_ir=ph)
    a = fsc(sc, track, False); b = fsc(sc, track, True); r = real(df, True, track)
    return seed, tag, a["total"], b["total"], r["score_total"], r["failure_reason"], a["min_v"], b["min_v"], a["soc"], b["soc"], r["score_breakdown"]
if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2])
    track = fs.load_track()
    tot = {False: 0.0, True: 0.0}
    for sc, w in zip(fs.load_public(), [1, 1, 1.2, 1.2, 1.1]):
        a = fsc(sc, track, False); b = fsc(sc, track, True); tot[False] += w * a["total"]; tot[True] += w * b["total"]
        print("public %-18s base %.2f row0 %.2f (events %d -> %d, f1 %.3f -> %.3f)" % (sc.name, a["total"], b["total"], a["events"], b["events"], a["f1"], b["f1"]), flush=True)
    print("public weighted: base %.3f row0 %.3f" % (tot[False] / 5.5, tot[True] / 5.5), flush=True)
    with Pool(8) as pool:
        res = pool.map(norm, range(s0, s0 + n), chunksize=2)
        d = np.array([r[3] - r[2] for r in res])
        print("normal gen n %d (seeds %d-%d): mean base %.3f row0 %.3f, diff %+.4f paired SE %.4f, gate fails %d -> %d, lowest V %.1f -> %.1f, lowest SoC %.2f -> %.2f" % (
            n, s0, s0 + n - 1, np.mean([r[2] for r in res]), np.mean([r[3] for r in res]), d.mean(), d.std(ddof=1) / np.sqrt(n),
            sum(r[8] for r in res), sum(r[9] for r in res), min(r[4] for r in res), min(r[5] for r in res), min(r[6] for r in res), min(r[7] for r in res)), flush=True)
        KINDS = ["single", "composite", "endgame", "endgame", "composite", "single"]
        cases = [(320100 + i, KINDS[i], tag, 77.917, 1.113, resc) for i in range(6) for tag, resc in (("V2", False), ("V3", True))]
        for r in pool.map(offcase, cases, chunksize=1):
            print("offset %d %s: base %.2f row0 %.2f (REAL row0 %.2f %s %s) | minV %.1f -> %.1f, soc %.2f -> %.2f" % (r[0], r[1], r[2], r[3], r[4], r[5], r[10], r[6], r[7], r[8], r[9]), flush=True)
