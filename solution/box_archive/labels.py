"""Hindsight labels: for each generated stint, the fixed (price, n_extra) that scores best
with the real policy in the loop.  Also records the guard-only policy for comparison."""
import numpy as np, pickle, sys, time
from multiprocessing import Pool
import fastsim as fs, gen, harness as h

PRICES = [0.2, 0.3, 0.4, 0.5, 0.65, 0.8, 1.0, 1.25, 1.5, 2.0, 3.0]
EXTRAS = [0, 3, 7]
_track = None

def work(seed):
    global _track
    if _track is None: _track = fs.load_track()
    rng = np.random.default_rng(seed)
    sc = gen.random_scenario(rng, _track, idx=seed)
    base = fs.baseline(sc, _track)
    grid = {}
    for ne in EXTRAS:
        for pr in PRICES:
            r = h.run(sc, _track, price_override=pr, n_extra=ne, guard=False)
            grid[(pr, ne)] = (r["total"], r["dt"], r["soc"], r["min_v"], r["events"], tuple(r["fails"]))
    (bp, bn) = max(grid, key=lambda k: grid[k][0])
    # features along two rollouts: the best fixed plan, and the guard-only policy
    rb = h.run(sc, _track, price_override=bp, n_extra=bn, guard=False, log_features=True)
    rg = h.run(sc, _track, price_override=1.5, guard=True, log_features=True)
    return {"seed": seed, "kind": sc.kind, "plan": sc.plan, "scale": sc.power_scale,
            "B": base["norm_final_soc"], "base_minv": base["min_v"], "grid": grid, "best": (bp, bn),
            "best_score": grid[(bp, bn)][0], "feat_best": rb["policy"].feat_log,
            "feat_guard": rg["policy"].feat_log, "guard_score": rg["total"], "guard_fails": rg["fails"],
            "guard_log": rg["policy"].log}

if __name__ == "__main__":
    n = int(sys.argv[1]); start = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    out = sys.argv[3] if len(sys.argv) > 3 else "labels.pkl"
    t0 = time.time()
    with Pool(24) as pool:
        res = pool.map(work, range(start, start + n), chunksize=2)
    pickle.dump(res, open(out, "wb"))
    print(f"{n} scenarios in {time.time()-t0:.0f}s -> {out}")
    for kind in ("single", "composite", "endgame"):
        rr = [r for r in res if r["kind"] == kind]
        if not rr: continue
        b = np.array([r["best_score"] for r in rr]); g = np.array([r["guard_score"] for r in rr])
        print(f"{kind:9s} n {len(rr):3d} B med {np.median([r['B'] for r in rr]):6.1f} | hindsight-best mean {b.mean():.2f} (zero-score {np.mean(b==0):.2f}) | guard-only@1.5 mean {g.mean():.2f} (gate fails {np.mean(g==0):.2f})")
    b = np.array([r["best_score"] for r in res]); g = np.array([r["guard_score"] for r in res])
    print("ALL hindsight %.2f guard-only %.2f" % (b.mean(), g.mean()))
    from collections import Counter
    print("best (price, n_extra) counts:", sorted(Counter(r["best"] for r in res).items()))
