"""nnx_check.py [n] [workers] - parity: nnx_core.py with NET = None (teacher decides) must reproduce its teacher file
(m3 -> driver_mode_v2.py, m4 / m4p / m2 / m2p -> model4_human(_pedal).py / model2_human(_pedal).py, m4old -> human_aware.py).  Same stints (generated 6200000+ and public ds1) and the same human seeds."""
import sys, os
import numpy as np
from multiprocessing import Pool
import nnx_lib as L
import human_sim as hs

CASES = [("m3", "driver_mode_v2.py", {}, "perfect", False),
         ("m4", "model4_human.py", {}, "typical", False),
         ("m4", "model4_human.py", {}, "tired", False),
         ("m4p", "model4_human_pedal.py", {}, "typical", True),
         ("m2", "model2_human.py", {}, "good", False),
         ("m2p", "model2_human_pedal.py", {}, "tired", True),
         ("m4old", "human_aware.py", {}, "typical", False)]


def work(job):
    ci, seed = job
    model, f, cfg, level, pedal = CASES[ci]
    r1, _ = L.run(seed, model, level=level, hseed=3)
    m = hs._fresh_module(os.path.join(L.HERE, f))
    if hasattr(m, "Policy"):
        m._POLICY = m.Policy(cfg) if cfg else m.Policy()
    sc = L.stint(seed)
    g = seed >= 0
    ocv = hs.fs.ocv if g else hs.ocv_test
    rng = np.random.default_rng([1 if g else 0, int(sc.sid), 3])
    st = hs.run(sc, hs.track(), step_fn=m.step, human=L.levels()[level], rng=rng, pedal=pedal, ocv=ocv)
    r2 = hs.score(st, hs.baseline(sc, hs.track(), ocv=ocv))
    return ci, seed, r1["total"], r2["total"]


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    nw = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    jobs = [(ci, s) for ci in range(len(CASES)) for s in [-1] + list(range(6200000, 6200000 + n))]
    bad = 0
    with Pool(nw, initializer=L.priority) as pool:
        for ci, s, a, b in pool.imap_unordered(work, jobs):
            ok = abs(a - b) < 1e-9
            bad += not ok
            print("%-4s %-8s stint %8d  nnx %.6f  teacher %.6f  %s" % (CASES[ci][0], CASES[ci][3], s, a, b, "OK" if ok else "DIFF"), flush=True)
    print("mismatches", bad)
