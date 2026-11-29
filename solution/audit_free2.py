"""audit_free2.py name - what the free-row hindsight plan (audit_free.py, switch cost x1) changes against the submission, by row type."""
import sys, numpy as np
import fastsim as fs, harness as h
from hind_blocks3 import viterbi_exact
track = fs.load_track(); dnb_t = np.array(track.dnb)
sc = [s for s in fs.load_public() if s.name.startswith(sys.argv[1])][0]
base = fs.baseline(sc, track)
m = h.fresh(); st = fs.run(sc, track, step_fn=m.step, record=True); cue0 = st["rec"]["cue"].astype(int)
lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1); d = dnb_t[ti]
thr = np.array(sc.thr); brk = np.array(sc.brk); acts = (thr > 5.0) & (brk <= 1.0)
win = (d >= 10) & (d <= 85) & (brk == 0); far = d > 90.0; W = int(win.sum())
cue = cue0.copy()
for it in range(6):
    tp = int(((cue == 1) & win).sum()); fp = int(((cue == 1) & ~win).sum()); D = tp + fp + W
    val = np.where(win, 14.0 * (fp + W) / D ** 2, -14.0 * tp / D ** 2)
    val = np.where(acts, np.where(cue0 == 1, 1e3, -1e3), val)
    cue = viterbi_exact(val, 8.0 / 176.0, far).astype(int)
cats = {"brake>1": brk > 1.0, "0<brake<=1": (brk > 0) & (brk <= 1.0) & ~acts, "free win": win & ~acts,
        "free d<10": (~acts) & (brk == 0) & (d < 10), "free 85<d<=90": (~acts) & (brk == 0) & (d > 85) & (d <= 90), "free d>90": (~acts) & (brk == 0) & far}
for k, mk in cats.items():
    print("%-14s rows %5d | lit sub %5d hind %5d | on->off %4d off->on %4d" % (k, mk.sum(), (mk & (cue0 == 1)).sum(), (mk & (cue == 1)).sum(),
          (mk & (cue0 == 1) & (cue == 0)).sum(), (mk & (cue0 == 0) & (cue == 1)).sum()))
for nm, c in (("sub", cue0), ("hind", cue)):
    print(nm, "TP", ((c == 1) & win).sum(), "FP", ((c == 1) & ~win).sum(), "W", W)
# where the changes sit: print a few stretches of lap 5
lap = np.array(sc.lap)
def pat(c, a, b):
    return "".join(("B" if brk[i] > 1 else "b" if brk[i] > 0 else "-" if thr[i] <= 5 else "T") if not c[i] else
                   ("X" if brk[i] > 0 else "f" if thr[i] <= 5 else "C") for i in range(a, b))
instr = d <= 90; e = np.flatnonzero(np.diff(np.r_[0, instr.astype(int), 0])); S = list(zip(e[::2], e[1::2]))
for a, b in S:
    if lap[a] in (5,) :
        print("lap %d stretch from %4.0f m" % (lap[a], lapd[a]))
        print("  win  " + "".join("w" if win[i] else "." for i in range(a, b)))
        print("  sub  " + pat(cue0, a, b)); print("  hind " + pat(cue, a, b))
