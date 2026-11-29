"""audit_checks.py - (1) lam_e (does energy count?) per lap in the submission on each public stint;
(2) acting rows on which a lift loses no time (hb.record values, loss <= 0) that the submission leaves uncued; (3) minimum logged speed."""
import numpy as np
import fastsim as fs, harness as h
track = fs.load_track(); dnb_t = np.array(track.dnb)
for sc in fs.load_public():
    m = h.fresh(); P = m._POLICY; lamlog = {}; rv = []
    orig = m.Policy.__dict__["_rowval"].__func__
    last = [None]
    def wrap(*a, **k):
        r = orig(*a, **k); last[0] = r; return r
    m.Policy._rowval = staticmethod(wrap)
    def step(tel, trk):
        last[0] = None
        o = m.step(tel, trk); lamlog.setdefault(tel["lap"], m._POLICY.lam_e); rv.append(last[0][1] if last[0] is not None else np.nan); return o
    st = fs.run(sc, track, step_fn=step, record=True); cue = st["rec"]["cue"].astype(int)
    thr = np.array(sc.thr); brk = np.array(sc.brk); acts = (thr > 5.0) & (brk <= 1.0); rv = np.array(rv)
    lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1); d = dnb_t[ti]
    win = (d >= 10) & (d <= 85) & (brk == 0)
    z = acts & (rv <= 0.0) & (cue == 0)
    lam_laps = "".join(str(int(lamlog[k])) for k in sorted(lamlog))
    print("%-17s lam_e by lap %s | acting rows %d, own-value loss<=0 rows (last rowval call = shadow or row) %d, of them uncued %d (in window %d) | min logged speed %.2f m/s, min sim speed %.2f" % (
        sc.name, lam_laps, acts.sum(), (acts & (rv <= 0)).sum(), z.sum(), (z & win).sum(), np.min(np.array(sc.speed)) / 3.6, st["rec"]["v"].min()))
