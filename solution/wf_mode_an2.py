"""Offline evaluation of entry rules on wf_mode_entry json: V(k) interpolated in k."""
import json, sys, numpy as np
R = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "wf_mode_entry_350000_120.json"))
K = [1, 3, 5, 7, 9, 11, 13, 15, 17]
def Vat(r, k):
    P = r["p"]["tot"]
    if k is None or k > 22: return 0.0
    if k <= 1: return r["sw"]["1"]["tot"] - P
    if k >= 17:
        v17 = r["sw"]["17"]["tot"] - P
        return v17 * (22 - k) / 5.0 if v17 > 0 else v17  # crude beyond 17
    for i in range(len(K) - 1):
        if K[i] <= k <= K[i + 1]:
            a = r["sw"][str(K[i])]["tot"] - P; b = r["sw"][str(K[i + 1])]["tot"] - P
            w = (k - K[i]) / (K[i + 1] - K[i]); return a + w * (b - a)
# regret breakdown of the default
reg = {"wrong": 0, "never": 0, "late": 0, "ok": 0}; cnt = {k: 0 for k in reg}
for r in R:
    P = r["p"]["tot"]; D = r["d"]["tot"] - P
    best = max(0.0, max(r["sw"][str(k)]["tot"] - P for k in K))
    g = best - D
    b = r["d"]["base"]
    cat = "wrong" if (b >= 25 and r["entry"]) else "never" if (b < 25 and not r["entry"]) else "late" if (r["entry"] and r["entry"] > 2) else "ok"
    reg[cat] += g; cnt[cat] += 1
print("regret of default by category (points summed, n):", {k: (round(v, 1), cnt[k]) for k, v in reg.items()}, "per stint %.3f" % (sum(reg.values()) / len(R)))
def rule_eval(f):
    tot = 0.0
    for r in R:
        e = None
        for x in r["plaps"]:
            L = x["L"]
            if x["proj"] is None or L < 2: continue
            if f(L, x):
                e = L; break
        tot += Vat(r, e)
    return tot / len(R)
D = np.mean([r["d"]["tot"] - r["p"]["tot"] for r in R])
print("default (actual) mean V %.3f" % D)
# pure projection threshold rule (no confirmation), thr = 25.2 + a + b*laps_left
for a in (0.0, 1.0, 2.0, 3.0):
    row = []
    for b in (0.0, 0.05, 0.1, 0.15, 0.2, 0.3):
        row.append(rule_eval(lambda L, x, a=a, b=b: x["proj"] < 25.2 + a + b * (23 - L) and (23 - L) >= 7))
    print("a %.1f: " % a + " ".join("%.3f" % v for v in row))
