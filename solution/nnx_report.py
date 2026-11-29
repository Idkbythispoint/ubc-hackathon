"""nnx_report.py <eval1.json> [eval2.json ...] - merge nnx_eval.py outputs (same stints / human seeds) and print, per
model and level: mean +- SE, gate-failure runs, lowest bus voltage, paired difference vs the first entry (all runs, and
only runs where both passed the gates).  Human-in-the-loop harness, NOT the official score."""
import sys, json
import numpy as np

rows = []
for f in sys.argv[1:]:
    d = json.load(open(f))
    for r in d["rows"]:
        r = dict(r); r["model"] = d["model"]
        rows.append(r)
seen = set(); uniq = []
for r in rows:
    k = (r["model"], r["name"], r["level"], r["stint"], r["hseed"])
    if k not in seen:
        seen.add(k); uniq.append(r)
rows = uniq
models = []
for r in rows:
    if r["model"] not in models:
        models.append(r["model"])


def se(x):
    return x.std(ddof=1) / np.sqrt(len(x)) if len(x) > 1 else 0.0


for m in models:
    R = [r for r in rows if r["model"] == m]
    names = []
    for r in R:
        if r["name"] not in names:
            names.append(r["name"])
    names.sort(key=lambda n: (n != "teacher", n))
    levels = [lv for lv in ("perfect", "good", "typical", "tired") if any(r["level"] == lv for r in R)]
    s = sorted(set(r["stint"] for r in R))
    print("## %s  stints %d-%d" % (m, s[0], s[-1]))
    print("| level | net | n | mean +- SE | fail runs | min V | paired vs teacher (all) | paired, both pass |")
    print("|---|---|---|---|---|---|---|---|")
    for lv in levels:
        base = {(r["stint"], r["hseed"]): r for r in R if r["name"] == names[0] and r["level"] == lv}
        for nm in names:
            D = {(r["stint"], r["hseed"]): r for r in R if r["name"] == nm and r["level"] == lv}
            keys = sorted(set(D) & set(base))
            if not keys:
                continue
            v = np.array([D[k]["total"] for k in keys])
            nf = sum(1 for k in keys if D[k]["fails"])
            mv = min(D[k]["min_v"] for k in keys)
            if nm == names[0]:
                p1 = p2 = ""
            else:
                d1 = np.array([D[k]["total"] - base[k]["total"] for k in keys])
                kp = [k for k in keys if not D[k]["fails"] and not base[k]["fails"]]
                d2 = np.array([D[k]["total"] - base[k]["total"] for k in kp])
                p1 = "%+.3f +- %.3f" % (d1.mean(), se(d1))
                p2 = "%+.3f +- %.3f (n %d)" % (d2.mean(), se(d2), len(kp))
            print("| %s | %s | %d | %.3f +- %.3f | %d | %.1f | %s | %s |" % (lv, nm, len(keys), v.mean(), se(v), nf, mv, p1, p2))
    print()
