"""Score a policy configuration on a fixed set of generated stints (16 processes)."""
import numpy as np, sys, time, json
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
def work(args):
    global _track
    seed, cfg, path = args
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    m = h.fresh(path=path, **cfg)
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=m.step))
    P = m._POLICY
    return (seed, sc.kind, r["total"], tuple(r["fails"]), r["dt"], r["soc"], r["base_soc"], r["min_v"], r["events"], P.n_derate)
def evaluate(cfg, seeds, path=None, pool=None, label=""):
    own = pool is None
    if own: pool = Pool(16)
    res = pool.map(work, [(s, cfg, path) for s in seeds], chunksize=2)
    if own: pool.close()
    out = {}
    for kind in ("single", "composite", "endgame", "ALL"):
        rr = [r for r in res if kind == "ALL" or r[1] == kind]
        if rr:
            out[kind] = (len(rr), float(np.mean([r[2] for r in rr])), float(np.mean([r[2] == 0 for r in rr])))
    print(f"{label:34s} " + " | ".join(f"{k} n{v[0]} {v[1]:.2f} fail {v[2]:.3f}" for k, v in out.items()))
    return res, out
if __name__ == "__main__":
    seeds = range(1000, 1000 + int(sys.argv[1]))
    with Pool(16) as pool:
        for label, cfg in (("guard@1.5", dict(price_override=1.5)), ("guard@0.8", dict(price_override=0.8)), ("guard@0.5", dict(price_override=0.5))):
            res, _ = evaluate(cfg, seeds, pool=pool, label=label)
            bad = [r for r in res if r[2] == 0]
            if bad: print("   fails:", [(r[0], r[3], round(r[7], 1), round(r[5], 1)) for r in bad][:12])
