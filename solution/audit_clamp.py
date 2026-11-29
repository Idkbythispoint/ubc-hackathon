"""audit_clamp.py - how often the scorer's speed-ratio clamp (0.75 .. 1.10) is active on acting rows, in the no-cue run and
under the submission; a clamped row's time does not depend on the speed, so a lift there costs nothing on that row."""
import numpy as np, fastsim as fs, harness as h
track = fs.load_track()
for sc in fs.load_public():
    ref = np.maximum(1.0, np.array(sc.speed) / 3.6); thr = np.array(sc.thr); brk = np.array(sc.brk); acts = (thr > 5) & (brk <= 1.0)
    b = fs.run(sc, track, cues=[0] * sc.n, record=True)["rec"]["v"]
    m = h.fresh(); s = fs.run(sc, track, step_fn=m.step, record=True)["rec"]; v = s["v"]; cue = s["cue"].astype(int)
    qb = b / ref; qs = v / ref
    print("%-17s acting rows %d | no-cue: ratio>1.10 on %d, <0.75 on %d | submission: >1.10 on %d (cued %d), <0.75 on %d" % (
        sc.name, acts.sum(), (acts & (qb > 1.10)).sum(), (acts & (qb < 0.75)).sum(), (acts & (qs > 1.10)).sum(), (acts & (qs > 1.10) & (cue == 1)).sum(), (acts & (qs < 0.75)).sum()))
