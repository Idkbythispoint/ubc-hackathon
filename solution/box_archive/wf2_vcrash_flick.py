"""wf2_vcrash_flick: true lap-counter flicker (positive control for change (c)).
 flick3: after each lap change the counter reads new, then old for 3 rows, then new again
 glitch: one row per lap mid-lap reads lap+1 (round-1 lap_glitch_mid)
Scores via wf2_vcrash_adv.job for team_submission.py and every variant."""
import numpy as np
from multiprocessing import Pool
import fastsim as fs
import wf2_vcrash_adv as A

def cases():
    pub = fs.load_public()
    out = []
    for di in (0, 1, 2, 4):
        src = pub[di]
        cols = {c: src.a[c].copy() for c in fs.Scenario.COLS}
        lap = cols["lap"]; ch = np.where(np.diff(lap) != 0)[0] + 1
        for c0 in ch:
            lap[c0 + 1:c0 + 4] = lap[c0 - 1]
        out.append(("flick3", A.mk(src, cols, f"ds{di + 1}_flick3"), False))
        cols = {c: src.a[c].copy() for c in fs.Scenario.COLS}
        lap = cols["lap"]
        for L in range(1, 23):
            idx = np.where(src.a["lap"] == L)[0]
            if len(idx) > 400:
                lap[idx[300]] = L + 1
        out.append(("glitch", A.mk(src, cols, f"ds{di + 1}_glitch_mid"), False))
    return out

A.cases = cases
if __name__ == "__main__":
    with Pool(8) as pool:
        for r in pool.imap(A.job, range(len(cases()))):
            print(r, flush=True)
