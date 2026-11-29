"""wf2_vrow_analyze.py <file.json> [...]: paired breakdown of wf2_vrow_regret.py dumps.
Pairs: every variant against base, and the candidate against its neighbours.
Subsets use base's row_used flag (row = base entered row mode, pulse = never)."""
import sys, json, numpy as np


def pair(by, a, b, ks, key="total"):
    d = np.array([by[a][k][key] - by[b][k][key] for k in ks])
    return d.mean(), (d.std(ddof=1) / len(d) ** 0.5 if len(d) > 1 else 0.0), d


for fn in sys.argv[1:]:
    D = json.load(open(fn))
    rows = D["rows"]
    names = list(D["variants"])
    by = {nm: {r["seed"]: r for r in rows if r["name"] == nm} for nm in names}
    seeds = sorted(by["base"])
    print("=== %s  n %d seed0 %d kind %s" % (fn, D["n"], D["seed0"], D["kind"]))
    for nm in names:
        rr = [by[nm][k] for k in seeds]
        print("  %-7s mean %.3f | fails %d | minV %.1f | minSoC %.2f | dt>3.0 %d (dt>4 %d) | mean dt %.3f | pace %.3f energy %.3f chatter %.3f f1 %.3f | derate/stint %.1f | row-used %d" % (
            nm, np.mean([r["total"] for r in rr]), sum(1 for r in rr if r["fails"]), min(r["min_v"] for r in rr),
            min(r["soc"] for r in rr), sum(r["dt"] > 3.0 for r in rr), sum(r["dt"] > 4.0 for r in rr),
            np.mean([r["dt"] for r in rr]), np.mean([r["pace"] for r in rr]), np.mean([r["energy"] for r in rr]),
            np.mean([r["chatter"] for r in rr]), np.mean([r["f1"] for r in rr]), np.mean([r["n_derate"] for r in rr]),
            sum(r["row_used"] for r in rr)))
    subsets = {"ALL": seeds, "row": [k for k in seeds if by["base"][k]["row_used"]],
               "pulse": [k for k in seeds if not by["base"][k]["row_used"]]}
    for kind in ("single", "composite", "endgame"):
        ks = [k for k in seeds if by["base"][k]["kind"] == kind]
        if ks and len(ks) < len(seeds):
            subsets[kind] = ks
    comps = [(nm, "base") for nm in names if nm != "base"]
    comps += [("cand", nm) for nm in names if nm not in ("base", "cand")]
    for a, b in comps:
        for lab, ks in subsets.items():
            if len(ks) < 2:
                continue
            m, se, d = pair(by, a, b, ks)
            mv, _, dv = pair(by, a, b, ks, "min_v")
            ms, _, dsoc = pair(by, a, b, ks, "soc")
            mp, _, _ = pair(by, a, b, ks, "pace")
            me, _, _ = pair(by, a, b, ks, "energy")
            print("  %-7s - %-7s [%-9s n %4d] %+.4f +- %.4f (%.1f SE) | differ %4d worst %+.2f best %+.2f | pace %+.3f energy %+.3f | dminV mean %+.3f worst %+.2f (<-1V: %d) | dSoC mean %+.2f" % (
                a, b, lab, len(ks), m, se, m / se if se > 0 else 0.0, int((np.abs(d) > 1e-6).sum()), d.min(), d.max(),
                mp, me, mv, dv.min(), int((dv < -1.0).sum()), ms))
