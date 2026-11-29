"""wf2_vrow_regret.py <n> <seed0> <kind|mix> '<json {name: cfg}>' <out.json>
Paired comparison on generated stints with a per-stint dump.
kind: mix (generator's natural mix, kind=None) or single/composite/endgame.
Per stint: seed, kind, total, base_soc, fails, dt, min_v, soc, pace, energy, chatter, f1, events,
row_used (Policy.row_mode was True on any row), n_row, n_derate."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None


def work(args):
    global _track
    seed, kind, name, cfg = args
    if _track is None:
        _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, kind=None if kind == "mix" else kind, idx=seed)
    m = h.fresh(**cfg)
    flag = [False]

    def step(tel, trk):
        o = m.step(tel, trk)
        if m._POLICY.row_mode:
            flag[0] = True
        return o
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=step))
    P = m._POLICY
    return dict(seed=seed, name=name, kind=sc.kind, total=r["total"], base_soc=r["base_soc"], fails=list(r["fails"]),
                dt=r["dt"], min_v=r["min_v"], soc=r["soc"], pace=r["pace"], energy=r["energy"], chatter=r["chatter"],
                f1=r["f1"], events=r["events"], row_used=flag[0], n_row=int(getattr(P, "n_row", 0)),
                n_derate=int(getattr(P, "n_derate", 0)))


if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); kind = sys.argv[3]; V = json.loads(sys.argv[4]); out = sys.argv[5]
    jobs = [(s, kind, k, c) for s in range(s0, s0 + n) for k, c in V.items()]
    with Pool(24) as pool:
        res = pool.map(work, jobs, chunksize=2)
    json.dump({"n": n, "seed0": s0, "kind": kind, "variants": V, "rows": res}, open(out, "w"))
    names = list(V)
    by = {nm: {r["seed"]: r for r in res if r["name"] == nm} for nm in names}
    b0 = by[names[0]]
    for nm in names:
        rr = list(by[nm].values())
        print("%-10s mean %.3f | fails %d | minV %.1f minSoC %.2f | dt>3 %d | mean dt %.2f | row stints %d" % (
            nm, np.mean([r["total"] for r in rr]), sum(1 for r in rr if r["fails"]), min(r["min_v"] for r in rr),
            min(r["soc"] for r in rr), sum(1 for r in rr if r["dt"] > 3.0), np.mean([r["dt"] for r in rr]),
            sum(1 for r in rr if r["row_used"])), flush=True)
    for nm in names[1:]:
        for lab, f in (("ALL", lambda r: True), ("row", lambda r: r["row_used"]), ("pulse", lambda r: not r["row_used"])):
            ks = [k for k in b0 if f(b0[k])]
            if len(ks) < 2:
                continue
            d = np.array([by[nm][k]["total"] - b0[k]["total"] for k in ks])
            dv = np.array([by[nm][k]["min_v"] - b0[k]["min_v"] for k in ks])
            print("%-10s - %s [%-5s n %4d]: %+.4f +- %.4f  (%d differ, worst %+.2f best %+.2f) | dminV mean %+.3f worst %+.2f" % (
                nm, names[0], lab, len(ks), d.mean(), d.std(ddof=1) / len(d) ** 0.5, int((np.abs(d) > 1e-6).sum()),
                d.min(), d.max(), dv.mean(), dv.min()), flush=True)
