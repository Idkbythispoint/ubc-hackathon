"""wf_verify_mode0_an4.py <json>: skeptic checks of the mode-entry regret finding.
(1) late-entry regret split by the highest pulse-run projection seen before the entry lap
    (band <= 31 vs a real pace change from > 31);
(2) default entry rule + an extra band rule: also enter at lap L >= 2 when worst projection < T,
    evaluated with the interpolated V(k) of wf_mode_an2, paired SE over stints;
(3) composition of the 24-31 % band at laps 2-6: short (base < 25) vs long stints."""
import json, sys, numpy as np
sys.argv = [sys.argv[0]] + sys.argv[1:]
from wf_mode_an3 import entry_rule
from wf_mode_an2 import Vat, K
R = json.load(open(sys.argv[1]))
PACK = 5.04

# (1) late-entry split
band = [0.0, 0]; change = [0.0, 0]
for r in R:
    P = r["p"]["tot"]; D = r["d"]["tot"] - P; b = r["d"]["base"]
    if not (r["entry"] and r["entry"] > 2 and not b >= 25):
        continue
    best = max(0.0, max(r["sw"][str(k)]["tot"] - P for k in K))
    pre = [x["proj"] for x in r["plaps"] if x["proj"] is not None and 2 <= x["L"] < r["entry"]]
    mx = max(pre) if pre else -99
    g = band if mx <= 31.0 else change
    g[0] += best - D; g[1] += 1
print("late group: max proj before entry <= 31 (band): %.1f pts over %d; > 31 (pace change): %.1f pts over %d"
      % (band[0], band[1], change[0], change[1]))


def rule_band(r, T):
    e0 = entry_rule(r)
    for x in r["plaps"]:
        L = x["L"]; h = x["e"]
        if not h or x["proj"] is None or L < 2:
            continue
        if e0 is not None and L >= e0:
            break
        ll = max(1, 22 - (L - 1))
        if ll < 7:
            break
        e_rec = sum(h[-2:]) / len(h[-2:])
        base_now = x["proj"] + ll * e_rec / PACK * 100
        proj_l = base_now - ll * h[-1] / PACK * 100
        if max(x["proj"], proj_l) < T:
            return L
    return e0

print("band rule on top of the default (interpolated V, paired over %d stints):" % len(R))
for T in (26, 27, 28, 29, 30, 31, 32):
    d = np.array([Vat(r, rule_band(r, T)) - Vat(r, entry_rule(r)) for r in R])
    print("  T %d: mean %+.3f  SE %.3f  changed %d  (gains %d, losses %d)" % (
        T, d.mean(), d.std(ddof=1) / np.sqrt(len(d)), int((d != 0).sum()), int((d > 0).sum()), int((d < 0).sum())))

# (3) band composition
sh = lo = 0
for r in R:
    pj = [x["proj"] for x in r["plaps"] if x["proj"] is not None and 2 <= x["L"] <= 6]
    if pj and 24.0 <= min(pj) and max(pj) <= 31.0:
        if r["d"]["base"] < 25: sh += 1
        else: lo += 1
print("stints with proj in [24,31] on all laps 2-6: short %d, long %d" % (sh, lo))
