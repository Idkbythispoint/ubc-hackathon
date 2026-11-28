"""Teacher ceiling v2: coordinate ascent over one coast length per track zone (shared across laps)."""
import numpy as np, sys, time
sys.path.insert(0, "solution")
from fastsim import *
track = load_track(); scs = load_public()
dnb = np.array(track.dnb); bz = np.array(track.bz)
zs = np.where(np.diff(np.r_[0, bz]) == 1)[0]          # zone start metres
def zone_onsets(sc):
    brk = np.array(sc.brk); lapd = np.array(sc.lapd); lap = np.array(sc.lap)
    on = np.where((brk[1:] > 1.0) & (brk[:-1] <= 1.0))[0] + 1
    out = []   # (zone idx, row)
    for L in range(1, sc.logged_laps+1):
        o = on[lap[on] == L]
        for z, s in enumerate(zs):
            d = lapd[o] - s
            m = np.where((d >= -8) & (d <= 8))[0]
            if len(m): out.append((z, o[m[np.abs(d[m]).argmin()]]))
    return out
def make_cues(sc, zo, ks, free):
    cues = np.zeros(sc.n, dtype=int); brk = np.array(sc.brk)
    for z, i in zo:
        k = ks[z]
        if k <= 0: continue
        a = max(0, i-k); j = i-1
        while j >= a and brk[j] <= 1.0: j -= 1
        cues[j+1:i] = 1
    if free:
        ti = np.clip(np.round(np.array(sc.lapd)).astype(int), 0, track.n-1); d = dnb[ti]
        cues[(d>=10)&(d<=85)&(brk==0)&(np.array(sc.thr)<=5)] = 1
    return cues.tolist()
def obj(sc, zo, ks, free):
    r = score(sc, track, run(sc, track, cues=make_cues(sc, zo, ks, free)))
    o = r["total"]
    if r["fails"]: o = -100 + min(0, r["min_v"]-392) + min(0, r["soc"]-2)*5
    return o, r
for sc in scs:
    zo = zone_onsets(sc)
    cnt = np.bincount([z for z,_ in zo], minlength=len(zs))
    t0 = time.time(); results = []
    for free in (False, True):
        for init in (0, 3):
            ks = [init]*len(zs); best, r = obj(sc, zo, ks, free)
            for it in range(4):
                changed = False
                for z in range(len(zs)):
                    for k in range(0, 21):
                        if k == ks[z]: continue
                        t = ks[:]; t[z] = k; o, rr = obj(sc, zo, t, free)
                        if o > best + 1e-9: best, ks, r, changed = o, t, rr, True
                if not changed: break
            results.append((best, free, init, ks, r))
    best, free, init, ks, r = max(results, key=lambda x: x[0])
    print(f"{sc.name:18s} onsets/zone {cnt.tolist()}")
    for b, f, i0, k, rr in results: print(f"    free {f} init {i0}: {b:.2f} ks {k}")
    print(f"  BEST free {free} ks {ks} | dt {r['dt']:+.2f} gain {r['soc']-r['base_soc']:+.2f} minV {r['min_v']:.0f} ev {r['events']} pace {r['pace']:.1f} en {r['energy']:.1f} ch {r['chatter']:.1f} f1 {r['f1']:.2f} tot {r['total']:.2f}  ({time.time()-t0:.0f}s)")
