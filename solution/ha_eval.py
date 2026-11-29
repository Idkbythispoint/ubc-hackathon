"""ha_eval.py - human-in-the-loop batch evaluation of configurable strategies (NOT the official score).

  ha_eval.py <pub|gen> '<json {name: {"file": .., "cfg": {..}, "pedal": 0/1}}>' '<levels>' <n_seeds> <out.json> [workers]
             [--n=100 --seed0=5400000]

file: a strategy file in solution/ (team_submission.py, driver_mode_v2.py, human_aware.py, ...).
cfg:  for files with a Policy(cfg) class (driver_mode_v2.py, human_aware.py): overrides of CONFIG.
pedal: 1 = the telemetry carries the added key "driver_lift" (not in the official data).
Same stints and same human seeds (common random numbers) for every strategy.
"""
import os, sys, json, time
from multiprocessing import Pool
import numpy as np
import human_sim as hs

HERE = os.path.dirname(os.path.abspath(__file__))
_S = {}


def init(strats):
    _S.update(strats)
    try:
        import psutil
        psutil.Process().nice(psutil.HIGH_PRIORITY_CLASS if os.name == "nt" else -5)
    except Exception:
        pass


def make(spec):
    m = hs._fresh_module(os.path.join(HERE, spec["file"]))
    if spec.get("cfg") and hasattr(m, "Policy"):
        m._POLICY = m.Policy(spec["cfg"])
    return m


def work(job):
    kind, sid, name, level, seed = job
    spec = _S[name]
    L = hs.load_levels()
    sc = hs.public()[sid] if kind == "pub" else hs.generated(sid)
    gen_stint = kind == "gen"
    ocv = hs.fs.ocv if gen_stint else hs.ocv_test
    rng = np.random.default_rng([1 if gen_stint else 0, int(sc.sid), int(seed)])
    m = make(spec)
    t0 = time.time()
    st = hs.run(sc, hs.track(), step_fn=m.step, human=L[level], rng=rng, pedal=bool(spec.get("pedal")), ocv=ocv)
    r = hs.score(st, hs.baseline(sc, hs.track(), ocv=ocv))
    extra = {}
    P = getattr(m, "_POLICY", None)
    if P is not None and hasattr(P, "don"):
        extra = dict(don=float(np.median(P.don)) if P.don else None, doff=float(np.median(P.doff)) if P.doff else None,
                     n_don=len(P.don), h_miss=P.h_miss, h_blocks=P.h_blocks)
    return dict(stint=sid, kind=getattr(sc, "kind", "public"), strat=name, level=level, seed=seed, total=r["total"],
                total_raw=r["total_raw"], pace=r["pace"], energy=r["energy"], chatter=r["chatter"], f1pts=r["f1pts"],
                events=r["events"], dt=r["dt"], saved=r["saved"], min_v=r["min_v"], fails=r["fails"], human=st["human"],
                secs=time.time() - t0, **extra)


W = {"ds1_unmanaged": 1.0, "ds2_lift_coast": 1.0, "ds3_hard_push": 1.2, "ds4_noisy_ir": 1.2, "ds5_time_optimal": 1.1}


def summary(rows, mode):
    from collections import defaultdict
    by = defaultdict(list)
    for r in rows:
        by[(r["strat"], r["level"], r["stint"])].append(r)
    names = []; levels = []
    for r in rows:
        if r["strat"] not in names: names.append(r["strat"])
        if r["level"] not in levels: levels.append(r["level"])
    out = []
    for lv in levels:
        for s in names:
            if mode == "pub":
                cells = []; tot = 0.0; ws = 0.0
                for t in W:
                    rr = by.get((s, lv, t), [])
                    if rr:
                        v = float(np.mean([x["total"] for x in rr])); cells.append("%5.2f" % v); tot += W[t] * v; ws += W[t]
                    else:
                        cells.append("  -  ")
                nf = sum(1 for t in W for x in by.get((s, lv, t), []) if x["fails"])
                out.append("%-9s %-14s %s | weighted %6.2f | fails %d" % (lv, s, " ".join(cells), tot / ws if ws else 0, nf))
            else:
                rr = [x for (a, b, _), v in by.items() if a == s and b == lv for x in v]
                tt = np.array([x["total"] for x in rr]); nf = sum(1 for x in rr if x["fails"])
                out.append("%-9s %-14s mean %6.2f se %.2f n %d | fails %d" % (lv, s, tt.mean(), tt.std() / max(1, len(tt)) ** 0.5, len(tt), nf))
    # paired differences vs the first strategy
    if len(names) > 1:
        for lv in levels:
            for s in names[1:]:
                d = []
                for (a, b, t), v in by.items():
                    if a == s and b == lv:
                        base = {x["seed"]: x["total"] for x in by.get((names[0], lv, t), [])}
                        d += [x["total"] - base[x["seed"]] for x in v if x["seed"] in base]
                if d:
                    d = np.array(d)
                    out.append("paired %-9s %s - %s: %+6.3f +- %.3f (n %d)" % (lv, s, names[0], d.mean(), d.std() / len(d) ** 0.5, len(d)))
    return "\n".join(out)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = dict(a[2:].split("=", 1) if "=" in a else (a[2:], "1") for a in sys.argv[1:] if a.startswith("--"))
    mode, strats, levels, nseed, out = args[0], json.loads(args[1]), args[2].split(","), int(args[3]), args[4]
    nw = int(args[5]) if len(args) > 5 else 6
    LV = hs.load_levels()
    stints = list(hs.public()) if mode == "pub" else list(range(int(flags.get("seed0", 5400000)), int(flags.get("seed0", 5400000)) + int(flags.get("n", 100))))
    jobs = []
    for lv in levels:
        seeds = [0] if hs.is_perfect(LV[lv]) else list(range(nseed))
        for sd in seeds:
            for st in stints:
                for name in strats:
                    jobs.append((mode, st, name, lv, sd))
    print("%d jobs, %d workers" % (len(jobs), nw), flush=True)
    res = []; t0 = time.time()
    with Pool(nw, initializer=init, initargs=(strats,)) as pool:
        for i, r in enumerate(pool.imap_unordered(work, jobs, chunksize=1)):
            res.append(r)
            if (i + 1) % 50 == 0 or i + 1 == len(jobs):
                print("done %d / %d  %.0fs" % (i + 1, len(jobs), time.time() - t0), flush=True)
                json.dump(dict(mode=mode, strats=strats, argv=sys.argv, rows=res), open(out, "w"))
    json.dump(dict(mode=mode, strats=strats, argv=sys.argv, levels={k: LV[k] for k in levels}, rows=res), open(out, "w"))
    s = summary(res, mode)
    print(s)
    open(out.replace(".json", ".txt"), "w").write(s + "\n")
