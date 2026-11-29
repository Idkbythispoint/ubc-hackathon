"""Hindsight ceiling for the constrained planner: each lap planned from its OWN recorded row values (viterbi_min with
pmin rows minimum, <= nmax blocks via the same bisection as dm_edges), 2 passes (re-record at the planned cue), official scorer."""
import sys, json, numpy as np
sys.path.insert(0, r"D:\GPTcode\hackathon\BC Hacks - CSCU Partnership\solution")
from multiprocessing import Pool
import hind_blocks2 as hb
from dm_edges import viterbi_min

def plan_lap(v, far, c, pmin, nmax):
    cue = viterbi_min(v, c, far, pmin)
    nb = lambda cu: int((np.diff(np.concatenate([[0], cu])) == 1).sum())
    if nb(cue) > nmax:
        lo, hi = 0.0, 0.4; best = None
        for _ in range(9):
            mid = 0.5*(lo+hi); cu = viterbi_min(v, c, far, pmin, mid)
            if nb(cu) <= nmax: hi = mid; best = cu
            else: lo = mid
        cue = best if best is not None else viterbi_min(v, c, far, pmin, hi)
    return cue

def job(a):
    name, p, c, pmin, nmax = a
    off, row, df, tdf, f1v, laps, lap, dist = hb.load(name)
    dnb = np.array([off.lookup_track_context(tdf, float(x))["dist_to_next_brake_m"] for x in dist]); far = dnb > 90.0
    rec = hb.record(name); out = []
    for it in (1, 2):
        val = hb.values(name, rec, p); cue = np.zeros(len(val), dtype=np.int8)
        for L in range(1, laps+1):
            k = np.flatnonzero(lap == L); cue[k] = plan_lap(val[k], far[k], c, pmin, nmax)
        r = hb.score(name, cue); out.append(dict(name=name, p=p, it=it, **r))
        rec = hb.record(name, forced=cue)
    return out

if __name__ == "__main__":
    G = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {"ds1_unmanaged": [2.8, 3.0, 3.2, 3.4], "ds5_time_optimal": [2.2, 2.4, 2.6, 2.8]}
    with Pool(4) as pool:
        res = [x for r in pool.map(job, [(n, p, 0.0, 5, 12) for n, ps in G.items() for p in ps], chunksize=1) for x in r]
    for r in res:
        print(r["name"][:3], "p %.1f pass %d: %6.2f | %s | ev %d | F1 %.3f | blocks %.1f | med %.2f gap %.2f | short %d %d" % (r["p"], r["it"], r["total"], " ".join("%.2f" % x for x in r["parts"]), r["events"], r["f1"], r["blocks"], r["med_on"], r["med_gap"], r["short_on"], r["short_gap"]))
