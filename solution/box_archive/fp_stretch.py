"""Per-stretch view of the cue on one public file: free rows (driver already off the throttle) and how the pulse sits."""
import sys, numpy as np
import fastsim as fs, harness as h
track = fs.load_track()
dnb_t = np.array(track.dnb)
name = sys.argv[1]; lap_show = int(sys.argv[2])
sc = [s for s in fs.load_public() if s.name.startswith(name)][0]
m = h.fresh()
st = fs.run(sc, track, step_fn=m.step, record=True)
cue = st["rec"]["cue"].astype(int)
lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1)
d = dnb_t[ti]; brk = np.array(sc.brk); thr = np.array(sc.thr); lap = np.array(sc.lap)
win = (d >= 10) & (d <= 85) & (brk == 0)
free = (thr <= 5) | (brk > 1)
# stretches: maximal runs with d <= 90
instr = d <= 90
edges = np.flatnonzero(np.diff(np.r_[0, instr.astype(int), 0]))
S = list(zip(edges[::2], edges[1::2]))
tot = dict(n=0, nocue=0, freewin=0, freewin_cued=0, freewin_in_nocue=0)
for a, b in S:
    fw = (win & free)[a:b].sum(); c = cue[a:b]
    tot["n"] += 1; tot["freewin"] += fw; tot["freewin_cued"] += (c[(win & free)[a:b]]).sum()
    if c.sum() == 0:
        tot["nocue"] += 1; tot["freewin_in_nocue"] += fw
    if lap[a] == lap_show:
        sw = np.abs(np.diff(np.r_[0, c, 0])).sum()
        s = "".join(("B" if brk[i] > 1 else "b" if brk[i] > 0 else "-" if thr[i] <= 5 else "T") if not cue[i] else
                    ("X" if brk[i] > 0 else "f" if thr[i] <= 5 else "C") for i in range(a, b))
        print("lap %d stretch %4.0f-%4.0f m rows %3d win %3d free-win %3d switches %d\n   %s" % (lap[a], lapd[a], lapd[b - 1], b - a, win[a:b].sum(), fw, sw, s))
        print("   d: %s" % " ".join("%.0f" % x for x in d[a:b:8]))
print(tot)
print("legend: T throttle no cue, - off-throttle no cue, b/B brake no cue | C cue on throttle (costs time), f cue off-throttle (free), X cue while brake>0")
