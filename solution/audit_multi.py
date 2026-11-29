"""audit_multi.py <ds prefix> [grid rows] [max blocks] ['<json switch costs, points per event>'] - hindsight ceiling on pulse
stints (energy scores nothing there) for up to K cue blocks per approach.  Each candidate block is simulated with the
exact local dynamics of test.py (as hind_pulse.py) from the no-cue speed; a block may start on the far row just before the
approach (free ON) and one ending at the approach end has a free OFF (test.py 237-245).  Per approach, a DP over blocks
maximises  A*TP - B*FP - lam*seconds - c*max(0, counted switches - 2)  (A, B: linearised 7*F1, re-linearised).
lam is gridded; each plan is scored exactly with fastsim (= test.py).  Best plan saved to runs_local/."""
import sys, json, numpy as np
import fastsim as fs, harness as h
from fastsim import DT_S, VEH_MASS_KG, RHO_AIR, CDA, CRR, G
track = fs.load_track(); dnb_t = np.array(track.dnb); grade_t = np.array(track.grade)
name = sys.argv[1]; GR = int(sys.argv[2]) if len(sys.argv) > 2 else 3; KMAX = int(sys.argv[3]) if len(sys.argv) > 3 else 3
CS = json.loads(sys.argv[4]) if len(sys.argv) > 4 else [0.045]
sc = [s for s in fs.load_public() if s.name.startswith(name)][0]; n = sc.n
lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1)
d = dnb_t[ti]; grade = grade_t[ti]; brk = np.array(sc.brk); thr = np.array(sc.thr); ref = np.array(sc.speed) / 3.6
win = (d >= 10) & (d <= 85) & (brk == 0); W = int(win.sum()); f_roll = CRR * VEH_MASS_KG * G
vb = np.zeros(n); v = ref[0]
for i in range(n):
    v = ref[i] if brk[i] > 1.0 else 0.75 * v + 0.25 * ref[i]; vb[i] = v
def tl(v, r):
    q = v / (r if r > 1.0 else 1.0)
    return DT_S / (0.75 if q < 0.75 else 1.10 if q > 1.10 else q)
tb = np.array([tl(vb[i], ref[i]) for i in range(n)])
def tail(v, j):
    ex = 0.0
    for k in range(j, min(n, j + 80)):
        if brk[k] > 1.0:
            break
        v = 0.75 * v + 0.25 * ref[k]; ex += tl(v, ref[k]) - tb[k]
        if abs(v - vb[k]) < 0.005:
            break
    return ex
instr = d <= 90; e = np.flatnonzero(np.diff(np.r_[0, instr.astype(int), 0])); S = list(zip(e[::2], e[1::2]))
cw = np.r_[0, np.cumsum(win)]; cn = np.r_[0, np.cumsum(~win)]
def blocks_from(a, b0, sw_on):
    v = vb[a - 1] if a > 0 else ref[0]; ex = 0.0; out = []
    for j in range(a, b0):
        if brk[j] > 1.0:
            v = ref[j]
        elif thr[j] > 5.0:
            v = max(1.0, v - (0.5 * RHO_AIR * CDA * v * v + f_roll + VEH_MASS_KG * G * grade[j] / 100.0) / VEH_MASS_KG * DT_S)
        else:
            v = 0.75 * v + 0.25 * ref[j]
        ex += tl(v, ref[j]) - tb[j]
        if (j + 1 - a) % GR == 0 or j + 1 == b0:
            out.append((a, j + 1, cw[j + 1] - cw[a], cn[j + 1] - cn[a], ex + tail(v, j + 1), sw_on + (0 if j + 1 == b0 else 1)))
    return out
cand = []
for a0, b0 in S:
    if a0 == 0 or b0 >= n:
        cand.append(None); continue
    rows = blocks_from(a0 - 1, b0, 0)
    for a in range(a0, b0, GR):
        rows += blocks_from(a, b0, 1)
    cand.append(np.array(rows))                    # a, b, tp, fp, sec, counted switches
