"""wf_verify_mode1_gate.py '<json list of cfgs>' n_std n_extreme n_noise: review_check.work with Pool(8) (env SEED0)."""
import sys, os, json, numpy as np
from multiprocessing import Pool
from review_check import work
SEED0 = int(os.environ.get("SEED0", 356300))
if __name__ == "__main__":
    cfgs = json.loads(sys.argv[1]); sizes = {"std": int(sys.argv[2]), "extreme": int(sys.argv[3]), "noise": int(sys.argv[4])}
    with Pool(8) as pool:
        allres = {}
        for i, cfg in enumerate(cfgs):
            print(cfg, flush=True)
            for suite, n in sizes.items():
                res = pool.map(work, [(s_, cfg, suite) for s_ in range(SEED0, SEED0 + n)], chunksize=2)
                allres[(i, suite)] = {r[0]: r for r in res}
                fails = [r for r in res if r[3]]
                print("   %-8s n %4d mean %.3f | fails %d | min final SoC %.2f min V %.1f | mean chatter %.0f" % (
                    suite, n, np.mean([r[2] for r in res]), len(fails), min(r[4] for r in res), min(r[5] for r in res), np.mean([r[7] for r in res])), flush=True)
                if fails: print("      failing:", [(r[0], r[3], round(r[5], 1), round(r[4], 2)) for r in fails][:15], flush=True)
        for i in range(1, len(cfgs)):
            for suite in sizes:
                a, b = allres[(0, suite)], allres[(i, suite)]
                d = np.array([b[s][2] - a[s][2] for s in a])
                print("cfg%d - cfg0 %-8s %+.3f +- %.3f, %d differ, worst %+.2f best %+.2f" % (i, suite, d.mean(), d.std(ddof=1) / len(d) ** 0.5, int((abs(d) > 0.01).sum()), d.min(), d.max()))
