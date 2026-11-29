import numpy as np
import fastsim as fs
from simnb import NB
from teacher import *
track = fs.load_track(); zs = zone_starts(track); nz = len(zs)
for idx in (0, 4, 2):
    name, f, ir, wt = fs.PUBLIC[idx]
    nb = NB(fs.load_scenario(f, name=name, ir_scale=ir), track); zo = zone_onsets(nb, zs)
    K = 25
    G = np.zeros((nz, K+1)); T = np.zeros((nz, K+1))
    for z in range(nz):
        for k in range(1, K+1):
            ks = [0]*nz; ks[z] = k
            r = nb.score(make_cues(nb, zo, ks)); G[z, k] = r["soc"] - r["base_soc"]; T[z, k] = r["dt"]
    print(name, "per-zone gain%% / dt s at k=2,4,8,12")
    for z in range(nz):
        print(f"  z{z:2d}@{zs[z]:3d}m " + "  ".join(f"k{k}: {G[z,k]:5.2f}/{T[z,k]:5.2f}" for k in (2,4,8,12,20)))
    # Lagrangian frontier
    print("  frontier (lam = pts per sec):")
    for lam in (0.5, 1.0, 1.5, 2.0, 3.0, 5.0):
        ks = (G - T/ (1.0/lam) * 1.0).argmax(1) if False else (G - lam * T).argmax(1)
        r = nb.score(make_cues(nb, zo, ks.tolist()))
        print(f"   lam {lam}: ks {ks.tolist()} pred gain {G[np.arange(nz),ks].sum():.1f} dt {T[np.arange(nz),ks].sum():.1f} | actual gain {r['soc']-r['base_soc']:+.2f} dt {r['dt']:+.2f} ev {r['events']} f1 {r['f1']:.2f} minV {r['min_v']:.0f} tot {r['total']:.2f} {r['fails']}")
