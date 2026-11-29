"""wf_verify_mode1_regret.py <n> <seed0> '<json name->cfg>': regret2.work with Pool(8); paired diffs, per-kind diffs, differing seeds."""
import sys, json, numpy as np
from multiprocessing import Pool
from regret2 import work
if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); V = json.loads(sys.argv[3])
    with Pool(8) as pool:
        res = pool.map(work, [(s, k, c) for s in range(s0, s0 + n) for k, c in V.items()], chunksize=1)
    per = {}; kind = {}; info = {}
    for seed, name, k, tot, b, fail, dt, mv, soc in res:
        per.setdefault(name, {})[seed] = tot; kind[seed] = k; info[(name, seed)] = (fail, mv, soc, b)
    names = list(V)
    for name in names:
        vals = [per[name][s] for s in per[name]]
        print("%-8s mean %.3f fails %d minV %.1f minSoC %.2f" % (name, np.mean(vals), sum(info[(name, s)][0] for s in per[name]),
              min(info[(name, s)][1] for s in per[name]), min(info[(name, s)][2] for s in per[name])), flush=True)
    b0 = per[names[0]]
    for name in names[1:]:
        d = np.array([per[name][s] - b0[s] for s in sorted(b0)])
        nz = int((np.abs(d) > 0.01).sum())
        print("%-8s minus %s: %+.3f +- %.3f (paired SE), %d differ, worst %+.2f best %+.2f" % (name, names[0], d.mean(), d.std(ddof=1) / len(d) ** 0.5, nz, d.min(), d.max()))
        for kk in ("single", "composite", "endgame"):
            dk = np.array([per[name][s] - b0[s] for s in sorted(b0) if kind[s] == kk])
            if len(dk) > 1: print("     %-9s n%3d %+.3f +- %.3f" % (kk, len(dk), dk.mean(), dk.std(ddof=1) / len(dk) ** 0.5))
        print("     differing:", [(s, kind[s], round(per[name][s] - b0[s], 2), round(info[(names[0], s)][3], 1)) for s in sorted(b0) if abs(per[name][s] - b0[s]) > 0.01], flush=True)
