"""A/B test of policy options on three sets of unseen generated stints:
  std     : the normal generator mix
  extreme : endgame stints whose logged car uses MORE than its pack (5.30-5.60 kWh)
  noise   : normal mix with extra noise on the current sensor (SD 4 A)"""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
SEED0 = int(__import__('os').environ.get('SEED0', 60000))   # first stint seed
def work(args):
    global _track
    seed, cfg, suite = args
    if _track is None: _track = fs.load_track()
    rng = np.random.default_rng(seed)
    if suite == "extreme":
        gen.ENDGAME_RANGE = (5.30, 5.60)
        sc = gen.random_scenario(rng, _track, kind="endgame", idx=seed)
    else:
        gen.ENDGAME_RANGE = (5.05, 5.30)
        sc = gen.random_scenario(rng, _track, idx=seed)
    if suite == "noise":
        nrng = np.random.default_rng(seed + 7)
        sc.cur = (np.asarray(sc.cur) + nrng.normal(0, 4.0, sc.n)).tolist()
    m = h.fresh(**cfg)
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=m.step))
    return (seed, sc.kind, r["total"], tuple(r["fails"]), r["soc"], r["min_v"], r["base_soc"], r["events"])
if __name__ == "__main__":
    cfgs = json.loads(sys.argv[1]); sizes = {"std": int(sys.argv[2]), "extreme": int(sys.argv[3]), "noise": int(sys.argv[4])}
    track = fs.load_track(); pub = fs.load_public()
    with Pool(24) as pool:
        for cfg in cfgs:
            tot = 0; row = []
            for sc, w in zip(pub, [1, 1, 1.2, 1.2, 1.1]):
                r = h.run(sc, track, **cfg); tot += r["total"] * w; row.append(round(r["total"], 2))
            print(cfg, "PUBLIC", row, "weighted %.2f" % (tot / 5.5), flush=True)
            for suite, n in sizes.items():
                if not n: continue
                res = pool.map(work, [(s_, cfg, suite) for s_ in range(SEED0, SEED0 + n)], chunksize=4)
                fails = [r for r in res if r[3]]
                print("   %-8s n %4d mean %.2f | fails %d (soc %d, volt %d) | min final SoC %.2f min V %.1f | base SoC min %.1f med %.1f | mean chatter %.0f" % (
                    suite, n, np.mean([r[2] for r in res]), len(fails), sum("soc" in r[3] for r in fails), sum("volt" in r[3] for r in fails),
                    min(r[4] for r in res), min(r[5] for r in res), min(r[6] for r in res), np.median([r[6] for r in res]), np.mean([r[7] for r in res])), flush=True)
                if fails: print("      failing seeds:", [(r[0], r[3], round(r[5], 1), round(r[4], 2)) for r in fails][:15], flush=True)
