"""Teacher ceiling: per-onset coast length chosen by a price (Lagrangian) rule.
Tables dT[j,k], dS[j,k] are measured from full sims where every onset coasts k steps."""
import numpy as np, sys
sys.path.insert(0, "solution")
from fastsim import *
track = load_track(); scs = load_public()
KMAX = 16
dnb = np.array(track.dnb)
def onsets(sc, zone_only):
    brk = np.array(sc.brk)
    on = np.where((brk[1:] > 1.0) & (brk[:-1] <= 1.0))[0] + 1
    if zone_only:
        ti = np.clip(np.round(np.array(sc.lapd)[on]).astype(int), 0, track.n-1)
        bz = np.array(track.bz)
        # onset within a track braking zone or <=6 m before it
        keep = [(bz[t]==1) or (dnb[t] <= 6) for t in ti]
        on = on[np.array(keep)]
    return on
def tables(sc, on):
    base = run(sc, track, cues=[0]*sc.n, record=True)["rec"]
    bt = np.diff(np.r_[0, base["time"]]); bs = -np.diff(np.r_[sc.soc0, base["soc"]])
    seg_end = np.r_[on[1:], sc.n]
    # each onset "owns" rows from (its onset - KMAX) .. next onset - KMAX ; simpler: own [on_j-KMAX, on_{j+1}-KMAX)
    lo = np.maximum(on - KMAX, 0); hi = np.r_[lo[1:], sc.n]
    dT = np.zeros((len(on), KMAX+1)); dS = np.zeros((len(on), KMAX+1))
    brk = np.array(sc.brk)
    for k in range(1, KMAX+1):
        cues = np.zeros(sc.n, dtype=int)
        for i in on:
            a = max(0, i-k)
            # don't extend back through a previous braking row
            j = i-1
            while j >= a and brk[j] <= 1.0: j -= 1
            cues[j+1:i] = 1
        r = run(sc, track, cues=cues.tolist(), record=True)["rec"]
        t = np.diff(np.r_[0, r["time"]]) - bt; s = bs + np.diff(np.r_[sc.soc0, r["soc"]])
        ct = np.r_[0, np.cumsum(t)]; cs = np.r_[0, np.cumsum(s)]
        dT[:, k] = ct[hi] - ct[lo]; dS[:, k] = cs[hi] - cs[lo]
    return dT, dS
def cues_for(sc, on, ks, free=False):
    cues = np.zeros(sc.n, dtype=int); brk = np.array(sc.brk)
    for i, k in zip(on, ks):
        if k <= 0: continue
        a = max(0, i-k); j = i-1
        while j >= a and brk[j] <= 1.0: j -= 1
        cues[j+1:i] = 1
    if free:
        ti = np.clip(np.round(np.array(sc.lapd)).astype(int), 0, track.n-1)
        d = dnb[ti]
        cues[(d>=10)&(d<=85)&(brk==0)&(np.array(sc.thr)<=5)] = 1
    return cues
for zone_only in (False, True):
    print("==== zone_only", zone_only)
    for sc in scs:
        on = onsets(sc, zone_only)
        dT, dS = tables(sc, on)
        best = None
        for lam in np.r_[0.2:6:0.2, 6:20:1]:   # SoC% per second
            val = dS - dT/ lam * 0 - 0  # placeholder
            obj = dS * lam - dT   # maximise lam*dS - dT  (lam = seconds worth per SoC%)
            ks = obj.argmax(1)
            for free in (False, True):
                st = run(sc, track, cues=cues_for(sc, on, ks, free).tolist()); r = score(sc, track, st)
                if best is None or r["total"] > best[0]["total"]:
                    best = (r, lam, free, ks.copy(), dT[np.arange(len(on)), ks].sum(), dS[np.arange(len(on)), ks].sum())
        r, lam, free, ks, pt, ps = best
        print(f"{sc.name:18s} n_on {len(on)} lam {lam:.1f} free {free} meank {ks.mean():.2f} used {(ks>0).mean():.2f} pred dt {pt:.2f} dS {ps:.2f} | dt {r['dt']:+.2f} gain {r['soc']-r['base_soc']:+.2f} minV {r['min_v']:.0f} ev {r['events']} pace {r['pace']:.1f} en {r['energy']:.1f} ch {r['chatter']:.1f} f1 {r['f1']:.2f} tot {r['total']:.2f} fails {r['fails']}")
