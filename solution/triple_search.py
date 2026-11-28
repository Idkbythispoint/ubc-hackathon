"""Which three zones (one per chatter stretch) should carry the lift pulse, with the current policy?"""
import sys, itertools, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
A = (0, 1, 2); B = (3, 4, 6, 8); C = (9, 11, 12, 14)        # zone indices per stretch (zones with a usable straight)
_track = None; _pub = None
def work(args):
    global _track, _pub
    tri, seed = args
    if _track is None: _track = fs.load_track(); _pub = fs.load_public()
    if seed < 5:
        sc = _pub[seed]
    else:
        sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    r = h.run(sc, _track, primary=tri)
    return (tri, seed, r["total"])
if __name__ == "__main__":
    n = int(sys.argv[1])
    tris = list(itertools.product(A, B, C))
    seeds = list(range(5)) + list(range(90000, 90000 + n))
    with Pool(16) as pool:
        res = pool.map(work, [(t, s) for t in tris for s in seeds], chunksize=8)
    W = [1, 1, 1.2, 1.2, 1.1]; rows = []
    for t in tris:
        rr = {s: v for tt, s, v in res if tt == t}
        pub = sum(rr[i] * W[i] for i in range(5)) / 5.5
        g = np.mean([rr[s] for s in seeds[5:]]) if n else 0.0
        rows.append((pub, g, t, [round(rr[i], 2) for i in range(5)]))
    for pub, g, t, d in sorted(rows, key=lambda x: -(x[0] * 5.5 + x[1] * 2.5))[:12]:
        print("zones %s public %.2f %s | %d stints %.2f" % (t, pub, d, n, g))
    ref = [r for r in rows if r[2] == (1, 3, 12)][0]
    print("current (1, 3, 12): public %.2f | stints %.2f" % (ref[0], ref[1]))
