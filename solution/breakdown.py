"""Where do the points go?  Mean score components per kind of generated stint."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
def work(args):
    global _track
    seed, cfg = args
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    m = h.fresh(**cfg)
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=m.step))
    P = m._POLICY
    return (sc.kind, r["total"], r["pace"], r["energy"], r["chatter"], r["f1"], r["dt"], r["soc"] - r["base_soc"], r["base_soc"], r["events"], P.n_derate, P.n_limp, r["min_v"])
if __name__ == "__main__":
    n = int(sys.argv[1]); cfgs = json.loads(sys.argv[2]) if len(sys.argv) > 2 else [{}]
    with Pool(16) as pool:
        for cfg in cfgs:
            res = pool.map(work, [(s, cfg) for s in range(70000, 70000 + n)], chunksize=4)
            print(cfg)
            for kind in ("single", "composite", "endgame", "ALL"):
                rr = np.array([r[1:] for r in res if kind == "ALL" or r[0] == kind], dtype=float)
                print("  %-9s n %4d total %.2f = pace %.2f + energy %.2f + chatter %.2f + f1 %.2f | dt %+.1f s, gain %.1f %%, base SoC %.1f, events %.0f, derate ticks %.0f, limp ticks %.0f, fails %d" % (
                    kind, len(rr), *rr[:, :9].mean(0), rr[:, 9].mean(), rr[:, 10].mean(), int((rr[:, 0] == 0).sum())))
