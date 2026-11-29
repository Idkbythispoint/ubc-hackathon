"""audit_where.py <ds prefix> <cue .npy> [laps] - where a saved cue plan sits against the submission (patterns per approach),
plus a histogram by track metre of acting rows where coasting keeps the car faster than the scorer's blend."""
import sys, numpy as np
import fastsim as fs, harness as h
from fastsim import DT_S, VEH_MASS_KG, RHO_AIR, CDA, CRR, G
track = fs.load_track(); dnb_t = np.array(track.dnb); grade_t = np.array(track.grade)
sc = [s for s in fs.load_public() if s.name.startswith(sys.argv[1])][0]; alt = np.load(sys.argv[2]).astype(int)
laps = [int(x) for x in sys.argv[3].split(",")] if len(sys.argv) > 3 else [5]
m = h.fresh(); st = fs.run(sc, track, step_fn=m.step, record=True); cue0 = st["rec"]["cue"].astype(int)
sa = fs.run(sc, track, cues=alt, record=True)
lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1); d = dnb_t[ti]; gr = grade_t[ti]
thr = np.array(sc.thr); brk = np.array(sc.brk); ref = np.array(sc.speed) / 3.6; lap = np.array(sc.lap)
win = (d >= 10) & (d <= 85) & (brk == 0)
def pat(c, a, b):
    return "".join(("B" if brk[i] > 1 else "b" if brk[i] > 0 else "-" if thr[i] <= 5 else "T") if not c[i] else
                   ("X" if brk[i] > 0 else "f" if thr[i] <= 5 else "C") for i in range(a, b))
instr = d <= 90; e = np.flatnonzero(np.diff(np.r_[0, instr.astype(int), 0])); S = list(zip(e[::2], e[1::2]))
for a, b in S:
    if lap[a] in laps:
        print("lap %d approach from %4.0f m" % (lap[a], lapd[a]))
        print("  win  " + "".join("w" if win[i] else "." for i in range(a, b)))
        print("  sub  " + pat(cue0, a, b)); print("  alt  " + pat(alt, a, b))
        print("  thr  " + "".join(str(min(9, int(thr[i] / 10))) for i in range(a, b)))
        print("  v-r  " + "".join("+" if sa["rec"]["v"][i] > ref[i] + 0.3 else "-" if sa["rec"]["v"][i] < ref[i] - 0.3 else "=" for i in range(a, b)))
# time per row comparison by metre bucket (alt vs never-cue), whole stint
base = fs.run(sc, track, cues=[0] * sc.n, record=True)
dtb = np.diff(np.r_[0, base["rec"]["time"]]); dta = np.diff(np.r_[0, sa["rec"]["time"]]); dts = np.diff(np.r_[0, st["rec"]["time"]])
bk = (lapd // 50).astype(int)
print("metre bucket: seconds vs never-cue over the stint (alt | submission)")
for k in range(20):
    mk = bk == k
    print("  %4d-%4d m: %+6.2f | %+6.2f" % (k * 50, k * 50 + 50, (dta - dtb)[mk].sum(), (dts - dtb)[mk].sum()))
