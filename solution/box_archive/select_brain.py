"""Pick the network by what counts: closed-loop score on generated stints (CPU rollouts).
Usage: select_brain.py <first seed> <n stints> <processes> <out.json> <brain.json ...>
The embedded network of team_submission.py is always included as the reference."""
import sys, os, json, shutil, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
def work(args):
    global _track
    seed, brains = args
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    base = fs.baseline(sc, _track)
    out = []
    for b in brains:
        m = h.fresh(**({"_brain": b} if b else {}))
        out.append(fs.score(sc, _track, fs.run(sc, _track, step_fn=m.step), base=base)["total"])
    return out
if __name__ == "__main__":
    seed0, n, npr, out = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    brains = [None] + sys.argv[5:]
    track = fs.load_track(); pub = fs.load_public()
    with Pool(npr) as pool:
        S = np.array(pool.map(work, [(s, brains) for s in range(seed0, seed0 + n)], chunksize=1))
    rows = []
    for j, b in enumerate(brains):
        tot = 0
        for sc, w in zip(pub, [1, 1, 1.2, 1.2, 1.1]):
            tot += h.run(sc, track, **({"_brain": b} if b else {}))["total"] * w
        rows.append((S[:, j].mean(), int((S[:, j] == 0).sum()), tot / 5.5, b or "EMBEDDED"))
    for r in sorted(rows, reverse=True):
        print("stints mean %.3f | gate fails %d | public %.2f | %s" % r)
    ref = rows[0]
    ok = [r for r in rows[1:] if r[1] <= ref[1]]
    best = max(ok) if ok else None
    if best and best[0] > ref[0]:
        shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), best[3]), out)
        print("WINNER %s (+%.3f over embedded on %d stints) -> %s" % (best[3], best[0] - ref[0], n, out))
    else:
        print("WINNER EMBEDDED (no candidate beat it); %s not written" % out)
