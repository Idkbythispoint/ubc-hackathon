"""wf2_pulse_scan.py <n> <seed0>: never-cue finish SoC, kind and lowest voltage of generated stints (Pool 24).
Writes wf2_pulse_scan_<seed0>_<n>.json as [[seed, kind, base_soc, min_v], ...]."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen
_track = None
def work(seed):
    global _track
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    b = fs.baseline(sc, _track)
    return seed, sc.kind, float(b["norm_final_soc"]), float(b["min_v"])
if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2])
    with Pool(24) as pool:
        res = pool.map(work, range(s0, s0 + n), chunksize=8)
    json.dump(res, open("wf2_pulse_scan_%d_%d.json" % (s0, n), "w"))
    hi = [r for r in res if r[2] > 27]
    print("n %d, base>27: %d (%s)" % (len(res), len(hi), {k: sum(1 for r in hi if r[1] == k) for k in ("single", "composite", "endgame")}))
    print("23-27: %d, <23: %d" % (sum(1 for r in res if 23 <= r[2] <= 27), sum(1 for r in res if r[2] < 23)))
