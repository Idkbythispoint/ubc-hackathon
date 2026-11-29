"""wf_pulse_cmp2.py <ds> <laps> [cfg json]: wf_pulse_cmp.py with a cfg (cue patterns of policy vs hindsight)."""
import sys, numpy as np
import fastsim as fs, harness as h
track = fs.load_track(); dnb_t = np.array(track.dnb)
name = sys.argv[1]; laps = [int(x) for x in sys.argv[2].split(",")]; import json; cfg = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
sc = [s for s in fs.load_public() if s.name.startswith(name)][0]
m = h.fresh(**cfg); st = fs.run(sc, track, step_fn=m.step, record=True)
pc = st["rec"]["cue"].astype(int); hc = np.load("wf_pulse_hind_cues_%s.npy" % name)
lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1)
d = dnb_t[ti]; brk = np.array(sc.brk); thr = np.array(sc.thr); lap = np.array(sc.lap)
win = (d >= 10) & (d <= 85) & (brk == 0)
instr = d <= 90; edges = np.flatnonzero(np.diff(np.r_[0, instr.astype(int), 0])); S = list(zip(edges[::2], edges[1::2]))
def pat(c, a, b):
    return "".join(("B" if brk[i] > 1 else "b" if brk[i] > 0 else "-" if thr[i] <= 5 else "T") if not c[i] else
                   ("X" if brk[i] > 0 else "f" if thr[i] <= 5 else "C") for i in range(a, b))
for a, b in S:
    if lap[a] in laps:
        print("lap %d stretch %4.0f m" % (lap[a], lapd[a]))
        print("  win  " + "".join("w" if win[i] else "." for i in range(a, b)))
        print("  pol  " + pat(pc, a, b)); print("  hind " + pat(hc, a, b))
for nm, c in (("policy", pc), ("hindsight", hc)):
    tp = ((c == 1) & win).sum(); fp = ((c == 1) & ~win).sum()
    print("%s: TP %d (free %d, paid %d) FP %d (brake %d)" % (nm, tp, ((c == 1) & win & (thr <= 5)).sum(), ((c == 1) & win & (thr > 5)).sum(), fp, ((c == 1) & (brk > 0)).sum()))
