"""wf_row_kcheck.py <ds1|ds5|gen:kind:seed>: predicted distance to the next brake row (policy's _dist_brake) against
the truth (total_distance of the next row with brake > 1 minus this row's), on rows where the cue acts."""
import sys, numpy as np
import fastsim as fs, gen, harness as h
T = fs.load_track()
w = sys.argv[1]
if w.startswith("gen"):
    _, kind, seed = w.split(":"); sc = gen.random_scenario(np.random.default_rng(int(seed)), T, kind=kind, idx=int(seed))
else:
    sc = {s.name[:3]: s for s in fs.load_public()}[w]
m = h.fresh(); P = m.Policy; pol = m._POLICY
orig = P._dist_brake
got = []
def wrap(self, lapd, dnb, tgt):
    r = orig(self, lapd, dnb, tgt); got.append((r, self.mem_miss, lapd)); return r
P._dist_brake = wrap
rec = []
def stepf(tel, trk):
    got.clear(); out = m.step(tel, trk); rec.append(got[-1] if got else (None, 99, 0)); return out
fs.run(sc, T, step_fn=stepf)
brk = np.array(sc.brk); totd = np.array(sc.totd); thr = np.array(sc.thr)
nxt = np.full(sc.n, -1)
j = -1
for i in range(sc.n - 1, -1, -1):
    nxt[i] = j
    if brk[i] > 1.0: j = i
E = []
for i in range(sc.n):
    d, miss, lapd = rec[i]
    if d is None or nxt[i] < 0 or not (thr[i] > 5 and brk[i] <= 1): continue
    dt_ = totd[nxt[i]] - totd[i]
    E.append((d, dt_, miss, lapd))
E = np.array(E)
e = E[:, 0] - E[:, 1]
print(w, "rows", len(E), "pred-true metres: median %.1f mean %.1f | |e|<3m %.2f | e>10m %.2f e<-10m %.2f" % (np.median(e), e.mean(), (abs(e) < 3).mean(), (e > 10).mean(), (e < -10).mean()))
for lo, hi in ((0, 20), (20, 50), (50, 100), (100, 200), (200, 2000)):
    mm = (E[:, 1] >= lo) & (E[:, 1] < hi)
    if mm.sum(): print("  true %4d-%4d m n %5d  e median %.1f p10 %.1f p90 %.1f  share e>10: %.2f" % (lo, hi, mm.sum(), np.median(e[mm]), np.percentile(e[mm], 10), np.percentile(e[mm], 90), (e[mm] > 10).mean()))
big = E[e > 10]
print("  example big errors (pred, true, miss, lapd):", np.round(big[:: max(1, len(big) // 12)][:12], 1).tolist())
