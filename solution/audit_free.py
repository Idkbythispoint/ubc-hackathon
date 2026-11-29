"""audit_free.py [names] - hindsight ceiling of the 'free rows' lever: the submission's cue is kept on every row where
the cue acts (throttle > 5 and brake <= 1); on all other rows (cue changes nothing physically) the cue is re-chosen
by an exact-chatter Viterbi (hind_blocks3.viterbi_exact) to maximise 7*F1 + chatter.  Time and energy cannot change.
F1 is linearised at the current point and re-linearised (5 iterations).  Scored with fastsim (= test.py)."""
import sys, numpy as np
import fastsim as fs, harness as h
from hind_blocks3 import viterbi_exact
track = fs.load_track(); dnb_t = np.array(track.dnb)
names = sys.argv[1].split(",") if len(sys.argv) > 1 else ["ds2", "ds4"]
for sc in fs.load_public():
    if not any(sc.name.startswith(x) for x in names):
        continue
    base = fs.baseline(sc, track)
    m = h.fresh(); st = fs.run(sc, track, step_fn=m.step, record=True); r0 = fs.score(sc, track, st, base=base)
    cue0 = st["rec"]["cue"].astype(int)
    lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1); d = dnb_t[ti]
    thr = np.array(sc.thr); brk = np.array(sc.brk); acts = (thr > 5.0) & (brk <= 1.0)
    win = (d >= 10) & (d <= 85) & (brk == 0); far = d > 90.0
    W = int(win.sum()); n = sc.n; budget = max(25.0, sc.logged_laps * 8.0)
    print("%s: submission %.2f (pace %.2f en %.2f ch %.2f f1 %.2f events %d) | rows %d window %d acting %d | window&free %d lit %d | free&not-window lit %d" % (
        sc.name, r0["total"], r0["pace"], r0["energy"], r0["chatter"], r0["f1"], r0["events"], n, W, acts.sum(),
        (win & ~acts).sum(), (win & ~acts & (cue0 == 1)).sum(), (~win & ~acts & (cue0 == 1)).sum()))
    for c_mult in ((0.0,) if len(sys.argv) > 2 else (1.0, 0.5, 2.0)):
        cue = cue0.copy(); best = None
        for it in range(6):
            tp = int(((cue == 1) & win).sum()); fp = int(((cue == 1) & ~win).sum()); D = tp + fp + W
            a = 7.0 * 2.0 * (fp + W) / D ** 2; b = 7.0 * 2.0 * tp / D ** 2
            val = np.where(win, a, -b).astype(float)
            BIG = 1e3
            val = np.where(acts, np.where(cue0 == 1, BIG, -BIG), val)
            c = 8.0 / budget * c_mult
            cue = viterbi_exact(val, c, far).astype(int)
            assert np.all(cue[acts] == cue0[acts])
            r = fs.score(sc, track, fs.run(sc, track, cues=cue), base=base)
            if best is None or r["total"] > best[0]["total"]:
                best = (r, cue.copy())
        r = best[0]
        print("   switch cost x%-6g: total %.2f (%+.2f) pace %.2f en %.2f ch %.2f f1 %.3f events %d dt %+.2f" % (
            c_mult, r["total"], r["total"] - r0["total"], r["pace"], r["energy"], r["chatter"], r["f1"], r["events"], r["dt"]))
