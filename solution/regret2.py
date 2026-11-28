"""regret2.py <n> <seed0> '<json dict name->cfg>': mean score by kind for each variant on generated stints."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
def work(args):
    global _track
    seed, name, cfg = args
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    m = h.fresh(**cfg)
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=m.step))
    return seed, name, sc.kind, r["total"], r["base_soc"], bool(r["fails"]), r["dt"], r["min_v"], r["soc"]
if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); V = json.loads(sys.argv[3])
    with Pool(16) as pool:
        res = pool.map(work, [(s, k, c) for s in range(s0, s0 + n) for k, c in V.items()], chunksize=2)
    by = {}
    for seed, name, kind, tot, b, fail, dt, mv, soc in res:
        by.setdefault(name, []).append((kind, tot, b, fail, dt, mv, soc))
    names = list(V)
    per = {}
    for seed, name, kind, tot, b, fail, dt, mv, soc in res:
        per.setdefault(name, {})[seed] = tot
    for name in names:
        rr = by[name]
        def mean(f): 
            x = [t for k, t, b, fl, dt, mv, soc in rr if f(k, b)]
            return (sum(x) / len(x), len(x)) if x else (0, 0)
        print("%-14s ALL %.2f | single %.2f composite %.2f endgame %.2f | base<23 %.2f (n%d) 23-27 %.2f (n%d) >27 %.2f (n%d) | fails %d minV %.1f minSoC %.2f mean dt %.2f" % (
            name, mean(lambda k, b: True)[0], mean(lambda k, b: k == "single")[0], mean(lambda k, b: k == "composite")[0], mean(lambda k, b: k == "endgame")[0],
            *mean(lambda k, b: b < 23), *mean(lambda k, b: 23 <= b <= 27), *mean(lambda k, b: b > 27),
            sum(r[3] for r in rr), min(r[5] for r in rr), min(r[6] for r in rr), sum(r[4] for r in rr) / len(rr)), flush=True)
    b0 = per[names[0]]
    for name in names[1:]:
        d = np.array([per[name][k] - b0[k] for k in b0])
        nz = int((np.abs(d) > 0.01).sum())
        print("%-14s minus %s: %+.3f +- %.3f (paired SE), %d stints differ, worst %+.1f best %+.1f" % (name, names[0], d.mean(), d.std(ddof=1) / len(d) ** 0.5, nz, d.min(), d.max()), flush=True)
