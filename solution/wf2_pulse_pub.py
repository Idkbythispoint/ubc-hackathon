"""wf2_pulse_pub.py '<json {name: cfg}>': the five public scores (fast simulator) for each cfg, with parts for ds2/ds4."""
import sys, json
from multiprocessing import Pool
import fastsim as fs, harness as h
W = [1.0, 1.0, 1.2, 1.2, 1.1]
_t = None
def work(a):
    global _t
    name, cfg, k = a
    if _t is None: _t = fs.load_track()
    sc = fs.load_public()[k]
    m = h.fresh(**cfg); r = fs.score(sc, _t, fs.run(sc, _t, step_fn=m.step))
    return name, k, r
if __name__ == "__main__":
    V = json.loads(sys.argv[1])
    with Pool(24) as p:
        res = p.map(work, [(n, c, k) for n, c in V.items() for k in range(5)])
    for n in V:
        rr = {k: r for nm, k, r in res if nm == n}
        wt = sum(W[k] * rr[k]["total"] for k in range(5)) / sum(W)
        print("%-12s %s -> %.3f | ds2 f1 %.3f dt %.3f ev %d | ds4 f1 %.3f dt %.3f ev %d | minV %.1f" % (
            n, " ".join("%.3f" % rr[k]["total"] for k in range(5)), wt, rr[1]["f1"], rr[1]["dt"], rr[1]["events"], rr[3]["f1"], rr[3]["dt"], rr[3]["events"],
            min(rr[k]["min_v"] for k in range(5))), flush=True)
