"""wf2_vpulse_regret.py <seed0> <n> <tag> '<json {name: cfg}>' : paired comparison on a CONTIGUOUS seed block (Pool 24).
Every stint in [seed0, seed0+n) is used (no base-SoC sampling). Per-stint results go to wf2_vpulse_<tag>.json.
Groups by what the FIRST variant did (row mode used or not) and by never-cue finish and kind."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
def work(args):
    global _track
    seed, name, cfg = args
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    m = h.fresh(**cfg)
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=m.step))
    P = m._POLICY
    return dict(seed=seed, name=name, kind=sc.kind, total=r["total"], pace=r["pace"], energy=r["energy"], chatter=r["chatter"],
                f1=r["f1"], fail=int(bool(r["fails"])), dt=r["dt"], min_v=r["min_v"], soc=r["soc"], base=r["base_soc"],
                events=r["events"], row=int(P.n_row > 0))
if __name__ == "__main__":
    s0, n, tag = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]; V = json.loads(sys.argv[4])
    seeds = list(range(s0, s0 + n))
    with Pool(24) as pool:
        out = pool.map(work, [(s, k, c) for s in seeds for k, c in V.items()], chunksize=2)
    per = {}
    for r in out:
        per.setdefault(r["name"], {})[r["seed"]] = r
    names = list(V)
    json.dump({nm: [per[nm][s] for s in seeds] for nm in names}, open("wf2_vpulse_%s.json" % tag, "w"))
    b0 = per[names[0]]
    groups = [("ALL", lambda r: True),
              ("pulse (ship n_row==0)", lambda r: r["row"] == 0),
              ("pulse & base>27", lambda r: r["row"] == 0 and r["base"] > 27),
              ("pulse & base 23-27", lambda r: r["row"] == 0 and 23 <= r["base"] <= 27),
              ("pulse & base<23", lambda r: r["row"] == 0 and r["base"] < 23),
              ("row used", lambda r: r["row"] == 1),
              ("kind single", lambda r: r["kind"] == "single"),
              ("kind composite", lambda r: r["kind"] == "composite"),
              ("kind endgame", lambda r: r["kind"] == "endgame"),
              ("composite & pulse", lambda r: r["kind"] == "composite" and r["row"] == 0)]
    print("seeds %d..%d n %d" % (s0, s0 + n - 1, n))
    for gname, f in groups:
        S = [s for s in seeds if f(b0[s])]
        if not S: continue
        print("== %s (n %d)" % (gname, len(S)))
        for nm in names:
            R = [per[nm][s] for s in S]
            g = lambda k: np.mean([x[k] for x in R])
            print("   %-8s mean %.4f pace %.3f energy %.3f chat %.3f f1 %.3f dt %.3f dt>3 %d maxdt %.2f | fails %d minV %.1f minSoC %.2f" % (
                nm, g("total"), g("pace"), g("energy"), g("chatter"), g("f1"), g("dt"), sum(x["dt"] > 3.0 for x in R), max(x["dt"] for x in R),
                sum(x["fail"] for x in R), min(x["min_v"] for x in R), min(x["soc"] for x in R)))
        for nm in names[1:]:
            d = np.array([per[nm][s]["total"] - b0[s]["total"] for s in S])
            dv = np.array([per[nm][s]["min_v"] - b0[s]["min_v"] for s in S])
            ds = np.array([per[nm][s]["soc"] - b0[s]["soc"] for s in S])
            se = d.std(ddof=1) / len(d) ** 0.5 if len(d) > 1 else 0.0
            print("   %s - %s: %+.4f +- %.4f (%.1f SE) | %d differ, worst %+.3f best %+.3f | per-stint minV change worst %+.2f, final SoC change worst %+.2f" % (
                nm, names[0], d.mean(), se, d.mean() / se if se > 0 else 0.0, int((np.abs(d) > 1e-6).sum()), d.min(), d.max(), dv.min(), ds.min()))
