"""audit_track.py - track structure: chatter stretches, braking zones and lift-window metres."""
import numpy as np, fastsim as fs
tr = fs.load_track(); d = np.array(tr.dnb); n = len(d)
bz = np.array([c["braking_zone"] for c in tr.ctx])
print("track rows", n)
# runs of dnb>90
out = d > 90
e = np.flatnonzero(np.diff(np.r_[0, out.astype(int), 0])); print("beyond 90 m:", list(zip(e[::2], e[1::2])))
e = np.flatnonzero(np.diff(np.r_[0, bz, 0])); print("braking zones:", list(zip(e[::2], e[1::2])))
w = (d >= 10) & (d <= 85); e = np.flatnonzero(np.diff(np.r_[0, w.astype(int), 0])); print("window metres:", list(zip(e[::2], e[1::2])))
print("dnb in braking zones sample:", [(i, d[i]) for i in range(0, n, 1) if bz[i]][:8])
