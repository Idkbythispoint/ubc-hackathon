"""wf_pulse_regret2.py <scan json> <hi|mid|lo|all> <max n> '<json {name: cfg}>' : paired comparison (Pool 8) on one stratum of a
scan made by wf_pulse_scan.py (hi: never-cue finish > 27 %, mid: 23-27 %, lo: < 23 %); lo/all keep every k-th seed to stay under max n."""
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
    return seed, name, r["total"], bool(r["fails"]), r["dt"], r["min_v"], r["soc"], r["f1"], r["events"], r["pace"], r["chatter"], r["energy"]
if __name__ == "__main__":
    res = json.load(open(sys.argv[1])); st = sys.argv[2]; nmax = int(sys.argv[3]); V = json.loads(sys.argv[4])
    f = {"hi": lambda b: b > 27, "mid": lambda b: 23 <= b <= 27, "lo": lambda b: b < 23, "all": lambda b: True}[st]
    seeds = [r[0] for r in res if f(r[2])]
    if len(seeds) > nmax:
        k = int(np.ceil(len(seeds) / nmax)); seeds = seeds[::k]
    with Pool(8) as pool:
        out = pool.map(work, [(s, k, c) for s in seeds for k, c in V.items()], chunksize=2)
    per = {}
    for seed, name, *rest in out:
        per.setdefault(name, {})[seed] = rest
    names = list(V)
    print("stratum %s, n %d, seeds %d..%d" % (st, len(seeds), min(seeds), max(seeds)))
    for nm in names:
        R = np.array([per[nm][s] for s in seeds], dtype=float)
        print("%-10s mean %.3f | pace %.3f f1 %.3f chat %.3f en %.3f | fails %d | dt mean %.2f max %.2f n>3.0 %d | minV %.1f minSoC %.2f | ev max %d" % (
            nm, R[:, 0].mean(), R[:, 7].mean(), R[:, 5].mean(), R[:, 8].mean(), R[:, 9].mean(), int(R[:, 1].sum()), R[:, 2].mean(), R[:, 2].max(),
            int((R[:, 2] > 3.0).sum()), R[:, 3].min(), R[:, 4].min(), int(R[:, 6].max())), flush=True)
    b0 = per[names[0]]
    for nm in names[1:]:
        d = np.array([per[nm][s][0] - b0[s][0] for s in seeds])
        print("%-10s minus %s: %+.3f +- %.3f (paired SE), %d differ, worst %+.2f best %+.2f" % (nm, names[0], d.mean(), d.std(ddof=1) / len(d) ** 0.5, int((np.abs(d) > 0.005).sum()), d.min(), d.max()), "worst seeds", [(seeds[i], round(d[i], 2)) for i in np.argsort(d)[:3]], flush=True)
