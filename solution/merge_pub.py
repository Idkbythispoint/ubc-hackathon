"""merge_pub.py '<json list of cfg overrides>' [names,comma] [workers] [out.json]
driver_mode_v2.py on the public stints with fastsim (exact vs test.py), one line per (cfg, stint), plus the
weighted public score per cfg.  A cfg may hold "_only": [stint names]."""
import sys, json, os
import numpy as np
from multiprocessing import Pool
import fastsim as fs
import merge_lib as ml

W = {n: w for n, _, _, w in fs.PUBLIC}
_SC = None; _TR = None


def work(job):
    global _SC, _TR
    i, name, cfg = job
    if _SC is None:
        _TR = fs.load_track(); _SC = {sc.name: sc for sc in fs.load_public()}
    x = ml.run_v2(_SC[name], _TR, cfg)
    return i, name, x


if __name__ == "__main__":
    cfgs = json.loads(sys.argv[1])
    names = sys.argv[2].split(",") if len(sys.argv) > 2 and sys.argv[2] else [n for n, *_ in fs.PUBLIC]
    nw = min(6, int(sys.argv[3])) if len(sys.argv) > 3 else 5
    out = sys.argv[4] if len(sys.argv) > 4 else None
    jobs = [(i, n, c) for i, c in enumerate(cfgs) for n in names if n in c.get("_only", names)]
    with Pool(nw) as pool:
        res = pool.map(work, jobs, chunksize=1)
    rows = []
    for i, c in enumerate(cfgs):
        print("cfg %d %s" % (i, json.dumps(c)))
        tot = 0.0; ws = 0.0
        for j, n, x in res:
            if j == i:
                print("   " + ml.fmt(n, x))
                tot += x["r"]["total"] * W[n]; ws += W[n]
                rows.append(dict(cfg=c, name=n, r=x["r"], rules=x["rules"], viol=x["viol"], n=x["n"], log=x["log"]))
        print("   weighted (stints run) %.3f" % (tot / ws if ws else 0.0))
    if out:
        json.dump(rows, open(out, "w"), default=float)