print("%s: %d approaches, %d candidate blocks" % (sc.name, len(S), sum(len(c) for c in cand if c is not None)))
NEG = -1e18
def best_plan(c, a0, b0, A, B, lam, cost, kmax):
    """DP over blocks sorted by start; state = counted switches (0..2*kmax).  Returns chosen blocks."""
    val = A * c[:, 2] - B * c[:, 3] - lam * c[:, 4]
    L = b0 - a0 + 2; off = a0 - 1                  # positions a0-1 .. b0
    ns = 2 * kmax + 1
    end_best = np.full((ns, kmax + 1, L + 1), NEG); end_arg = {}
    run = np.full((ns, kmax + 1), NEG); run[0, 0] = 0.0; run_arg = {(0, 0): None}; ptr = 0
    order = np.argsort(c[:, 0], kind="stable")
    best = (0.0, [])
    for idx in order:
        a, b = int(c[idx, 0]), int(c[idx, 1]); s_i = int(c[idx, 5])
        # bring the running prefix max up to position a-1 (blocks ending at or before a-1, i.e. cue off on row a-1 at least)
        while ptr <= a - 1 - off:
            for s in range(ns):
                for k in range(kmax + 1):
                    if end_best[s, k, ptr] > run[s, k]:
                        run[s, k] = end_best[s, k, ptr]; run_arg[(s, k)] = end_arg[(s, k, ptr)]
            ptr += 1
        for s in range(ns - s_i):
            for k in range(kmax):
                if run[s, k] <= NEG / 2:
                    continue
                t = run[s, k] + val[idx]; s2 = s + s_i; p = b - off
                if t > end_best[s2, k + 1, p]:
                    end_best[s2, k + 1, p] = t; end_arg[(s2, k + 1, p)] = (idx, run_arg[(s, k)])
                tot = t - cost * max(0, s2 - 2)
                if tot > best[0]:
                    best = (tot, (idx, run_arg[(s, k)]))
    blocks = []; node = best[1] if best[1] else None
    while node:
        blocks.append(node[0]); node = node[1]
    return best[0], blocks
base = fs.baseline(sc, track)
m = h.fresh(); st0 = fs.run(sc, track, step_fn=m.step, record=True); r0 = fs.score(sc, track, st0, base=base); cue0 = st0["rec"]["cue"].astype(int)
print("submission: total %.3f f1 %.3f chatter %.2f dt %+.2f TP %d FP %d" % (r0["total"], r0["f1"], r0["chatter"], r0["dt"], ((cue0 == 1) & win).sum(), ((cue0 == 1) & ~win).sum()))
for K in range(1, KMAX + 1):
    for cost_pts in CS:
        best = None
        for lam in [6.0 * 1.05 ** k for k in range(36)]:
            tp, fp = 2400, 900
            for it in range(2):
                D = tp + fp + W; A = 1400.0 * (fp + W) / D ** 2; B = 1400.0 * tp / D ** 2   # units: points / 100
                cues = np.zeros(n, dtype=int); T = 0.0; nb = 0
                for (a0, b0), c in zip(S, cand):
                    if c is None:
                        continue
                    v_, bl = best_plan(c, a0, b0, A, B, lam, cost_pts * 100.0, K)
                    for q in bl:
                        cues[int(c[q, 0]):int(c[q, 1])] = 1; T += c[q, 4]; nb += 1
                tp, fp = int(((cues == 1) & win).sum()), int(((cues == 1) & ~win).sum())
            r = fs.score(sc, track, fs.run(sc, track, cues=cues), base=base)
            if best is None or r["total"] > best[0]["total"]:
                best = (r, lam, T, nb, tp, fp); np.save("runs_local/audit_multi_%s_K%d_c%.3f.npy" % (name, K, cost_pts), cues)
        r, lam, T, nb, tp, fp = best
        print("K %d cost %.3f: best total %.3f (%+.3f) at lam %.2f | pace %.2f ch %.2f f1 %.3f events %d dt %+.2f (est %.2f) blocks %d TP %d FP %d" % (
            K, cost_pts, r["total"], r["total"] - r0["total"], lam, r["pace"], r["chatter"], r["f1"], r["events"], r["dt"], T, nb, tp, fp))
