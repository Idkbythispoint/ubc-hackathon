"""regret.py <n> <seed0>: per generated stint, score of pulses-only, forced row mode, and the automatic choice."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None
CF = [("auto", {"row_sust_only": False}), ("pulse", {"row_rule": False}), ("row", {"row_force": True}), ("auto_s", {})]
def work(args):
    global _track
    seed, ci = args
    if _track is None: _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, idx=seed)
    m = h.fresh(**CF[ci][1])
    first = [None]
    P = m._POLICY
    def step(tel, trk):
        o = m.step(tel, trk)
        if first[0] is None and P.row_mode: first[0] = tel["lap"]
        return o
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=step))
    lap = np.asarray(sc.lap); dE = np.asarray(sc.dE)
    le = [dE[lap == l].sum() / 5.04 * 100 for l in sorted(set(lap))]
    return seed, ci, sc.kind, r["total"], r["base_soc"], r["dt"], r["soc"] - r["base_soc"], r["events"], first[0], le, bool(r["fails"])
if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]) if len(sys.argv) > 2 else 70000
    with Pool(16) as pool:
        res = pool.map(work, [(s, ci) for s in range(s0, s0 + n) for ci in range(len(CF))], chunksize=2)
    by = {}
    for seed, ci, kind, tot, b, dt, g, ev, first, le, fail in res:
        by.setdefault(seed, {"kind": kind, "b": b, "le": le})[CF[ci][0]] = (tot, dt, g, ev, first, fail)
    json.dump(by, open("regret_%d_%d.json" % (s0, n), "w"))
    tot = {k: 0.0 for k, _ in CF}; best = 0.0; nfail = 0
    for seed in sorted(by):
        d = by[seed]; b2 = max(d["pulse"][0], d["row"][0]); best += b2
        for k, _ in CF: tot[k] += d[k][0]; nfail += d[k][5]
        flag = "" if d["auto"][0] > b2 - 2.0 else "  <-- regret %.1f" % (b2 - d["auto"][0])
        print("%d %-9s base %6.1f | pulse %.1f row %.1f | auto %.1f (row from lap %s, dt %+.1f g %.1f) auto_s %.1f (lap %s)%s | %s" % (
            seed, d["kind"], d["b"], d["pulse"][0], d["row"][0], d["auto"][0], d["auto"][4], d["auto"][1], d["auto"][2], d["auto_s"][0], d["auto_s"][4], flag,
            " ".join("%.1f" % x for x in d["le"])))
    print("MEANS", {k: round(v / len(by), 2) for k, v in tot.items()}, "best-of-two %.2f" % (best / len(by)), "fails", nfail)
