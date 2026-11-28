"""Training data for the brain.  For each generated stint, run the real policy (guard and
shield active) at each price of a grid; record the score and the brain inputs at every lap."""
import numpy as np, pickle, sys, time
from multiprocessing import Pool
import fastsim as fs, gen, harness as h

PRICES = [0.2, 0.25, 0.3, 0.4, 0.5, 0.65, 0.8, 1.0, 1.25, 1.5, 2.0, 3.0]
_track = None

def work(seed):
    global _track
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    base = fs.baseline(sc, _track)
    scores, feats = [], []
    for pr in PRICES:
        r = h.run(sc, _track, price_override=pr, guard=True, log_features=True)
        scores.append(r["total"]); feats.append(r["policy"].feat_log)
    return {"seed": seed, "kind": sc.kind, "B": base["norm_final_soc"], "scores": scores, "feats": feats}

if __name__ == "__main__":
    n = int(sys.argv[1]); start = int(sys.argv[2]); out = sys.argv[3]
    t0 = time.time()
    with Pool(16) as pool:
        res = pool.map(work, range(start, start + n), chunksize=2)
    pickle.dump(res, open(out, "wb"))
    S = np.array([r["scores"] for r in res])
    print(f"{n} stints in {time.time()-t0:.0f}s -> {out}")
    print("mean score per fixed price:", dict(zip(PRICES, np.round(S.mean(0), 2))))
    print("hindsight best mean: %.2f | best single fixed price: %.2f" % (S.max(1).mean(), S.mean(0).max()))
    for kind in ("single", "composite", "endgame"):
        m = np.array([r["kind"] == kind for r in res])
        if m.any(): print(f"  {kind:9s} n {m.sum():3d} hindsight {S[m].max(1).mean():.2f} | fixed: " + " ".join(f"{p}:{v:.1f}" for p, v in zip(PRICES, S[m].mean(0))))
