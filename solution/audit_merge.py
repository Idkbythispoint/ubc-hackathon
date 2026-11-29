"""audit_merge.py - post-processing of the submission's own cue on pulse stints (short lookahead, not causal):
  (a) far-on : if the submission's first cue-on in an approach comes after nothing but rows where the cue changes nothing,
               move that ON back to the far row just before the approach (free switch; adds FP brake/far rows)
  (b) end    : if (a) saved a switch and the approach ends in a run of rows where the cue changes nothing, light that run
               from its first window row to the approach end (OFF on the far row: free)
Scored exactly (fastsim = test.py)."""
import numpy as np, fastsim as fs, harness as h
track = fs.load_track(); dnb_t = np.array(track.dnb)
for sc in fs.load_public():
    if not sc.name.startswith(("ds2", "ds4")):
        continue
    base = fs.baseline(sc, track)
    m = h.fresh(); st = fs.run(sc, track, step_fn=m.step, record=True); cue0 = st["rec"]["cue"].astype(int); r0 = fs.score(sc, track, st, base=base)
    lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1); d = dnb_t[ti]
    thr = np.array(sc.thr); brk = np.array(sc.brk); acts = (thr > 5) & (brk <= 1.0); win = (d >= 10) & (d <= 85) & (brk == 0)
    instr = d <= 90; e = np.flatnonzero(np.diff(np.r_[0, instr.astype(int), 0])); S = list(zip(e[::2], e[1::2]))
    for mode in ("far-on only", "far-on + end"):
        cue = cue0.copy(); nm = ne = 0; where = {}
        for a0, b0 in S:
            if a0 == 0 or b0 >= sc.n:
                continue
            on = np.flatnonzero(cue0[a0:b0] == 1)
            if len(on) == 0:
                continue
            f = a0 + on[0]
            if f > a0 and np.any(acts[a0:f]):
                continue
            cue[a0 - 1:f] = 1; nm += 1; where[int(round(lapd[a0], -1))] = where.get(int(round(lapd[a0], -1)), 0) + 1
            if mode.endswith("end"):
                k = b0 - 1
                while k >= a0 and not acts[k] and cue[k] == 0:
                    k -= 1
                run = np.arange(k + 1, b0)
                if len(run) and cue[k] == 0:
                    wr = run[win[run]]
                    if len(wr):
                        cue[wr[0]:b0] = 1; ne += 1
        r = fs.score(sc, track, fs.run(sc, track, cues=cue), base=base)
        print("%s %-13s: approaches merged %d %s, end blocks %d | total %.3f (%+.3f) f1 %.3f events %d dt %+.2f" % (
            sc.name, mode, nm, where, ne, r["total"], r["total"] - r0["total"], r["f1"], r["events"], r["dt"]))
