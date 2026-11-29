"""wf2_derate_ab.py <n> <seed0> <kinds> '<json {name: cfg}>' [out.json]

Paired comparison on generated stints (n seeds per kind; kinds from endgame,composite,single,mix).
Variants run in the given order inside one worker per stint. A cfg may carry
  "path": variant file,
  "_orc": name of an EARLIER variant: its per-lap forced (derate) saving/seconds become this run's
          wf2_oracle (hindsight forecast; the earlier variant must be a wf2_derate_variant.py run).
Prints per variant: means, gate failures, lowest V / final SoC, and paired differences against the first
variant (all, row-mode stints, per kind) with the paired change in per-stint lowest V and final SoC."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None


def lap_record(p):
    rec = [[x.get("der_s", 0.0), x.get("der_t", 0.0)] for x in p.lap_hist]
    rec.append([p.der_s, p.der_t])
    return rec


def work(args):
    global _track
    seed, kind, V = args
    if _track is None:
        _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, kind=None if kind == "mix" else kind, idx=seed)
    out = {}
    recs = {}
    for name, cfg in V.items():
        cfg = dict(cfg)
        path = cfg.pop("path", None)
        orc = cfg.pop("_orc", None)
        if orc is not None:
            cfg["wf2_oracle"] = recs[orc]
        m = h.fresh(path=path, **cfg)
        r = fs.score(sc, _track, fs.run(sc, _track, step_fn=m.step))
        p = m._POLICY
        if hasattr(p, "der_s"):
            recs[name] = lap_record(p)
        out[name] = (r["total"], r["pace"], r["energy"], r["f1"], r["chatter"], bool(r["fails"]), r["dt"], r["min_v"],
                     r["soc"], r["soc"] - r["base_soc"], p.n_row, p.n_derate)
    return seed, kind, out


if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); kinds = sys.argv[3].split(","); V = json.loads(sys.argv[4])
    outp = sys.argv[5] if len(sys.argv) > 5 else None
    jobs = [(s, kind, V) for ki, kind in enumerate(kinds) for s in range(s0 + ki * n, s0 + ki * n + n)]
    with Pool(24) as pool:
        res = pool.map(work, jobs, chunksize=1)
    if outp:
        json.dump(res, open(outp, "w"))
    names = list(V)
    b0 = names[0]
    rowk = [i for i, x in enumerate(res) if x[2][b0][10] > 500]
    print("stints %d, row-mode (first variant) %d" % (len(res), len(rowk)))
    for nm in names:
        A = np.array([x[2][nm][:5] + (x[2][nm][6],) for x in res])
        fails = sum(x[2][nm][5] for x in res)
        print("%-10s ALL %.3f (pace %.2f en %.2f f1 %.2f ch %.2f dt %.2f) | fails %d minV %.1f minSoC %.2f derate/stint %.0f | %s" % (
            nm, *A.mean(0), fails, min(x[2][nm][7] for x in res), min(x[2][nm][8] for x in res),
            np.mean([x[2][nm][11] for x in res]),
            " ".join("%s %.3f" % (k, np.mean([x[2][nm][0] for x in res if x[1] == k])) for k in kinds)), flush=True)
    for nm in names[1:]:
        for lab, idx in (("all", list(range(len(res)))), ("row", rowk)) + tuple((k, [i for i, x in enumerate(res) if x[1] == k]) for k in kinds):
            if len(idx) < 2:
                continue
            d = np.array([res[i][2][nm][0] - res[i][2][b0][0] for i in idx])
            dv = np.array([res[i][2][nm][7] - res[i][2][b0][7] for i in idx])
            ds = np.array([res[i][2][nm][8] - res[i][2][b0][8] for i in idx])
            dd = np.array([res[i][2][nm][11] - res[i][2][b0][11] for i in idx])
            print("%-10s - %s [%-9s n %4d]: %+.3f +- %.3f | %d differ, worst %+.2f best %+.2f | dminV mean %+.2f worst %+.1f | dSoC mean %+.2f worst %+.2f | dderate %+.0f" % (
                nm, b0, lab, len(d), d.mean(), d.std(ddof=1) / len(d) ** 0.5, int((np.abs(d) > 0.01).sum()), d.min(), d.max(),
                dv.mean(), dv.min(), ds.mean(), ds.min(), dd.mean()), flush=True)
