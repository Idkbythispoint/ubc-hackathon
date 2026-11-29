"""hind_blocks3.py <name> [workers] ['<json penalties>'] ['<json prices>'] - hindsight cue plan with the scorer's OWN chatter
rule as the switch cost: inside an approach (dist_to_next_brake <= 90 m) the first two switches are free and every
further one costs c; switches on rows beyond 90 m are free and reset the count (test.py 237-245).  c = 0.045 is what
one event is worth in points while the stint stays inside its budget (8 * 1/176), with 1 % SoC = 1 point.
Two passes (plan, replay it and record the row values at the real speeds, plan again); official scorer."""
import os, sys, json
import numpy as np
from multiprocessing import Pool
import hind_blocks2 as hb
HERE = hb.HERE


def viterbi_exact(val, c, far):
    """States: cue (0/1) x switches so far in this approach (0, 1, 2+)."""
    n = len(val); NEG = -1e18
    sc = np.full((2, 3), NEG); sc[0, 0] = 0.0
    bp = np.zeros((n, 2, 3, 2), dtype=np.int8)
    for t in range(n):
        new = np.full((2, 3), NEG)
        if far[t]:
            # beyond 90 m: any switch is free, the count restarts
            for q in (0, 1):
                best = NEG; arg = (0, 0)
                for pq in (0, 1):
                    for pk in (0, 1, 2):
                        if sc[pq, pk] > best:
                            best = sc[pq, pk]; arg = (pq, pk)
                new[q, 0] = best + (val[t] if q else 0.0); bp[t, q, 0] = arg
        else:
            for q in (0, 1):
                for k in (0, 1, 2):
                    best = NEG; arg = (0, 0)
                    # stay
                    if sc[q, k] > best:
                        best = sc[q, k]; arg = (q, k)
                    # switch from the other cue state
                    if k == 1 and sc[1 - q, 0] > best:
                        best = sc[1 - q, 0]; arg = (1 - q, 0)
                    if k == 2:
                        if sc[1 - q, 1] > best:
                            best = sc[1 - q, 1]; arg = (1 - q, 1)
                        if sc[1 - q, 2] - c > best:
                            best = sc[1 - q, 2] - c; arg = (1 - q, 2)
                    new[q, k] = best + (val[t] if q else 0.0); bp[t, q, k] = arg
        sc = new
    q, k = np.unravel_index(np.argmax(sc), sc.shape); cue = np.zeros(n, dtype=np.int8)
    for t in range(n - 1, -1, -1):
        cue[t] = q; q, k = bp[t, q, k]
    return cue


def job(a):
    name, p, c = a
    off, row, df, tdf, f1v, laps, lap, dist = hb.load(name)
    dnb = np.array([off.lookup_track_context(tdf, float(x))["dist_to_next_brake_m"] for x in dist]); far = dnb > 90.0
    rec = hb.record(name); out = []
    for it in (1, 2, 3):
        cue = viterbi_exact(hb.values(name, rec, p), c, far)
        out.append({"pass": it, "p": p, "c": c, **hb.score(name, cue)})
        if it < 3:
            rec = hb.record(name, forced=cue)
    return out


if __name__ == "__main__":
    name = sys.argv[1]; nw = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    CS = json.loads(sys.argv[3]) if len(sys.argv) > 3 else [0.02, 0.03, 0.045, 0.06]
    PS = json.loads(sys.argv[4]) if len(sys.argv) > 4 else [2.0, 2.4, 2.8, 3.2]
    with Pool(nw) as pool:
        res = [x for r in pool.map(job, [(name, p, c) for c in CS for p in PS], chunksize=1) for x in r]
    json.dump(res, open(os.path.join(HERE, "runs_local", "hind_blocks3_%s.json" % name), "w"))
    print(name, "| c, pass: best price | total | pace energy ergonomics | events | blocks/lap | median block s | median gap s | blocks<0.5s | F1")
    for c in CS:
        for it in (1, 2, 3):
            rr = sorted([r for r in res if r["pass"] == it and r["c"] == c], key=lambda r: -r["total"])
            for r in rr[:2]:
                print("  c %.3f pass %d: p %.1f | %6.2f | %s | %5d | %5.1f | %5.2f | %5.2f | %4d | %.3f" % (c, it, r["p"], r["total"], " ".join("%.2f" % x for x in r["parts"]),
                      r["events"], r["blocks"], r["med_on"], r["med_gap"], r["short_on"], r["f1"]))
