"""pg_strata.py <paired_gen dump.json> [more dumps ...] - paired differences against the first variant,
split by how much time the reference left unused (row-mode stints with dt < 2.5 s / 2.5-3 s / > 3 s) and by
stint kind; also gate failures, energy-score losses, lowest voltage and final SoC changes."""
import sys, json, numpy as np
rows = []; V = None
for fn in sys.argv[1:]:
    d = json.load(open(fn)); V = V or list(d["variants"]); rows += d["rows"]
by = {nm: {r["seed"]: r for r in rows if r["name"] == nm} for nm in V}
b0 = by[V[0]]
print("stints %d | row-mode %d | reference: mean %.3f, row-mode dt<2.5: %d, 2.5-3: %d, >3: %d" % (
    len(b0), sum(r["row_used"] for r in b0.values()), np.mean([r["total"] for r in b0.values()]),
    sum(1 for r in b0.values() if r["row_used"] and r["dt"] < 2.5), sum(1 for r in b0.values() if r["row_used"] and 2.5 <= r["dt"] <= 3.0),
    sum(1 for r in b0.values() if r["row_used"] and r["dt"] > 3.0)))
sel = [("ALL", lambda r: True), ("pulse", lambda r: not r["row_used"]), ("row", lambda r: r["row_used"]),
       ("row dt<2.5", lambda r: r["row_used"] and r["dt"] < 2.5), ("row dt 2.5-3", lambda r: r["row_used"] and 2.5 <= r["dt"] <= 3.0),
       ("row dt>3", lambda r: r["row_used"] and r["dt"] > 3.0)]
for k in sorted({r["kind"] for r in b0.values()}):
    sel.append(("row/" + k, (lambda k: lambda r: r["row_used"] and r["kind"] == k)(k)))
for nm in V[1:]:
    rr = by[nm]
    print("%s: mean %.3f | fails %d (ref %d) | lowest V %.1f (ref %.1f) | lowest final SoC %.2f (ref %.2f) | stints with energy score down > 0.05: %d, up: %d" % (
        nm, np.mean([r["total"] for r in rr.values()]), sum(1 for r in rr.values() if r["fails"]), sum(1 for r in b0.values() if r["fails"]),
        min(r["min_v"] for r in rr.values()), min(r["min_v"] for r in b0.values()), min(r["soc"] for r in rr.values()), min(r["soc"] for r in b0.values()),
        sum(1 for k in b0 if rr[k]["energy"] < b0[k]["energy"] - 0.05), sum(1 for k in b0 if rr[k]["energy"] > b0[k]["energy"] + 0.05)))
    for lab, f in sel:
        ks = [k for k in b0 if f(b0[k])]
        if len(ks) < 2:
            continue
        d = np.array([rr[k]["total"] - b0[k]["total"] for k in ks])
        comp = " ".join("%s %+.3f" % (c, np.mean([rr[k][c] - b0[k][c] for k in ks])) for c in ("pace", "energy", "chatter", "f1", "dt", "soc"))
        print("   [%-13s n %4d] %+.4f +- %.4f (%4d differ, worst %+.2f, best %+.2f) | %s" % (
            lab, len(ks), d.mean(), d.std(ddof=1) / len(d) ** 0.5, int((np.abs(d) > 1e-6).sum()), d.min(), d.max(), comp))
