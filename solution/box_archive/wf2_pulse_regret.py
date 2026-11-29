"""wf2_pulse_regret.py <scan json> <lo seed> <hi seed> <lo-stride> '<json {name: cfg}>' : paired comparison (Pool 24).
Seeds from the scan inside [lo seed, hi seed): every stint with never-cue finish >= 23 %, and every <lo-stride>-th stint
below 23 % (0 = none).  Stints are grouped by what the FIRST variant did: 'pulse' (row mode never used, n_row == 0) and
'row' (row mode used), and by never-cue finish (>27, 23-27, <23).  Per group: mean, parts, dt, gates, paired difference."""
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
    P = m._POLICY
    return (seed, name, r["total"], float(bool(r["fails"])), r["dt"], r["min_v"], r["soc"], r["f1"], r["events"], r["pace"],
            r["chatter"], r["energy"], float(P.n_row > 0), r["base_soc"])
if __name__ == "__main__":
    scan = json.load(open(sys.argv[1])); lo, hi, stride = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]); V = json.loads(sys.argv[5])
    rows = [r for r in scan if lo <= r[0] < hi]
    seeds = [r[0] for r in rows if r[2] >= 23]
    if stride > 0:
        seeds += [r[0] for r in rows if r[2] < 23][::stride]
    seeds.sort()
    with Pool(24) as pool:
        out = pool.map(work, [(s, k, c) for s in seeds for k, c in V.items()], chunksize=2)
    per = {}
    for seed, name, *rest in out:
        per.setdefault(name, {})[seed] = rest
    names = list(V)
    json.dump({nm: {str(s): per[nm][s] for s in seeds} for nm in names}, open("wf2_pulse_regret_%d_%d.json" % (lo, hi), "w"))
    b0 = per[names[0]]
    groups = [("ALL", lambda s: True),
              ("pulse (no row, by variant 0)", lambda s: b0[s][10] == 0),
              ("pulse & base>27", lambda s: b0[s][10] == 0 and b0[s][11] > 27),
              ("pulse & base 23-27", lambda s: b0[s][10] == 0 and 23 <= b0[s][11] <= 27),
              ("row used (by variant 0)", lambda s: b0[s][10] == 1),
              ("base>27 (any mode)", lambda s: b0[s][11] > 27),
              ("base<23", lambda s: b0[s][11] < 23)]
    print("seeds %d..%d, n %d" % (lo, hi, len(seeds)))
    for gname, f in groups:
        S = [s for s in seeds if f(s)]
        if not S: continue
        print("== %s: n %d" % (gname, len(S)))
        for nm in names:
            R = np.array([per[nm][s] for s in S], dtype=float)
            print("  %-12s mean %.3f | pace %.3f en %.3f chat %.3f f1 %.3f | fails %d | dt mean %.3f max %.2f n>3.0 %d | minV %.1f minSoC %.2f | ev mean %.2f max %d | row-used %d" % (
                nm, R[:, 0].mean(), R[:, 7].mean(), R[:, 9].mean(), R[:, 8].mean(), R[:, 5].mean(), int(R[:, 1].sum()), R[:, 2].mean(), R[:, 2].max(),
                int((R[:, 2] > 3.0).sum()), R[:, 3].min(), R[:, 4].min(), R[:, 6].mean(), int(R[:, 6].max()), int(R[:, 10].sum())), flush=True)
        for nm in names[1:]:
            d = np.array([per[nm][s][0] - b0[s][0] for s in S])
            se = d.std(ddof=1) / len(d) ** 0.5 if len(d) > 1 else 0.0
            print("  %-12s minus %s: %+.4f +- %.4f (paired SE, %.1f SE), %d differ, worst %+.2f best %+.2f" % (
                nm, names[0], d.mean(), se, d.mean() / se if se > 0 else 0.0, int((np.abs(d) > 0.005).sum()), d.min(), d.max()), flush=True)
