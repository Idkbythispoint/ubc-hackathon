"""audit_fpwhy.py - why the submission lights rows outside the lift window where the cue acts on nothing (row-mode stints)."""
import numpy as np, fastsim as fs, harness as h
from collections import Counter
track = fs.load_track(); dnb_t = np.array(track.dnb)
for sc in fs.load_public():
    if not sc.name.startswith(("ds1", "ds3", "ds5")):
        continue
    m = h.fresh(); info = []
    def step(tel, trk):
        o = m.step(tel, trk); P = m._POLICY
        info.append((o["lift_cue"], o.get("cue_reason", ""), P.row_mode, P.ref_err < m.CONFIG["row_trust"], P.ev)); return o
    fs.run(sc, track, step_fn=step)
    lapd = np.nan_to_num(np.array(sc.lapd)); ti = np.clip(np.round(lapd).astype(int), 0, track.n - 1); d = dnb_t[ti]
    thr = np.array(sc.thr); brk = np.array(sc.brk); acts = (thr > 5) & (brk <= 1.0); win = (d >= 10) & (d <= 85) & (brk == 0)
    idx = [i for i in range(sc.n) if info[i][0] and not acts[i] and not win[i]]
    print(sc.name, len(idx), Counter((info[i][1], info[i][2], info[i][3], "far" if d[i] > 90 else "in", "brk" if brk[i] > 1 else "free") for i in idx))
    print("   rows", idx[:12])
