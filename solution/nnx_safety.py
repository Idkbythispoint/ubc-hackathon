"""nnx_safety.py <model> <cases.json [[seed, level, hseed], ..]> '<json {name: cfg overrides}>' <out.json> [workers] [net.json]
Teacher (or network) of model m2 / m4 / m4p with CONFIG overrides on given (stint, level, human seed) cases:
gate failures, lowest bus voltage and mean score per config (human-in-the-loop, NOT the official score)."""
import sys, json
import numpy as np
from multiprocessing import Pool
import nnx_lib as L

_net = [None]


def init(p):
    L.priority()
    if p:
        _net[0] = L.load_net(p)


def work(job):
    model, name, cfg, seed, level, hs = job
    r, _ = L.run(seed, model, net=_net[0], level=level, hseed=hs, cfg_extra=cfg)
    return name, seed, level, hs, r["total"], list(r["fails"]), r["min_v"]


if __name__ == "__main__":
    model = sys.argv[1]; cases = json.load(open(sys.argv[2])); cfgs = json.loads(sys.argv[3]); out = sys.argv[4]
    nw = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    netp = sys.argv[6] if len(sys.argv) > 6 else ""
    jobs = [(model, nm, c, s, lv, h) for nm, c in cfgs.items() for (s, lv, h) in cases]
    with Pool(nw, initializer=init, initargs=(netp,)) as pool:
        res = pool.map(work, jobs, chunksize=1)
    rows = [dict(name=a, seed=b, level=c, hseed=d, total=e, fails=f, min_v=g) for a, b, c, d, e, f, g in res]
    for nm in cfgs:
        rr = [r for r in rows if r["name"] == nm]
        v = np.array([r["total"] for r in rr])
        print("%-14s n %3d  mean %.3f +- %.3f  fail runs %d  min V %.1f  cfg %s" % (
            nm, len(rr), v.mean(), v.std(ddof=1) / np.sqrt(len(v)) if len(v) > 1 else 0.0, sum(1 for r in rr if r["fails"]),
            min(r["min_v"] for r in rr), json.dumps(cfgs[nm])), flush=True)
    json.dump({"model": model, "cfgs": cfgs, "rows": rows}, open(out, "w"))
