"""wf2_conform_feasoff_noisy.py <seed0> <n>: the 'off' family of wf2_conform_feasoff (soc0 77.917 %, counter from 1.113 kWh,
log scaled to end at U(2, 12) %) with bus-current noise SD 4 A (review_check's noisy-suite level). ours only, fastsim.
Also the same stints without noise, to separate noise from offset."""
import sys, numpy as np
from multiprocessing import Pool
import fastsim as fs, harness as h
import wf2_conform_feasoff as fo
def work(seed):
    if fo._track is None: fo._track = fs.load_track()
    out = [seed]
    for noise in (0.0, NOISE):
        s, e_end, f = fo.make(seed, FAM)
        if noise:
            cur = np.asarray(s.a["bus_current_a"]) + np.random.default_rng(seed + 17).normal(0, noise, s.n); s.a["bus_current_a"] = cur; s.cur = cur.tolist()
        r = fs.score(s, fo._track, fs.run(s, fo._track, step_fn=h.fresh(path=__import__("os").environ.get("V7_PATH")).step))
        out += [r["total"], ",".join(r["fails"]), r["min_v"], s.kind, f]
    return out
NOISE = float(sys.argv[3]) if len(sys.argv) > 3 else 4.0
FAM = sys.argv[4] if len(sys.argv) > 4 else "off"
if __name__ == "__main__":
    s0, n = int(sys.argv[1]), int(sys.argv[2])
    with Pool(16) as pool:
        res = pool.map(work, range(s0, s0 + n), chunksize=4)
    for j, lab in ((1, "clean"), (6, "noise %.1f A" % NOISE)):
        fails = [(r[0], r[j + 3], round(r[j + 4], 3), r[j + 1], round(r[j + 2], 2)) for r in res if r[j + 1]]
        mv = sorted(r[j + 2] for r in res)
        print("%-9s n %d mean %.2f gate fails %d | lowest V %s | stints below 395 V %d" % (lab, n, np.mean([r[j] for r in res]), len(fails), " ".join("%.2f" % v for v in mv[:6]), sum(v < 395 for v in mv)))
        if fails: print("   fails:", fails)
