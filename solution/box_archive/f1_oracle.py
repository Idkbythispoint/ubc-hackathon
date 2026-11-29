"""How much spatial-F1 is on the table?  Take the policy's own cue trace and add cue rows that have
NO physical effect (driver off throttle or braking), in ways that add no cue switches."""
import numpy as np
import fastsim as fs, harness as h
track = fs.load_track(); pub = fs.load_public()
W = [1, 1, 1.2, 1.2, 1.1]
def trace(sc):
    m = h.fresh(); cues = []
    def step(tel, trk):
        o = m.step(tel, trk); cues.append(o["lift_cue"]); return o
    fs.run(sc, track, step_fn=step)
    return np.array(cues)
tot = {}
for sc, w in zip(pub, W):
    c0 = trace(sc); n = sc.n
    thr = np.array(sc.thr); brk = np.array(sc.brk)
    dnb = np.array([track.dnb[min(track.n - 1, max(0, int(round(x))))] for x in sc.lapd])
    noeff = (thr <= 5.0) | (brk > 1.0)          # cue changes nothing on these rows
    win = (dnb >= 10) & (dnb <= 85) & (brk == 0)
    variants = {"policy": c0}
    # A: extend every pulse forward through no-effect rows
    a = c0.copy()
    for i in range(1, n):
        if a[i - 1] and not a[i] and noeff[i]: a[i] = 1
    variants["fwd"] = a
    # B: also backward
    b = a.copy()
    for i in range(n - 2, -1, -1):
        if b[i + 1] and not b[i] and noeff[i]: b[i] = 1
    variants["fwd+back"] = b
    # C: cue on every no-effect row (ignores chatter) - upper bound of the free rows
    variants["all-free"] = np.maximum(c0, noeff.astype(int))
    # D: cue on every no-effect row inside the window only
    variants["all-free-win"] = np.maximum(c0, (noeff & win).astype(int))
    line = "%-17s win rows %.0f%% of all, free share of win %.0f%% |" % (sc.name, 100 * win.mean(), 100 * (win & (thr <= 5)).sum() / win.sum())
    for k, c in variants.items():
        r = fs.score(sc, track, fs.run(sc, track, cues=c.tolist()))
        line += " %s %.2f (f1 %.2f ch %.2f)" % (k, r["total"], r["f1"], r["chatter"])
        tot[k] = tot.get(k, 0) + r["total"] * w
    print(line)
print({k: round(v / 5.5, 2) for k, v in tot.items()})
