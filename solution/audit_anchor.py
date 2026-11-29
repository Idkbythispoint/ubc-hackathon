"""audit_anchor.py <ds prefix> [grid rows] - hindsight ceiling on pulse stints (energy scores nothing there) for cue plans
with ZERO chatter events, using the free switches on rows beyond 90 m (test.py 237-245):
  single : one interval per approach (as hind_pulse.py; an interval ending at the approach's last row has a free OFF)
  pair   : additionally, a block whose ON is on the far row just before the approach + a block ending at the approach end
           (OFF on the far row after it): two blocks, two counted switches.
Exact local dynamics of test.py for each candidate (like hind_pulse.py), selection by a linearised F1 credit minus a
time price lam (grid), then the whole file is scored exactly with fastsim (= test.py)."""
import sys, numpy as np
import fastsim as fs, harness as h
from fastsim import DT_S, VEH_MASS_KG, RHO_AIR, CDA, CRR, G
track = fs.load_track(); dnb_t = np.array(track.dnb); grade_t = np.array(track.grade)
name = sys.argv[1]; GR = int(sys.argv[2]) if len(sys.argv) > 2 else 2
sc = [s for s in fs.load_public() if s.name.startswith(name)][0]; n = sc.n
lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1)
d = dnb_t[ti]; grade = grade_t[ti]; brk = np.array(sc.brk); thr = np.array(sc.thr); ref = np.array(sc.speed) / 3.6
win = (d >= 10) & (d <= 85) & (brk == 0); W = int(win.sum())
f_roll = CRR * VEH_MASS_KG * G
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
def blocks_from(a, b0):
    """all blocks [a, b) for b in (a, b0] on the grid: arrays b, tp, fp, sec"""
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
            out.append((j + 1, cw[j + 1] - cw[a], cn[j + 1] - cn[a], ex + tail(v, j + 1)))
    return np.array(out)
cand = []
for a0, b0 in S:
    if a0 == 0 or b0 >= n:          # stint start / end: skip (no far row on that side)
        cand.append(None); continue
    inter = []
    for a in range(a0, b0, GR):
        B = blocks_from(a, b0)
        inter.append(np.c_[np.full(len(B), a), B])
    inter = np.vstack(inter)                       # a, b, tp, fp, sec
    st = blocks_from(a0 - 1, b0); st = np.c_[np.full(len(st), a0 - 1), st]       # start-anchored, ON on far row a0-1
    en = inter[inter[:, 1] == b0]                  # end-anchored (OFF on far row b0)
    cand.append((inter, st, en))
print("%s: %d approaches, window rows %d" % (sc.name, len(S), W))
base = fs.baseline(sc, track)
m = h.fresh(); st0 = fs.run(sc, track, step_fn=m.step, record=True); r0 = fs.score(sc, track, st0, base=base); cue0 = st0["rec"]["cue"].astype(int)
print("submission: total %.2f f1 %.3f chatter %.2f dt %+.2f TP %d FP %d" % (r0["total"], r0["f1"], r0["chatter"], r0["dt"], ((cue0 == 1) & win).sum(), ((cue0 == 1) & ~win).sum()))
def plan(lam, A, B, pairs):
    cues = np.zeros(n, dtype=int); npair = 0; T = 0.0
    for (a0, b0), c in zip(S, cand):
        if c is None:
            continue
        inter, st, en = c
        val = A * inter[:, 2] - B * inter[:, 3] - lam * inter[:, 4]
        k = int(np.argmax(val)); best = (val[k], [(inter[k, 0], inter[k, 1])], inter[k, 4])
        vs0 = A * st[:, 2] - B * st[:, 3] - lam * st[:, 4]; q0 = int(np.argmax(vs0))
        if vs0[q0] > best[0]:
            best = (vs0[q0], [(st[q0, 0], st[q0, 1])], st[q0, 4])      # start-anchored single (one counted switch)
        if pairs and len(en) and len(st):
            vs = A * st[:, 2] - B * st[:, 3] - lam * st[:, 4]
            ve = A * en[:, 2] - B * en[:, 3] - lam * en[:, 4]
            # pair: start block [a0-1, b1) and end block [a2, b0) with b1 + 1 <= a2 (a real gap: cue off at least one row)
            order = np.argsort(en[:, 0]); ea = en[order, 0]; ev = ve[order]
            suf = np.maximum.accumulate(ev[::-1])[::-1]; sarg = np.zeros(len(ev), dtype=int); bi = len(ev) - 1
            for q in range(len(ev) - 1, -1, -1):
                if ev[q] >= ev[bi]:
                    bi = q
                sarg[q] = bi
            for q in range(len(st)):
                p = np.searchsorted(ea, st[q, 1] + 1)
                if p < len(ea) and vs[q] + suf[p] > best[0]:
                    best = (vs[q] + suf[p], [(st[q, 0], st[q, 1]), (ea[sarg[p]], b0)], st[q, 4] + en[order][sarg[p], 4])
        if best[0] > 0:
            for a, b in best[1]:
                cues[int(a):int(b)] = 1
            npair += len(best[1]) == 2; T += best[2]
    return cues, npair, T
for pairs in (False, True):
    best = None
    for lam in [3.0 * 1.04 ** k for k in range(60)]:
        tp, fp = 2400, 900
        for it in range(2):
            D = tp + fp + W; A = 7.0 * 2.0 * (fp + W) / D ** 2 * 100; B = 7.0 * 2.0 * tp / D ** 2 * 100
            cues, npair, T = plan(lam, A, B, pairs)
            tp, fp = ((cues == 1) & win).sum(), ((cues == 1) & ~win).sum()
        r = fs.score(sc, track, fs.run(sc, track, cues=cues), base=base)
        tag = ""
        if best is None or r["total"] > best[0]["total"]:
            best = (r, lam); tag = " *"; np.save("runs_local/audit_anchor_%s_%s.npy" % (name, "pair" if pairs else "single"), cues)
        if r["dt"] < 2.6 or r["dt"] > 3.2: continue
        print("  %-6s lam %.2f: total %.2f pace %.2f en %.2f ch %.2f f1 %.3f events %d dt %+.2f (est %.2f) TP %d FP %d pairs %d%s" % (
            "pair" if pairs else "single", lam, r["total"], r["pace"], r["energy"], r["chatter"], r["f1"], r["events"], r["dt"], T, tp, fp, npair, tag))
    print("best %s: %.2f at lam %.1f" % ("pair" if pairs else "single", best[0]["total"], best[1]))
