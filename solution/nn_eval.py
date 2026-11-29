"""nn_eval.py <net.json|teacher> <n> <seed0> <out.json> [workers]
Closed-loop evaluation (the network drives) on the five public stints (fastsim = test.py arithmetic)
and on n generated stints (mix, seeds seed0..), paired against the teacher (team_submission logic,
nn_core with NET = None; cached per seed range)."""
import sys, os, json, time
import numpy as np
from multiprocessing import Pool
import nn_lib as L
import fastsim as fs

W_PUB = [1.0, 1.0, 1.2, 1.2, 1.1]
_net = None


def init(p):
    global _net
    L.low_priority()
    _net = None if p == "teacher" else L.load_net(p)


def work(seed):
    sc = fs.load_public()[-seed - 1] if seed < 0 else L.scenario(seed)
    r, _ = L.run(sc, net=_net)
    d = L.slim(r)
    d["seed"] = seed
    return d


def run_set(path, seeds, nw):
    with Pool(nw, initializer=init, initargs=(path,)) as pool:
        return pool.map(work, seeds, chunksize=2)


def summary(rows, base=None, label=""):
    tot = np.array([r["total"] for r in rows])
    s = {"n": len(rows), "mean": float(tot.mean()), "fails": sum(1 for r in rows if r["fails"]),
         "min_v": float(min(r["min_v"] for r in rows)), "min_soc": float(min(r["soc"] for r in rows)),
         "shield_rows": int(sum(r["n_force_shield"] for r in rows)), "limp_rows": int(sum(r["n_force_limp"] for r in rows)),
         "rows": int(sum(r["n_rows"] for r in rows)), "dt_over3": sum(1 for r in rows if r["dt"] > 3.0)}
    if base is not None:
        d = tot - np.array([r["total"] for r in base])
        s["diff"] = float(d.mean()); s["diff_se"] = float(d.std(ddof=1) / len(d) ** 0.5) if len(d) > 1 else 0.0
        for c in ("pace", "energy", "chatter", "f1", "dt"):
            s["d_" + c] = float(np.mean([a[c] - b[c] for a, b in zip(rows, base)]))
        low = [k for k, b in enumerate(base) if b["base_soc"] < 0.0]
        if len(low) > 1:
            dl = d[low]
            s["low_n"] = len(low); s["low_mean"] = float(tot[low].mean()); s["low_teacher"] = float(np.mean([base[k]["total"] for k in low]))
            s["low_diff"] = float(dl.mean()); s["low_se"] = float(dl.std(ddof=1) / len(dl) ** 0.5)
        s["teacher_mean"] = float(np.mean([r["total"] for r in base]))
    return s


if __name__ == "__main__":
    path = sys.argv[1]; n = int(sys.argv[2]); s0 = int(sys.argv[3]); out = sys.argv[4]
    nw = int(sys.argv[5]) if len(sys.argv) > 5 else 6
    t0 = time.time()
    pub_seeds = [-1, -2, -3, -4, -5]
    cache = os.path.join(L.OUT, "teacher_%d_%d.json" % (s0, n))
    if os.path.exists(cache):
        tb = json.load(open(cache))
    else:
        tb = run_set("teacher", pub_seeds + list(range(s0, s0 + n)), nw)
        json.dump(tb, open(cache, "w"))
    rows = tb if path == "teacher" else run_set(path, pub_seeds + list(range(s0, s0 + n)), nw)
    pub, gen_ = rows[:5], rows[5:]
    tpub, tgen = tb[:5], tb[5:]
    names = [p[0] for p in fs.PUBLIC]
    res = {"net": path, "public": {}, "gen": summary(gen_, tgen), "rows": rows}
    wsum = sum(W_PUB)
    res["public_weighted"] = sum(w * r["total"] for w, r in zip(W_PUB, pub)) / wsum
    res["public_weighted_teacher"] = sum(w * r["total"] for w, r in zip(W_PUB, tpub)) / wsum
    print("net %s  (%.0fs)" % (path, time.time() - t0))
    for nm, r, t in zip(names, pub, tpub):
        res["public"][nm] = r
        print("  %-18s %6.2f (teacher %6.2f) %s dt %+5.2f soc %5.1f->%5.1f minV %4.0f ev %4d f1 %.2f shield rows %d limp rows %d" % (
            nm, r["total"], t["total"], "FAIL" if r["fails"] else "pass", r["dt"], r["base_soc"], r["soc"], r["min_v"], r["events"],
            r["f1"], r["n_force_shield"], r["n_force_limp"]))
    print("  public weighted %.3f (teacher %.3f)" % (res["public_weighted"], res["public_weighted_teacher"]))
    g = res["gen"]
    print("  generated n %d: mean %.3f (teacher %.3f)  paired diff %+.3f +- %.3f | pace %+.3f energy %+.3f chatter %+.3f f1 %+.3f dt %+.3f"
          % (g["n"], g["mean"], g["teacher_mean"], g["diff"], g["diff_se"], g["d_pace"], g["d_energy"], g["d_chatter"], g["d_f1"], g["d_dt"]))
    if "low_n" in g:
        print("  low-charge (base_soc < 0) n %d: mean %.3f (teacher %.3f) diff %+.3f +- %.3f" % (g["low_n"], g["low_mean"], g["low_teacher"], g["low_diff"], g["low_se"]))
    print("  fails %d  lowest V %.1f  lowest SoC %.2f  dt>3 %d  shield rows %d limp rows %d of %d" % (
        g["fails"], g["min_v"], g["min_soc"], g["dt_over3"], g["shield_rows"], g["limp_rows"], g["rows"]))
    json.dump(res, open(out, "w"))
