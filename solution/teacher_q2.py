"""Chatter-free teacher with the HMI constraint: no cue where corner radius < 40 m."""
import numpy as np, itertools
import fastsim as fs
from simnb import NB
from teacher import zone_starts, zone_onsets
import teacher_q as tq
track = fs.load_track(); zs = zone_starts(track); nz = len(zs)
rad = np.array(track.radius)
clean = []
for s in zs:
    L = 0
    while L < 90 and rad[(s - 1 - L) % track.n] >= 40: L += 1
    clean.append(L)
print("clean straight metres before each zone:", dict(zip([int(s) for s in zs], clean)))

def make_cues(nb, zo, ks):
    cues = np.zeros(nb.n, dtype=np.int64); brk = nb.brk; r = rad[nb.ti]
    for z, i, L in zo:
        k = ks[z]
        if k <= 0: continue
        a = max(0, i - k); j = i - 1
        while j >= a and brk[j] <= 1.0 and r[j] >= 40: j -= 1
        cues[j + 1:i] = 1
    return cues
import teacher
teacher.make_cues = make_cues; tq.make_cues = make_cues
allt = {}
for (name, f, ir, wt) in fs.PUBLIC:
    nb = NB(fs.load_scenario(f, name=name, ir_scale=ir), track); zo = zone_onsets(nb, zs)
    allt[name] = (nb, zo, tq.tables(nb, zo, nz), wt)
res = {}
for tri in itertools.product(*tq.SEG):
    tot = 0; row = []
    for name, (nb, zo, tabs, wt) in allt.items():
        s, ks, g, t, f1 = tq.best_for_triple(nb, tabs, tri); need = 0.0
        for _ in range(40):
            ksf = [0] * nz
            for z, k in zip(tri, ks): ksf[z] = int(k)
            r = nb.score(make_cues(nb, zo, ksf))
            if not r["fails"]: break
            need = g + 0.5
            s, ks, g, t, f1 = tq.best_for_triple(nb, tabs, tri, need)
            if s < 0: r = {"total": 0.0, "fails": ["x"], "min_v": 0}; break
        row.append((name, r["total"], tuple(int(x) for x in ks), g, t, f1, r["min_v"])); tot += r["total"] * wt
    res[tri] = (tot / 5.5, row)
for tri, (s, row) in sorted(res.items(), key=lambda kv: -kv[1][0])[:6]:
    print("triple", tri, "at m", [int(zs[z]) for z in tri], "weighted %.2f" % s)
    for name, tt, ks, g, t, f1, mv in row:
        print(f"    {name:18s} tot {tt:6.2f} ks {ks} gain {g:5.2f} dt {t:5.2f} f1 {f1:.2f} minV {mv:.0f}")
