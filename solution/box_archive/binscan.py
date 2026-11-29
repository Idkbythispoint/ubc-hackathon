"""Scan the whole lap: what does a coast in each 10 m bin (on every lap) cost in time and save in energy?"""
import numpy as np, sys
import fastsim as fs
track = fs.load_track(); pub = fs.load_public()
BIN = 10.0
for di in (0, 4, 1):
    sc = pub[di]; n = sc.n
    lapd = np.array(sc.lapd); thr = np.array(sc.thr); brk = np.array(sc.brk)
    base = fs.run(sc, track, cues=[0] * n)
    rows = []
    for b in range(100):
        m = (lapd >= b * BIN) & (lapd < (b + 1) * BIN) & (thr > 5) & (brk <= 1)
        if m.sum() < 22: continue
        st = fs.run(sc, track, cues=m.astype(int).tolist())
        dt = st["norm_time_s"] - base["norm_time_s"]; ds = st["norm_final_soc"] - base["norm_final_soc"]
        rows.append((b * BIN, int(m.sum()), dt, ds, track.dnb[min(track.n - 1, int(b * BIN + 5))]))
    print(sc.name)
    rows.sort(key=lambda r: -(r[3] / max(r[2], 1e-3)))
    for r in rows[:14]:
        print("   bin %4.0f m  rows %4d  dt %+6.2f s  gain %+5.2f %%  rate %6.1f %%/s  dist to next brake %3.0f" % (r[0], r[1], r[2], r[3], r[3] / max(r[2], 1e-3), r[4]))
    tot_dt = sum(r[2] for r in rows if r[3] / max(r[2], 1e-3) > 3); tot_g = sum(r[3] for r in rows if r[3] / max(r[2], 1e-3) > 3)
    print("   bins with rate > 3 %%/s: total dt %.2f s gain %.2f %% (%d bins)" % (tot_dt, tot_g, sum(1 for r in rows if r[3] / max(r[2], 1e-3) > 3)))
