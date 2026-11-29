"""wf2_vmode_pair.py <n> <seed0> '<json {name: cfg}>' <tag>
Paired comparison on generated stints (gen.random_scenario, same as regret2.py) with per-stint records:
total, kind, base SoC, gate fails, min V, final SoC, lap of first row-mode entry, number of row-mode entries.
Writes wf2_vmode_pair_<tag>.json and prints a summary against the first variant:
mean diff, paired SE, n worse / better (|d| > 0.01), worst / best, gates, min V, min SoC, entry-lap changes."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None

def work(args):
    global _track
    seed, name, cfg = args
    if _track is None:
        _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    m = h.fresh(**cfg)
    st = {"entry": None, "n_ent": 0, "prev": False}
    def sf(tel, trk):
        out = m.step(tel, trk)
        rm = bool(m._POLICY.row_mode)
        if rm and not st["prev"]:
            st["n_ent"] += 1
            if st["entry"] is None:
                st["entry"] = int(tel["lap"])
        st["prev"] = rm
        return out
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=sf))
    return dict(seed=seed, name=name, kind=sc.kind, tot=float(r["total"]), base=float(r["base_soc"]),
                fails=list(r["fails"]), minv=float(r["min_v"]), soc=float(r["soc"]), dt=float(r["dt"]),
                entry=st["entry"], n_ent=st["n_ent"])

if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); V = json.loads(sys.argv[3]); tag = sys.argv[4]
    with Pool(24) as pool:
        res = pool.map(work, [(s, k, c) for s in range(s0, s0 + n) for k, c in V.items()], chunksize=2)
    json.dump(res, open("wf2_vmode_pair_%s.json" % tag, "w"))
    names = list(V)
    per = {k: {} for k in names}
    for r in res:
        per[r["name"]][r["seed"]] = r
    seeds = sorted(per[names[0]])
    for name in names:
        rr = [per[name][s] for s in seeds]
        print("%-10s mean %.4f | fails %d | minV %.2f | minSoC %.2f | row-entered %d | mean dt %.3f" % (
            name, np.mean([r["tot"] for r in rr]), sum(1 for r in rr if r["fails"]),
            min(r["minv"] for r in rr), min(r["soc"] for r in rr),
            sum(1 for r in rr if r["entry"] is not None), np.mean([r["dt"] for r in rr])), flush=True)
    b0 = per[names[0]]
    for name in names[1:]:
        d = np.array([per[name][s]["tot"] - b0[s]["tot"] for s in seeds])
        se = d.std(ddof=1) / len(d) ** 0.5
        worse = [(seeds[i], d[i]) for i in range(len(d)) if d[i] < -0.01]
        better = int((d > 0.01).sum())
        ent_diff = [(s, b0[s]["entry"], per[name][s]["entry"]) for s in seeds if b0[s]["entry"] != per[name][s]["entry"]]
        dv = np.array([per[name][s]["minv"] - b0[s]["minv"] for s in seeds])
        dsoc = np.array([per[name][s]["soc"] - b0[s]["soc"] for s in seeds])
        print("%-10s minus %s: %+.4f +- %.4f (paired SE, %.1f SE) | worse %d better %d | worst %+.2f best %+.2f | entry changed %d | dminV mean %+.3f min %+.2f | dSoC min %+.2f" % (
            name, names[0], d.mean(), se, d.mean() / se if se > 0 else 0.0, len(worse), better,
            d.min(), d.max(), len(ent_diff), dv.mean(), dv.min(), dsoc.min()), flush=True)
        for s, dd in sorted(worse, key=lambda x: x[1])[:8]:
            print("     worse seed %d d %+.2f kind %s base %.1f entry %s -> %s" % (
                s, dd, b0[s]["kind"], b0[s]["base"], b0[s]["entry"], per[name][s]["entry"]), flush=True)
        ed = {}
        for s, e0, e1 in ent_diff:
            key = "none" if e0 is None else ("later" if e1 is None or e1 > e0 else "earlier")
            if e0 is None:
                key = "new"
            elif e1 is None:
                key = "lost"
            ed.setdefault(key, []).append(per[name][s]["tot"] - b0[s]["tot"])
        for k, v in ed.items():
            print("     entry %-7s n %d sum %+.2f mean %+.3f min %+.2f" % (k, len(v), sum(v), np.mean(v), min(v)), flush=True)
