"""Teacher: search one coast length per track braking zone (shared across laps)
directly against the score, using the compiled simulator."""
import numpy as np
import fastsim as fs
from simnb import NB

def zone_starts(track):
    bz = np.array(track.bz)
    return np.where(np.diff(np.r_[0, bz]) == 1)[0]

def zone_onsets(nb, zs):
    """(zone, row) of the driver's brake onset (>1%) nearest each zone start, per lap."""
    brk = nb.brk
    on = np.where((brk[1:] > 1.0) & (brk[:-1] <= 1.0))[0] + 1
    out = []
    for L in np.unique(nb.lap):
        o = on[nb.lap[on] == L]
        for z, s in enumerate(zs):
            d = nb.lapd[o] - s
            m = np.where((d >= -8) & (d <= 8))[0]
            if len(m):
                out.append((z, int(o[m[np.abs(d[m]).argmin()]]), int(L)))
    return out

def make_cues(nb, zo, ks, lap_from=0, lap_to=99):
    cues = np.zeros(nb.n, dtype=np.int64); brk = nb.brk
    for z, i, L in zo:
        k = ks[z]
        if k <= 0 or L < lap_from or L > lap_to: continue
        a = max(0, i - k); j = i - 1
        while j >= a and brk[j] <= 1.0: j -= 1
        cues[j + 1:i] = 1
    return cues

def objective(r):
    if r["fails"]:
        return -100 + min(0.0, r["min_v"] - 392) + min(0.0, r["soc"] - 2) * 5
    return r["total"]

def search(nb, zo, nz, kmax=30, inits=(0, 3), passes=6):
    best_all = None
    for init in inits:
        ks = [init] * nz
        r = nb.score(make_cues(nb, zo, ks)); best = objective(r)
        for _ in range(passes):
            changed = False
            for z in range(nz):
                for k in range(0, kmax + 1):
                    if k == ks[z]: continue
                    t = ks[:]; t[z] = k
                    rr = nb.score(make_cues(nb, zo, t)); o = objective(rr)
                    if o > best + 1e-9:
                        best, ks, r, changed = o, t, rr, True
            if not changed: break
        if best_all is None or best > best_all[0]:
            best_all = (best, ks, r)
    return best_all

if __name__ == "__main__":
    track = fs.load_track(); zs = zone_starts(track)
    tot = w = 0
    for (name, f, ir, wt) in fs.PUBLIC:
        nb = NB(fs.load_scenario(f, name=name, ir_scale=ir), track)
        zo = zone_onsets(nb, zs)
        best, ks, r = search(nb, zo, len(zs))
        tot += r["total"] * wt; w += wt
        print(f"{name:18s} ks {ks}\n    dt {r['dt']:+.2f} gain {r['soc']-r['base_soc']:+.2f} soc {r['soc']:.1f} minV {r['min_v']:.0f} ev {r['events']} "
              f"pace {r['pace']:.1f} en {r['energy']:.1f} ch {r['chatter']:.1f} f1 {r['f1']:.2f} tot {r['total']:.2f}")
    print("weighted teacher ceiling: %.2f" % (tot / w))
