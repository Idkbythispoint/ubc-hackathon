"""audit_tail.py - (1) end of stint: switches after the last row beyond 90 m are never booked by test.py.  Light every free
window row there (and drop free non-window rows), acting rows unchanged.  (2) start of stint: rows before the first row beyond 90 m."""
import numpy as np
import fastsim as fs, harness as h
track = fs.load_track(); dnb_t = np.array(track.dnb)
for sc in fs.load_public():
    base = fs.baseline(sc, track)
    m = h.fresh(); st = fs.run(sc, track, step_fn=m.step, record=True); cue0 = st["rec"]["cue"].astype(int); r0 = fs.score(sc, track, st, base=base)
    lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1); d = dnb_t[ti]
    thr = np.array(sc.thr); brk = np.array(sc.brk); acts = (thr > 5.0) & (brk <= 1.0); win = (d >= 10) & (d <= 85) & (brk == 0)
    far = np.flatnonzero(d > 90.0); last = far[-1] + 1
    cue = cue0.copy(); seg = np.arange(last, sc.n)
    cue[seg] = np.where(acts[seg], cue0[seg], win[seg].astype(int))
    r = fs.score(sc, track, fs.run(sc, track, cues=cue), base=base)
    print("%s: rows after last far row %d (lap %d, from %.0f m), first far row %d | free win rows there %d | sub %.3f -> %.3f (%+.3f) events %d->%d" % (
        sc.name, sc.n - last, sc.lap[last], lapd[last], far[0], (win[seg] & ~acts[seg]).sum(), r0["total"], r["total"], r["total"] - r0["total"], r0["events"], r["events"]))
