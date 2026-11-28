"""base_dist.py <n> <seed0>: never-cue score of generated stints in the fast simulator (how often does the base policy fail the gates?)."""
import sys, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen
_track = None
def work(seed):
    global _track
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=lambda tel, trk: {"lift_cue": 0}))
    return sc.kind, r["total"], bool(r["fails"]), r["base_soc"], r["min_v"]
if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2])
    with Pool(4) as pool: res = pool.map(work, range(s0, s0 + n), chunksize=8)
    for kind in ("single", "composite", "endgame", "ALL"):
        rr = [r for r in res if kind == "ALL" or r[0] == kind]
        print("%-9s n %4d | never-cue fails gates %5.1f %% | mean score %.2f | mean score when it passes %.2f" % (
            kind, len(rr), 100 * np.mean([r[2] for r in rr]), np.mean([r[1] for r in rr]), np.mean([r[1] for r in rr if not r[2]] or [0])))
