"""wf_pulse_regret.py <stratum: hi|mid|all|N:seed0> '<json {name: cfg}>' : paired comparison on chosen seeds (Pool 8).
hi = scanned seeds 340000-340599 with never-cue finish > 27 %, mid = 23-27 %, N:seed0 = contiguous block."""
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
    return seed, name, r["total"], bool(r["fails"]), r["dt"], r["min_v"], r["soc"], r["f1"], r["events"], r["base_soc"]
if __name__ == "__main__":
    st = sys.argv[1]; V = json.loads(sys.argv[2])
    if ":" in st:
        a, b = st.split(":"); seeds = list(range(int(b), int(b) + int(a)))
    else:
        res = json.load(open("wf_pulse_scan_340000_600.json"))
        seeds = [r[0] for r in res if (r[2] > 27 if st == "hi" else 23 <= r[2] <= 27 if st == "mid" else True)]
    with Pool(8) as pool:
        res = pool.map(work, [(s, k, c) for s in seeds for k, c in V.items()], chunksize=2)
    per = {}
    for seed, name, *rest in res:
        per.setdefault(name, {})[seed] = rest
    names = list(V)
    for nm in names:
        R = np.array([per[nm][s] for s in seeds], dtype=float)
        print("%-12s n %d mean %.3f | f1 %.3f | fails %d | dt mean %.2f max %.2f n>3.0 %d | minV %.1f minSoC %.2f | ev max %d" % (
            nm, len(seeds), R[:, 0].mean(), R[:, 5].mean(), int(R[:, 1].sum()), R[:, 2].mean(), R[:, 2].max(), int((R[:, 2] > 3.0).sum()),
            R[:, 3].min(), R[:, 4].min(), int(R[:, 6].max())), flush=True)
    b0 = per[names[0]]
    for nm in names[1:]:
        d = np.array([per[nm][s][0] - b0[s][0] for s in seeds])
        print("%-12s minus %s: %+.3f +- %.3f (paired SE), %d differ, worst %+.2f best %+.2f" % (nm, names[0], d.mean(), d.std(ddof=1) / len(d) ** 0.5, int((np.abs(d) > 0.005).sum()), d.min(), d.max()), flush=True)
