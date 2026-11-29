"""rowdiag.py: forced row mode at fixed prices, with/without oracle horizon/power. Usage: rowdiag.py '<json list of cfg>' [datasets e.g. 04]"""
import sys, json, numpy as np
import fastsim as fs, harness
from multiprocessing import Pool
def job(a):
    k, cfg = a
    cfg = dict(cfg)
    track = fs.load_track(); sc = fs.load_public()[k]
    orc = cfg.pop("_oracle", None)
    if orc:
        n = sc.n; K = np.zeros(n, dtype=int); kk = 10**6
        for i in range(n - 1, -1, -1):
            kk = 0 if sc.brk[i] > 1 else kk + 1
            K[i] = kk
        pw = np.maximum(0.0, np.asarray(sc.pwr))
        cfg["oracle_k"] = lambda i: (int(K[min(i, n - 1)]), float(pw[min(i, n - 1)]))
        cfg["oracle_use_k"] = "k" in orc; cfg["oracle_use_p"] = "p" in orc
    pol = harness.fresh(**cfg); st = fs.run(sc, track, step_fn=pol.step); r = fs.score(sc, track, st)
    pp = pol._POLICY
    return sc.name, r, "derate %d limp %d" % (pp.n_derate, pp.n_limp)
if __name__ == "__main__":
    cfgs = json.loads(sys.argv[1]); ks = [int(c) for c in (sys.argv[2] if len(sys.argv) > 2 else "04")]
    with Pool(min(15, len(ks) * len(cfgs))) as pool:
        res = pool.map(job, [(k, c) for c in cfgs for k in ks], chunksize=1)
    for i, c in enumerate(cfgs):
        line = json.dumps(c)[:110].ljust(110)
        for j, k in enumerate(ks):
            name, r, info = res[i * len(ks) + j]
            line += " | %s %.1f dt%+.1f g%+.1f ev%d f%.2f %s%s" % (name[:3], r["total"], r["dt"], r["soc"] - r["base_soc"], r["events"], r["f1"], info, " FAIL" if r["fails"] else "")
        print(line, flush=True)
