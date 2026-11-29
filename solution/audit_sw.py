"""audit_sw.py - counted cue switches per approach under the submission (pulse stints), by approach start metre, and how many
free window rows (no throttle, no brake) sit in the last 40 m before each approach ends."""
import numpy as np, fastsim as fs, harness as h
from collections import Counter
track = fs.load_track(); dnb_t = np.array(track.dnb)
for sc in fs.load_public():
    if not sc.name.startswith(("ds2", "ds4")):
        continue
    m = h.fresh(); cue = fs.run(sc, track, step_fn=m.step, record=True)["rec"]["cue"].astype(int)
    lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1); d = dnb_t[ti]
    thr = np.array(sc.thr); brk = np.array(sc.brk); win = (d >= 10) & (d <= 85) & (brk == 0)
    instr = d <= 90; e = np.flatnonzero(np.diff(np.r_[0, instr.astype(int), 0])); S = list(zip(e[::2], e[1::2]))
    cnt = {}
    for a, b in S:
        if a == 0 or b >= sc.n:
            continue
        sw = int(np.sum(cue[a:b] != np.r_[cue[a - 1], cue[a:b - 1]]))
        key = int(round(lapd[a] / 10) * 10)
        on_end = int(cue[b - 1]); on_start = int(cue[a - 1])
        cnt.setdefault(key, Counter())[(sw, on_start, on_end)] += 1
    print(sc.name, "approach start m: Counter{(counted switches, cue on at far row before, cue on at last row): n}")
    for k in sorted(cnt):
        print("  %4d m: %s" % (k, dict(cnt[k])))
