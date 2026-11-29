"""wf_row_gate.py '<json {name: cfg}>' <n_std> <n_extreme> <n_noise> <seed0>: gate check of review_check.py (same three
suites, same stint construction via review_check.work) with Pool(8), paired across variants, and per-variant
lowest voltage / lowest final SoC / failures."""
import sys, json, numpy as np
from multiprocessing import Pool
import review_check as rc

if __name__ == "__main__":
    V = json.loads(sys.argv[1]); sizes = {"std": int(sys.argv[2]), "extreme": int(sys.argv[3]), "noise": int(sys.argv[4])}
    s0 = int(sys.argv[5])
    jobs = [(s, cfg, suite, name) for suite, n in sizes.items() for s in range(s0, s0 + n) for name, cfg in V.items()]
    with Pool(8) as pool:
        res = pool.map(rc.work, [(s, c, su) for s, c, su, _ in jobs], chunksize=2)
    per = {}
    for (s, c, su, name), r in zip(jobs, res):
        per.setdefault((name, su), {})[s] = r
    names = list(V)
    for su, n in sizes.items():
        if not n: continue
        for name in names:
            rr = list(per[(name, su)].values())
            fails = [r for r in rr if r[3]]
            print("%-8s %-10s n %4d mean %.3f | fails %d | min final SoC %.2f | min V %.1f | p1 V %.1f" % (
                su, name, n, np.mean([r[2] for r in rr]), len(fails), min(r[4] for r in rr), min(r[5] for r in rr),
                np.percentile([r[5] for r in rr], 1)), flush=True)
            if fails: print("     failing:", [(r[0], r[3], round(r[5], 1), round(r[4], 2)) for r in fails][:10])
        b = per[(names[0], su)]
        for name in names[1:]:
            d = np.array([per[(name, su)][k][2] - b[k][2] for k in b])
            print("   %s - %s [%s]: %+.3f +- %.3f" % (name, names[0], su, d.mean(), d.std(ddof=1) / len(d) ** 0.5), flush=True)
