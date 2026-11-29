"""wf_crash_s0: how close does the row-mode response table come to the complex-number crash
(S[0] < 0 in _row_price)? Records, per stint, the smallest max(sh_last[0]) seen at a lap start while
row mode is on, on generated stints (gen.py) and the public files.
usage: wf_crash_s0.py <n> <seed0>"""
import sys
import numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness


def job(seed):
    track = fs.load_track()
    if seed < 0:
        sc = fs.load_public()[-seed - 1]
    else:
        sc = gen.random_scenario(np.random.default_rng(seed), track, idx=seed)
    m = harness.fresh(); P = m._POLICY
    mins = [1e9]; laps = [None]; exc = []

    def f(tel, trk):
        try:
            o = m.step(tel, trk)
        except Exception as e:
            exc.append(repr(e)); return {"lift_cue": 0}
        if P.lap != laps[0]:
            laps[0] = P.lap
            if P.row_mode and P.sh_last is not None:
                mins[0] = min(mins[0], max(P.sh_last[0]))
        return o
    fs.run(sc, track, step_fn=f)
    return seed, getattr(sc, "kind", sc.name), mins[0], P.row_mode, exc[:2]


if __name__ == "__main__":
    n, s0 = int(sys.argv[1]), int(sys.argv[2])
    with Pool(4) as pool:
        res = pool.map(job, [-1, -2, -3, -4, -5] + list(range(s0, s0 + n)), chunksize=2)
    vals = [r[2] for r in res if r[2] < 1e9]
    print("stints", len(res), "with row-mode lap starts", len(vals), "exceptions", sum(1 for r in res if r[4]))
    if vals:
        print("smallest S[0] at a row-mode lap start: min %.5f  p1 %.5f  median %.5f" % (min(vals), np.percentile(vals, 1), np.median(vals)))
    for r in sorted(res, key=lambda r: r[2])[:5]:
        print(r)
