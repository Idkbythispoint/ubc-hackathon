"""Replicate the default entry rule offline from the pulse-run lap traces, then scan
a single-lap fast-entry rule: enter when proj_l < lim - X (X scanned)."""
import json, sys, numpy as np
from wf_mode_an2 import Vat
R = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "wf_mode_entry_350000_120.json"))
PACK = 5.04
def entry_rule(r, X=None, conf=2, clear=6.0):
    if r["entry"] == 1:
        return 1
    seen = 0
    for x in r["plaps"]:
        L = x["L"]; h = x["e"]
        if not h or x["proj"] is None: continue
        ll = max(1, 22 - (L - 1))
        e_rec = sum(h[-2:]) / len(h[-2:])
        base_now = x["proj"] + ll * e_rec / PACK * 100
        proj = x["proj"]; proj_l = base_now - ll * h[-1] / PACK * 100
        worst = max(proj, proj_l)
        lim = 25.2 + 0.02 * ll
        definite = base_now - ll * 1.6 < 24.5
        late = ll < 7
        want = worst < lim and not late
        seen = seen + 1 if want else 0
        if want and (seen >= conf or worst < lim - clear):
            return L
        if definite and not late:
            return L
        if X is not None and not late and proj_l < lim - X:
            return L
    return None
ok = sum(1 for r in R if entry_rule(r) == r["entry"])
print("replicated entry lap on %d of %d stints" % (ok, len(R)))
for r in R:
    e = entry_rule(r)
    if e != r["entry"]:
        print("  mismatch", r["seed"], "actual", r["entry"], "replica", e)
Dact = np.mean([r["d"]["tot"] - r["p"]["tot"] for r in R])
Drep = np.mean([Vat(r, entry_rule(r)) for r in R])
print("actual mean V %.3f, replica mean V (interpolated) %.3f" % (Dact, Drep))
for X in (6, 8, 10, 12, 15, 20, 25, 30):
    vals = []; diff = []
    for r in R:
        e0 = entry_rule(r); e1 = entry_rule(r, X=X)
        if e0 != e1:
            diff.append((r["seed"], r["d"]["base"], e0, e1, Vat(r, e1) - Vat(r, e0)))
        vals.append(Vat(r, e1) - Vat(r, e0))
    print("X %4.1f: mean dV %+.3f, changed %d: %s" % (X, np.mean(vals), len(diff), " ".join("%d(b%.0f,%s->%s,%+.1f)" % d for d in diff)))
