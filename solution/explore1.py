"""Per-zone coast efficiency: coast k steps right before each driver brake onset."""
import numpy as np, sys
sys.path.insert(0, "solution")
from fastsim import *
track = load_track(); scs = load_public()
sc = scs[0]
brk = np.array(sc.brk); lap = np.array(sc.lap); lapd = np.array(sc.lapd); thr=np.array(sc.thr)
# brake onsets (brake>1) per lap
on = np.where((brk[1:] > 1.0) & (brk[:-1] <= 1.0))[0] + 1
print("onsets lap1:", [(round(lapd[i]), round(sc.speed[i])) for i in on if lap[i]==1])
print("onsets lap2:", [(round(lapd[i])) for i in on if lap[i]==2])
print("onsets per lap:", np.bincount(lap[on])[1:])
# brake>0 onsets
on0 = np.where((brk[1:] > 0) & (brk[:-1] <= 0))[0] + 1
print("b>0 onsets lap2:", [(round(lapd[i])) for i in on0 if lap[i]==2])
# throttle state in the 12 steps before each onset, lap 2, per dataset
for s in scs:
    t=np.array(s.thr); p=np.array(s.pwr)
    print(s.name, "thr>5 count in 12 steps before onset (lap2):", [int((t[i-12:i]>5).sum()) for i in on if lap[i]==2],
          " mean P last 5:", [int(p[i-5:i].mean()) for i in on if lap[i]==2])
base = baseline(sc, track)
# uniform k-step coast before every onset
for s in scs:
    b = baseline(s, track)
    for k in (1,2,3,4,6,8,12):
        cues = np.zeros(s.n, dtype=int)
        for i in on: cues[max(0,i-k):i] = 1
        st = run(s, track, cues=cues.tolist()); r = score(s, track, st)
        print(f"{s.name} k={k:2d} dt {r['dt']:+6.2f} gain {r['soc']-r['base_soc']:+6.2f} minV {r['min_v']:.0f} ev {r['events']} f1 {r['f1']:.2f} tot {r['total']:.2f}")
