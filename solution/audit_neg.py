"""audit_neg.py - acting rows where a lift loses no time (the car is faster than the logged speed, so the scorer's
catch-up blend would slow it more than coasting does).  Exact per-row test on the submission's own trace: coast
deceleration vs blend.  Adds those rows to the submission's cue on the pulse stints and scores exactly."""
import numpy as np
import fastsim as fs, harness as h
from fastsim import DT_S, VEH_MASS_KG, RHO_AIR, CDA, CRR, G
track = fs.load_track(); dnb_t = np.array(track.dnb); grade_t = np.array(track.grade)
for sc in fs.load_public():
    if not sc.name.startswith(("ds2", "ds4", "ds1", "ds5")):
        continue
    base = fs.baseline(sc, track)
    m = h.fresh(); st = fs.run(sc, track, step_fn=m.step, record=True); cue0 = st["rec"]["cue"].astype(int); r0 = fs.score(sc, track, st, base=base)
    lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1); d = dnb_t[ti]; gr = grade_t[ti]
    thr = np.array(sc.thr); brk = np.array(sc.brk); ref = np.array(sc.speed) / 3.6; acts = (thr > 5.0) & (brk <= 1.0)
    win = (d >= 10) & (d <= 85) & (brk == 0)
    vin = np.r_[ref[0], st["rec"]["v"][:-1]]          # speed entering each row under the submission
    vc = np.maximum(1.0, vin - (0.5 * RHO_AIR * CDA * vin ** 2 + CRR * VEH_MASS_KG * G + VEH_MASS_KG * G * gr / 100.0) / VEH_MASS_KG * DT_S)
    vd = 0.75 * vin + 0.25 * ref
    neg = acts & (vc >= vd)
    runs = np.flatnonzero(np.diff(np.r_[0, (neg & (cue0 == 0)).astype(int), 0]) == 1)
    print("%s: acting rows %d, coast >= blend %d (in window %d), uncued %d in %d runs | sub %.2f dt %+.2f events %d" % (
        sc.name, acts.sum(), neg.sum(), (neg & win).sum(), (neg & (cue0 == 0)).sum(), len(runs), r0["total"], r0["dt"], r0["events"]))
    for it in range(3):
        cue = cue0.copy(); cue[neg] = 1
        r = fs.score(sc, track, fs.run(sc, track, cues=cue), base=base)
        print("   + those rows: total %.2f (%+.2f) pace %.2f en %.2f ch %.2f f1 %.3f events %d dt %+.2f soc %.2f->%.2f" % (
            r["total"], r["total"] - r0["total"], r["pace"], r["energy"], r["chatter"], r["f1"], r["events"], r["dt"], r0["soc"], r["soc"]))
        break
