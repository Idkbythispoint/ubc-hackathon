"""stints.py <n> <seed0> [cfg json]: per-stint score parts for one variant on generated stints."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
def work(args):
    global _track
    seed, cfg = args
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    m = h.fresh(**cfg); pp = m._POLICY
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=m.step))
    return (seed, sc.kind, r["total"], r["pace"], r["energy"], r["chatter"], r["f1"], r["dt"], r["soc"] - r["base_soc"], r["base_soc"], r["events"], pp.n_derate, pp.row_w, bool(r["fails"]))
if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); cfg = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
    with Pool(24) as pool:
        res = pool.map(work, [(s, cfg) for s in range(s0, s0 + n)], chunksize=2)
    res.sort(key=lambda r: r[9])
    for r in res:
        print("%d %-9s tot %5.2f pace %4.1f en %4.1f ch %3.1f f1 %4.2f | dt %+5.2f gain %5.2f base %5.1f ev %4d derate %3d w %4.1f %s" % (r[:13] + ("FAIL" if r[13] else "",)))
    a = np.array([r[2:9] for r in res])
    print("mean tot %.2f pace %.2f en %.2f ch %.2f f1 %.2f dt %.2f" % tuple(a[:, :6].mean(0)))
    row = np.array([r[2:9] for r in res if r[10] > 176])
    print("row-mode stints n %d: tot %.2f pace %.2f en %.2f ch %.2f f1 %.2f dt %.2f" % ((len(row),) + tuple(row[:, :6].mean(0))))
    pul = np.array([r[2:9] for r in res if r[10] <= 176])
    print("pulse stints n %d: tot %.2f pace %.2f en %.2f ch %.2f f1 %.2f dt %.2f" % ((len(pul),) + tuple(pul[:, :6].mean(0))))
