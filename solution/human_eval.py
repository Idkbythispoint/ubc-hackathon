"""human_eval.py - batch runner for human_sim.py.

  human_eval.py pub '<strategies>' '<levels>' <n_seeds> <out.json> [workers] [--pedal] [--levels=file.json]
  human_eval.py gen '<strategies>' '<levels>' <n_seeds> <out.json> [workers] --n=100 --seed0=5400000 [--pedal]

strategies: comma list of sub, v2 (human_dmv2_snapshot.py), v2live (driver_mode_v2.py), dme (dm_edges copy; ds1/ds5 only).
levels: comma list of names from human_sim.load_levels() (perfect is deterministic: run with seed 0 only).
Human seeds 0..n_seeds-1.  Generated stints: gen.random_scenario(default_rng(seed), track, kind=None) (kind mix).
"""
import os, sys, json, time
from multiprocessing import Pool
import numpy as np
import human_sim as hs

HERE = os.path.dirname(os.path.abspath(__file__))
_OPT = {}


def init(opt):
    _OPT.update(opt)


def work(job):
    kind, sid, strat, level, seed = job
    L = hs.load_levels(_OPT.get("levels"))
    if kind == "pub":
        sc = hs.public()[sid]
    else:
        sc = hs.generated(sid)
    t0 = time.time()
    for attempt in range(6):          # the PC can run short of commit memory while other jobs run: retry the job
        try:
            r = hs.evaluate(sc, strat, level, seed, pedal=_OPT.get("pedal", False), gen_stint=(kind == "gen"), levels=L)
            break
        except MemoryError:
            if attempt == 5:
                raise
            time.sleep(20)
    return dict(stint=sid, kind=getattr(sc, "kind", "public"), strat=strat, level=level, seed=seed, total=r["total"],
                total_raw=r["total_raw"], pace=r["pace"], energy=r["energy"], chatter=r["chatter"], f1pts=r["f1pts"], f1=r["f1"],
                events=r["events"], dt=r["dt"], saved=r["saved"], base_soc=r["base_soc"], soc=r["soc"], min_v=r["min_v"],
                max_p=r["max_p"], fails=r["fails"], human=r["human"], secs=time.time() - t0, pedal=_OPT.get("pedal", False))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = dict(a[2:].split("=", 1) if "=" in a else (a[2:], "1") for a in sys.argv[1:] if a.startswith("--"))
    mode, strats, levels, nseed, out = args[0], args[1].split(","), args[2].split(","), int(args[3]), args[4]
    nw = min(5, int(args[5]) if len(args) > 5 else 4)
    opt = dict(pedal="pedal" in flags, levels=flags.get("levels"))
    jobs = []
    if mode == "pub":
        stints = list(hs.public())
    else:
        s0 = int(flags.get("seed0", 5400000)); stints = list(range(s0, s0 + int(flags.get("n", 100))))
    for lv in levels:
        seeds = [0] if hs.is_perfect(hs.load_levels(opt["levels"])[lv]) else list(range(nseed))
        for sd in seeds:
            for st in stints:
                for sg in strats:
                    if sg == "dme" and st not in ("ds1_unmanaged", "ds5_time_optimal"):
                        continue
                    jobs.append((mode, st, sg, lv, sd))
    print("%d jobs, %d workers" % (len(jobs), nw), flush=True)
    res = []; t0 = time.time()
    with Pool(nw, initializer=init, initargs=(opt,)) as pool:
        for i, r in enumerate(pool.imap_unordered(work, jobs, chunksize=1)):
            res.append(r)
            if (i + 1) % 100 == 0 or i + 1 == len(jobs):
                print("done %d / %d  %.0fs" % (i + 1, len(jobs), time.time() - t0), flush=True)
                json.dump(dict(mode=mode, opt=opt, argv=sys.argv, rows=res), open(out, "w"))
    json.dump(dict(mode=mode, opt=opt, argv=sys.argv, levels=hs.load_levels(opt["levels"]), rows=res), open(out, "w"))
    print("wrote %s" % out)
