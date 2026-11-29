"""wf2_derate_diag.py <n> <seed0> <kinds> [cfg json] [out.json]

Size of the forced-derate problem on generated stints (shipped file unless cfg has "path").
Per stint: score, dt, gain, forced (derate) ticks, and the TRUE cost of the forced lifts, found by replaying
the same cue trace with the derate rows set to 0 (open loop, gates ignored).
Foreseeability: lap of the first derate tick against the lap from which the pack resistance and the
lap style are at their final values (from sc.plan)."""
import sys, json, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_track = None


def work(args):
    global _track
    seed, kind, cfg = args
    if _track is None:
        _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, kind=None if kind == "mix" else kind, idx=seed)
    cfg = dict(cfg)
    path = cfg.pop("path", None)
    m = h.fresh(path=path, **cfg)
    cues, reas = [], []

    def stepw(tel, trk):
        o = m.step(tel, trk)
        cues.append(int(o.get("lift_cue", 0)))
        reas.append(o.get("cue_reason", ""))
        return o
    st = fs.run(sc, _track, step_fn=stepw)
    r = fs.score(sc, _track, st)
    p = m._POLICY
    der = np.array([x == "derate" for x in reas])
    c2 = [0 if der[i] else cues[i] for i in range(len(cues))]
    st2 = fs.run(sc, _track, cues=c2)
    r2 = fs.score(sc, _track, st2)
    laps = np.array(sc.lap)
    per_lap = [int(der[laps == L].sum()) for L in range(1, 23)]
    first = next((L for L in range(1, 23) if per_lap[L - 1] > 0), None)
    plan = sc.plan
    ir_final = next(L for L in range(22, 0, -1) if plan[L - 1][1] != plan[21][1]) + 1 if any(q[1] != plan[21][1] for q in plan) else 1
    st_final = next(L for L in range(22, 0, -1) if plan[L - 1] != plan[21]) + 1 if any(q != plan[21] for q in plan) else 1
    return dict(seed=seed, kind=kind, tot=r["total"], pace=r["pace"], en=r["energy"], f1=r["f1"], ch=r["chatter"],
                fail=bool(r["fails"]), dt=r["dt"], gain=r["soc"] - r["base_soc"], base=r["base_soc"], minv=r["min_v"],
                soc=r["soc"], n_row=p.n_row, n_der=int(der.sum()), dt_nof=r2["dt"], gain_nof=r2["soc"] - r2["base_soc"],
                minv_nof=r2["min_v"], per_lap=per_lap, first=first, ir_final=ir_final, st_final=st_final,
                ir_last=plan[21][1], style_last=plan[21][0], price_log=[x[1] for x in p.log])


if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); kinds = sys.argv[3].split(",")
    cfg = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
    outp = sys.argv[5] if len(sys.argv) > 5 else None
    jobs = [(s, kind, cfg) for ki, kind in enumerate(kinds) for s in range(s0 + ki * n, s0 + ki * n + n)]
    with Pool(24) as pool:
        res = pool.map(work, jobs, chunksize=1)
    if outp:
        json.dump(res, open(outp, "w"))
    for kind in kinds:
        R = [x for x in res if x["kind"] == kind]
        row = [x for x in R if x["n_row"] > 500]
        der = [x for x in row if x["n_der"] > 0]
        tgt = [x for x in row if x["dt"] > 3.0 and x["gain"] > 25.0 and x["n_der"] > 0]
        print("== %s: n %d, row-mode %d, row with derates %d, row & dt>3 & gain>25 & derates %d" % (kind, len(R), len(row), len(der), len(tgt)))
        print("   mean total all %.3f | row %.3f | fails %d" % (np.mean([x["tot"] for x in R]), np.mean([x["tot"] for x in row]) if row else 0, sum(x["fail"] for x in R)))
        if tgt:
            f = lambda k: np.mean([x[k] for x in tgt])
            fs_s = np.mean([x["dt"] - x["dt_nof"] for x in tgt]); fs_e = np.mean([x["gain"] - x["gain_nof"] for x in tgt])
            print("   target block: tot %.2f pace %.2f dt %.2f gain %.2f n_der %.0f | forced: %.2f s, %.2f %% SoC (true, replay)" % (
                f("tot"), f("pace"), f("dt"), f("gain"), f("n_der"), fs_s, fs_e))
            for pm in (2.5, 4.0):
                b = [1.5 * min(x["dt"] - 3.0, (x["gain"] - 25.0) / pm) for x in tgt]
                print("   bound 1.5*min(dt-3, excess/%.1f): mean over block %.3f, per stint of kind %.3f, per row stint %.3f" % (
                    pm, np.mean(b), np.sum(b) / len(R), np.sum(b) / max(1, len(row))))
            b2 = [1.5 * min(x["dt"] - 3.0, x["dt"] - x["dt_nof"]) for x in tgt]
            print("   if all forced seconds vanished (impossible): %.3f per block stint, %.3f per stint of kind" % (np.mean(b2), np.sum(b2) / len(R)))
        if der:
            lead_ir = [x["first"] - x["ir_final"] for x in der]
            lead_st = [x["first"] - x["st_final"] for x in der]
            left = [23 - x["first"] for x in der]
            print("   derate stints: first derate lap - final-IR lap: median %.1f (p10 %.1f p90 %.1f); - final-style lap: median %.1f (p10 %.1f p90 %.1f); laps left incl. first: median %.1f" % (
                np.median(lead_ir), np.percentile(lead_ir, 10), np.percentile(lead_ir, 90),
                np.median(lead_st), np.percentile(lead_st, 10), np.percentile(lead_st, 90), np.median(left)))
            pl = np.array([x["per_lap"] for x in der]).mean(0)
            print("   mean derate ticks per lap (laps 12-22): " + " ".join("%.0f" % v for v in pl[11:]))
