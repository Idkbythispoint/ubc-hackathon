"""nn_compare.py <evalA.json> <evalB.json>   paired B - A on the generated stints of two nn_eval runs (same seeds)."""
import sys, json
import numpy as np

A = json.load(open(sys.argv[1])); B = json.load(open(sys.argv[2]))
ra = {r["seed"]: r for r in A["rows"] if r["seed"] >= 0}
rb = {r["seed"]: r for r in B["rows"] if r["seed"] >= 0}
ks = sorted(set(ra) & set(rb))
for lab, sel in (("all", ks), ("low-charge base_soc<0", [k for k in ks if ra[k]["base_soc"] < 0]),
                 ("base_soc>=0", [k for k in ks if ra[k]["base_soc"] >= 0])):
    d = np.array([rb[k]["total"] - ra[k]["total"] for k in sel])
    comp = " ".join("%s %+.3f" % (c, np.mean([rb[k][c] - ra[k][c] for k in sel])) for c in ("pace", "energy", "chatter", "f1", "dt"))
    print("%-22s n %3d  B-A %+.4f +- %.4f  (B better %d, worse %d)  %s" % (lab, len(sel), d.mean(), d.std(ddof=1) / len(d) ** 0.5,
          int((d > 1e-6).sum()), int((d < -1e-6).sum()), comp))
