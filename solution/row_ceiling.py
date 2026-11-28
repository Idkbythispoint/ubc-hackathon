"""How far is the adaptive row-mode price from hindsight?  For each stint: the adaptive policy, and the same policy
with the row price held constant at each grid value for the whole stint (research override); best constant per stint."""
import sys, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
import team_submission as ts
_track = None
GRID = list(ts.ROW_PRICES)
def work(args):
    global _track
    seed, kind = args
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, kind=kind, idx=seed)
    base = fs.baseline(sc, _track); out = []
    for p in [None] + GRID:
        m = h.fresh(**({} if p is None else {"row_price_override": p}))
        r = fs.score(sc, _track, fs.run(sc, _track, step_fn=m.step), base=base)
        out.append((r["total"], r["dt"], r["soc"] - r["base_soc"], r["min_v"], m._POLICY.n_row))
    return kind, base["norm_final_soc"], out
if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2])
    jobs = [(s, k) for s in range(s0, s0 + n) for k in ("endgame", "composite")]
    with Pool(16) as pool:
        res = pool.map(work, jobs, chunksize=1)
    for kind in ("endgame", "composite", "both"):
        R = [np.array(o) for k, b, o in res if (k == kind or kind == "both") and o[0][4] > 500]   # stints that used row mode
        if not R: continue
        T = np.array([r[:, 0] for r in R]); ad = T[:, 0]; cons = T[:, 1:]
        best = cons.max(1); j = cons.mean(0).argmax()
        d = best - ad; d1 = cons[:, j] - ad
        print("%-9s row-mode stints %3d | adaptive %.2f | best constant per stint %.2f (diff %+.3f +- %.3f) | best single constant %.2f at price %.2f (diff %+.3f +- %.3f) | adaptive beats every constant on %d stints" % (
            kind, len(R), ad.mean(), best.mean(), d.mean(), d.std() / np.sqrt(len(d)), cons[:, j].mean(), GRID[j], d1.mean(), d1.std() / np.sqrt(len(d1)), (d < 0).sum()))
        print("          mean by constant price: " + " ".join("%.2f:%.2f" % (g, x) for g, x in zip(GRID, cons.mean(0))))
        print("          fails among constant-price runs: %d ; where adaptive loses most: %s" % ((cons == 0).sum(), np.round(np.sort(d)[-5:], 2)))
