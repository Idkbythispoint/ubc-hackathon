"""seeds.py '<json list of seeds>' '<json dict name->cfg>': score parts per seed and variant."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
def work(args):
    global _track
    seed, name, cfg = args
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    m = h.fresh(**cfg); pp = m._POLICY
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=m.step))
    return (seed, name, r["total"], r["pace"], r["energy"], r["chatter"], r["f1"], r["dt"], r["soc"] - r["base_soc"], r["base_soc"], pp.n_derate, r["min_v"], bool(r["fails"]))
if __name__ == "__main__":
    seeds = json.loads(sys.argv[1]); V = json.loads(sys.argv[2])
    with Pool(24) as pool:
        res = pool.map(work, [(s, k, c) for s in seeds for k, c in V.items()], chunksize=1)
    tot = {}
    for r in res:
        print("%d %-10s tot %5.2f pace %4.1f en %4.1f ch %3.1f f1 %4.2f | dt %+5.2f gain %5.2f base %5.1f derate %3d minV %.1f %s" % (r[:12] + ("FAIL" if r[12] else "",)))
        tot.setdefault(r[1], []).append(r[2])
    print({k: round(sum(v) / len(v), 2) for k, v in tot.items()})
