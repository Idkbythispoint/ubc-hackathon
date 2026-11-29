"""Hindsight ceiling for pulse stints: ONE cue interval per chatter stretch, chosen with full knowledge of the file.
Each candidate interval is simulated locally (exact dynamics of test.py), the interval per stretch that maximises
  credit*(TP - kappa*FP) - lam*seconds
is taken, the whole file is then scored exactly with the fast simulator.  Usage: hind_pulse.py <ds prefix> [grid]"""
import sys, numpy as np
import fastsim as fs, harness as h
from fastsim import DT_S, VEH_MASS_KG, RHO_AIR, CDA, CRR, G
track = fs.load_track()
dnb_t = np.array(track.dnb); grade_t = np.array(track.grade)
name = sys.argv[1]; GR = int(sys.argv[2]) if len(sys.argv) > 2 else 3
sc = [s for s in fs.load_public() if s.name.startswith(name)][0]
n = sc.n
lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1)
d = dnb_t[ti]; grade = grade_t[ti]; brk = np.array(sc.brk); thr = np.array(sc.thr); ref = np.array(sc.speed) / 3.6
win = (d >= 10) & (d <= 85) & (brk == 0)
f_roll = CRR * VEH_MASS_KG * G
# baseline speed trace (no cue)
vb = np.zeros(n); v = ref[0]
for i in range(n):
    v = ref[i] if brk[i] > 1.0 else 0.75 * v + 0.25 * ref[i]
    vb[i] = v
def tl(v, r):
    q = v / (r if r > 1.0 else 1.0)
    return DT_S / (0.75 if q < 0.75 else 1.10 if q > 1.10 else q)
tb = np.array([tl(vb[i], ref[i]) for i in range(n)])
dE = np.array(sc.dE)
def cat(v, r):
    return min(12.0, VEH_MASS_KG * v * max(0.0, r - v) / DT_S / 1000.0) * 0.15 * DT_S / 3600.0
cb = np.array([0.0 if brk[i] > 1.0 else cat(vb[i], ref[i]) for i in range(n)])   # baseline catch-up energy per row
def tail(v, j, end):
    """extra seconds and extra kWh after the cue stops at row j (v = speed entering row j)"""
    ex = 0.0; ee = 0.0
    for k in range(j, min(end, j + 60)):
        if brk[k] > 1.0:
            break
        v = 0.75 * v + 0.25 * ref[k]
        ex += tl(v, ref[k]) - tb[k]
        ee += cat(v, ref[k]) - cb[k]
        if abs(v - vb[k]) < 0.01:
            break
    return ex, ee
instr = d <= 90
edges = np.flatnonzero(np.diff(np.r_[0, instr.astype(int), 0]))
S = list(zip(edges[::2], edges[1::2]))
cwin = np.r_[0, np.cumsum(win)]; cnw = np.r_[0, np.cumsum(~win)]
cands = []   # per stretch: arrays (a, b, tp, fp, dt)
for a0, b0 in S:
    out = []
    for a in range(a0, b0, GR):
        v = vb[a - 1] if a > 0 else ref[0]
        ex = 0.0; sv = 0.0
        for j in range(a, b0):
            # cue on at row j
            if brk[j] > 1.0:
                v = ref[j]
            elif thr[j] > 5.0:
                v = max(1.0, v - (0.5 * RHO_AIR * CDA * v * v + f_roll + VEH_MASS_KG * G * grade[j] / 100.0) / VEH_MASS_KG * DT_S)
                sv += dE[j] + cb[j] - 0.15 * DT_S / 3600.0
            else:
                v = 0.75 * v + 0.25 * ref[j]
                sv -= cat(v, ref[j]) - cb[j]
            ex += tl(v, ref[j]) - tb[j]
            if (j + 1 - a0) % GR == 0 or j + 1 == b0:
                tx, te = tail(v, j + 1, n)
                out.append((a, j + 1, cwin[j + 1] - cwin[a], cnw[j + 1] - cnw[a], ex + tx, (sv - te) / fs.PACK_CAPACITY_KWH * 100.0 * (fs.TOTAL_LAPS / float(sc.logged_laps))))
    cands.append(np.array(out))
print("%s: %d stretches, %d candidates" % (sc.name, len(S), sum(len(c) for c in cands)))
base = fs.baseline(sc, track)
m = h.fresh(); r0 = fs.score(sc, track, fs.run(sc, track, step_fn=m.step), base=base)
print("policy: total %.2f pace %.2f f1 %.2f chatter %.2f dt %+.2f" % (r0["total"], r0["pace"], r0["f1"], r0["chatter"], r0["dt"]))
MU = [float(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else [0.0]
LAM = [float(x) for x in sys.argv[4].split(",")] if len(sys.argv) > 4 else [0.2, 0.3, 0.45, 0.7]
CT = 9e-4; best = None
for mu in MU:
    for kappa in (0.3,):
        for lam in LAM:   # points per second
            cues = [0] * n; TP = FP = 0; T = 0.0; E = 0.0
            for c in cands:
                val = mu * c[:, 5] + CT * (c[:, 2] - kappa * c[:, 3]) - lam * c[:, 4]
                k = int(np.argmax(val))
                if val[k] > 0:
                    a, b = int(c[k, 0]), int(c[k, 1])
                    for i in range(a, b): cues[i] = 1
                    TP += c[k, 2]; FP += c[k, 3]; T += c[k, 4]; E += c[k, 5]
            r = fs.score(sc, track, fs.run(sc, track, cues=cues), base=base)
            tag = ""
            if best is None or r["total"] > best[0]:
                best = (r["total"], mu, lam); tag = " *"; np.save("wf_pulse_hind_cues_%s.npy" % name, np.array(cues))
            print("mu %.2f lam %.2f: total %.2f pace %.2f energy %.2f f1 %.2f chatter %.2f dt %+.2f (est %+.2f) soc %.1f->%.1f (est gain %.1f) fails %s%s" % (
                mu, lam, r["total"], r["pace"], r["energy"], r["f1"], r["chatter"], r["dt"], T, r["base_soc"], r["soc"], E, r["fails"], tag))
print("best", best)
