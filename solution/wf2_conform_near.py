"""wf2_conform_near.py: the near-cutoff offset stints of wf2_conform_feasoff (454064, 454423, 453354) through the REAL test.py
(CSV, hidden entry, stint_phase as final_check writes it), ours and the row-0 variant; then the same stints with bus-current noise
SD 4 A (review_check's noisy suite level, 5 noise seeds each) in fastsim, to see whether the 0.3 V margin survives noise."""
import os, sys, shutil, dataclasses, numpy as np, pandas as pd
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
import wf2_conform_feasoff as fo
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = "/tmp/wf2_conform_near"
SEEDS = [454064, 454423, 453354]
VAR = os.path.join(HERE, "wf2_conform_variant.py")
def real(seed):
    off = fs.official(); off.plot_scenario_comparison = lambda *a, **k: ""
    fo._track = fs.load_track(); s, e_end, f = fo.make(seed, "off")
    tdf = off.load_clean_csv(os.path.join(fs.DATA, "track.csv"))
    d = pd.DataFrame({c: s.a[c] for c in fs.Scenario.COLS}); d.insert(0, "time_s", np.arange(s.n) * 0.1)
    d["stint_phase"] = np.where(s.phase_ir > 1.1, "PHASE4_NOISY_HIGH_IR", "PHASE1_BASE")
    folder = os.path.join(TMP, str(seed)); os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "BC_Hacks_hidden_judging_stress_test.csv"); d.to_csv(path, index=False); odf = off.load_clean_csv(path)
    out = ["%d e_end %.2f f %.3f row0 throttle %.1f" % (seed, e_end, f, d.throttle_pct.iloc[0])]
    for name, p in (("never", None), ("ours", os.path.join(HERE, "team_submission.py")), ("row0", VAR)):
        step = (lambda t, k: {"lift_cue": 0}) if p is None else off.load_team_strategy(p)
        r = dataclasses.asdict(off.evaluate_scenario("hidden_stress_22lap", odf, tdf, step, ir_scale=1.25, plots_dir=folder)[0])
        out.append("   REAL %-5s %s | soc %.2f->%.2f minV %.2f score %.2f %s" % (name, r["failure_reason"], r["orig_final_soc_pct"], r["final_soc_pct"], r["min_voltage_v"], r["score_total"], r["score_breakdown"]))
    shutil.rmtree(folder, ignore_errors=True)
    return "\n".join(out)
def noisy(args):
    seed, k, name = args
    fo._track = fs.load_track(); s, e_end, f = fo.make(seed, "off")
    cur = np.asarray(s.a["bus_current_a"]) + np.random.default_rng(seed * 10 + k).normal(0, 4.0, s.n)
    s.a["bus_current_a"] = cur; s.cur = cur.tolist()
    m = h.fresh(path=None if name == "ours" else VAR)
    r = fs.score(s, fo._track, fs.run(s, fo._track, step_fn=m.step))
    return seed, k, name, r["total"], ",".join(r["fails"]) or "PASS", r["min_v"]
if __name__ == "__main__":
    with Pool(12) as pool:
        for t in pool.map(real, SEEDS): print(t, flush=True)
        res = pool.map(noisy, [(s, k, n) for s in SEEDS for k in range(5) for n in ("ours", "row0")])
    for s in SEEDS:
        for n in ("ours", "row0"):
            q = [r for r in res if r[0] == s and r[2] == n]
            print("noise SD 4 A %d %-5s: fails %d/5, min V %s, totals %s" % (s, n, sum(1 for r in q if r[4] != "PASS"), " ".join("%.2f" % r[5] for r in q), " ".join("%.2f" % r[3] for r in q)))
