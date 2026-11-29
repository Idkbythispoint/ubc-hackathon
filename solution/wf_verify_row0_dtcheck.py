"""wf_verify_row0_dtcheck.py <n> <seed0> [cfg json]: does the policy's own time bookkeeping (P.dt_lost, used as
'real T' by wf_row_tbias.py) match the stint dt the scorer computes?  Prints per-stint both numbers."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_T = None
def work(a):
    global _T
    seed, cfg = a
    if _T is None: _T = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _T, idx=seed)
    cfg = dict(cfg); path = cfg.pop("path", None)
    m = h.fresh(path=path, **cfg); P = m._POLICY
    r = fs.score(sc, _T, fs.run(sc, _T, step_fn=m.step))
    return seed, sc.kind, bool(P.row_mode), P.dt_lost * 22.0 / P.total_laps, P.dt_lost, r["dt"], P.n_derate
if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); cfg = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
    with Pool(8) as pool:
        R = pool.map(work, [(s, cfg) for s in range(s0, s0 + n)])
    for x in R:
        print("%d %-10s row %d  pol(scaled) %6.2f pol(raw) %6.2f scorer %6.2f  derate %d" % x)
    d = np.array([x[5] - x[3] for x in R])
    print("scorer - policy(scaled): mean %+.3f sd %.3f max|.| %.3f" % (d.mean(), d.std(), abs(d).max()))
