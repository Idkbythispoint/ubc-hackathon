"""Ceiling test: how many points does the voltage shield's caution cost?  The oracle shield knows the
exact power and resistance of the current row (not available to a real submission)."""
import sys, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
VARIANTS = [("policy", {}, False), ("oracle hold0", {"derate_hold": 0}, True), ("oracle hold4", {}, True),
            ("policy margin2", {"v_guard_margin": 2.0}, False), ("policy hold0", {"derate_hold": 0}, False)]
def work(seed):
    global _track
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, kind="endgame", idx=seed)
    base = fs.baseline(sc, _track); out = []
    for name, cfg, orc in VARIANTS:
        m = h.fresh(**cfg)
        if orc:
            def ofn(i, v, sc=sc):
                ref_v = sc.speed[i] / 3.6
                vn = 0.75 * v + 0.25 * ref_v
                catch = min(12.0, 295.0 * vn * max(0.0, ref_v - vn) / 0.1 / 1000.0)
                return min(75.0, max(0.0, sc.pwr[i]) + 0.15 * catch), sc.rint[i]
            m.CONFIG["oracle_fn"] = ofn
        r = fs.score(sc, _track, fs.run(sc, _track, step_fn=m.step), base=base)
        out.append((r["total"], r["pace"], r["energy"], r["chatter"], r["f1"], r["dt"], r["min_v"], m._POLICY.n_derate))
    return out
if __name__ == "__main__":
    n = int(sys.argv[1])
    with Pool(16) as pool:
        R = np.array(pool.map(work, range(80000, 80000 + n), chunksize=2))
    for j, (name, _, _) in enumerate(VARIANTS):
        a = R[:, j]
        print("%-15s total %.2f = pace %.2f + energy %.2f + chatter %.2f + f1 %.2f | dt %+.1f s | min V %.1f | derate ticks %.0f | fails %d" % (
            name, *a[:, :6].mean(0), a[:, 6].min(), a[:, 7].mean(), int((a[:, 0] == 0).sum())))
