"""paired_gen.py <n> <seed0> <kind|mix> '<json {name: cfg}>' <out.json> [workers]
Paired comparison on generated stints (first variant = reference), with a per-stint dump.
A cfg may hold "path" (strategy file, default team_submission.py).  Prints the mean score, gate
failures, lowest voltage / final SoC, and the paired difference overall, for row-mode stints and
per stint kind, split into pace / energy / chatter / lift-window points."""
import sys, json, os, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
HERE = os.path.dirname(os.path.abspath(__file__))
_track = None


def low():
    """Process priority for the batch: high (user's instruction of 2026-11-28; it was idle before).
    PG_PRIORITY=idle|normal|high overrides."""
    try:
        import ctypes
        k = ctypes.windll.kernel32
        cls = {"idle": 0x40, "normal": 0x20, "high": 0x80}.get(os.environ.get("PG_PRIORITY", "high"), 0x80)
        k.SetPriorityClass(k.GetCurrentProcess(), cls)
    except Exception:
        pass


def work(args):
    global _track
    seed, kind, name, cfg = args
    cfg = dict(cfg)
    if "path" in cfg:
        cfg["path"] = os.path.join(HERE, cfg["path"])
    if _track is None:
        _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, kind=None if kind == "mix" else kind, idx=seed)
    m = h.fresh(**cfg)
    flag = [False]

    def step(tel, trk):
        o = m.step(tel, trk)
        if m._POLICY.row_mode:
            flag[0] = True
        return o
    r = fs.score(sc, _track, fs.run(sc, _track, step_fn=step))
    return dict(seed=seed, name=name, kind=sc.kind, total=r["total"], base_soc=r["base_soc"], fails=list(r["fails"]),
                dt=r["dt"], min_v=r["min_v"], soc=r["soc"], pace=r["pace"], energy=r["energy"], chatter=r["chatter"],
                f1=r["f1"], events=r["events"], row_used=flag[0])


if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); kind = sys.argv[3]; V = json.loads(sys.argv[4]); out = sys.argv[5]
    nw = int(sys.argv[6]) if len(sys.argv) > 6 else 5
    jobs = [(s, kind, k, c) for s in range(s0, s0 + n) for k, c in V.items()]
    res = []
    low()
    with Pool(nw, initializer=low) as pool:
        for i, r in enumerate(pool.imap_unordered(work, jobs, chunksize=2)):
            res.append(r)
            if (i + 1) % 100 == 0:
                print("done %d / %d" % (i + 1, len(jobs)), flush=True)
    json.dump({"n": n, "seed0": s0, "kind": kind, "variants": V, "rows": res}, open(out, "w"))
    names = list(V)
    by = {nm: {r["seed"]: r for r in res if r["name"] == nm} for nm in names}
    b0 = by[names[0]]
    for nm in names:
        rr = list(by[nm].values())
        print("%-10s mean %.3f | fails %d | minV %.1f minSoC %.2f | dt>3 %d | mean dt %.2f | row stints %d" % (
            nm, np.mean([r["total"] for r in rr]), sum(1 for r in rr if r["fails"]), min(r["min_v"] for r in rr),
            min(r["soc"] for r in rr), sum(1 for r in rr if r["dt"] > 3.0), np.mean([r["dt"] for r in rr]),
            sum(1 for r in rr if r["row_used"])), flush=True)
    kinds = sorted({r["kind"] for r in b0.values()})
    sel = [("ALL", lambda r: True), ("row", lambda r: r["row_used"]), ("pulse", lambda r: not r["row_used"])]
    sel += [("row/" + k, (lambda k: lambda r: r["row_used"] and r["kind"] == k)(k)) for k in kinds]
    for nm in names[1:]:
        for lab, f in sel:
            ks = [k for k in b0 if f(b0[k])]
            if len(ks) < 2:
                continue
            d = np.array([by[nm][k]["total"] - b0[k]["total"] for k in ks])
            comp = " ".join("%s %+.3f" % (c, np.mean([by[nm][k][c] - b0[k][c] for k in ks])) for c in ("pace", "energy", "chatter", "f1", "dt"))
            dv = np.array([by[nm][k]["min_v"] - b0[k]["min_v"] for k in ks])
            print("%-10s [%-14s n %4d]: %+.4f +- %.4f (%d differ, worst %+.2f best %+.2f) | %s | dminV worst %+.2f" % (
                nm, lab, len(ks), d.mean(), d.std(ddof=1) / len(d) ** 0.5, int((np.abs(d) > 1e-6).sum()),
                d.min(), d.max(), comp, dv.min()), flush=True)
