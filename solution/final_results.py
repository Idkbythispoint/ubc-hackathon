"""final_results.py - build solution/runs_local/final/results.json from the final common evaluation (nothing typed by hand).

Inputs (all in runs_local/final/):
  official_<id>.json   official test.py, public stints, no pedal key (run_official.sh)
  final_pub.json       ha_eval.py pub, levels perfect (seed 0) / good / typical / tired (human seeds 0-9)
  final_gen.json       ha_eval.py gen, stints 7300000-7300099, perfect (seed 0) / good / typical / tired (seeds 0-2)
  strats.json          id -> file / pedal
  timing.txt           (optional) st_timing.py lines, one file at a time
Human-in-the-loop numbers are OUR harness (human_sim.py), NOT the official score.

  ../.venv/Scripts/python.exe final_results.py [--partial]
"""
import os, sys, json, time, hashlib
from collections import defaultdict
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "runs_local", "final")
LONG = {"ds1_unmanaged": "ds1", "ds2_lift_coast": "ds2", "ds3_hard_push": "ds3", "ds4_noisy_ir": "ds4",
        "ds5_time_optimal": "ds5"}
W = {"ds1": 1.0, "ds2": 1.0, "ds3": 1.2, "ds4": 1.2, "ds5": 1.1}
LEVELS = ["perfect", "good", "typical", "tired"]


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def official(mid):
    p = os.path.join(D, "official_%s.json" % mid)
    if not os.path.exists(p):
        return None, None
    d = json.load(open(p))
    o = {}; steps = []; ok = True
    for s in d["scenarios"]:
        k = LONG[s["scenario"]]
        if s["passed_gate"]:
            o[k] = s["score_total"]
        else:
            o[k] = {"fail": s["failure_reason"]}; ok = False
        steps.append(s["avg_step_ms"])
    o["weighted"] = d["weighted_auto_score_85"]
    o["gates_pass"] = ok
    return o, max(steps)


EXTRA = {}


def paired(gn, a, b, lv):
    A, B = defaultdict(list), defaultdict(list)
    for r in gn:
        if r["level"] == lv and r["strat"] in (a, b):
            (A if r["strat"] == a else B)[r["stint"]].append(r["total"])
    d = np.array([np.mean(A[s]) - np.mean(B[s]) for s in A if s in B])
    return dict(diff=round(float(d.mean()), 4), se=round(float(d.std(ddof=1) / len(d) ** 0.5), 4), n=len(d)) if len(d) > 1 else None


def human_pub(rows):
    out = {}
    for lv in LEVELS:
        rr = [r for r in rows if r["level"] == lv]
        if not rr:
            continue
        per = {}; tot = 0.0; complete = True
        for long, k in LONG.items():
            x = [r for r in rr if r["stint"] == long]
            if not x:
                complete = False; continue
            if all(r["fails"] for r in x):
                per[k] = {"fail": ";".join(sorted(set(str(f) for r in x for f in (r["fails"] if isinstance(r["fails"], list) else [r["fails"]]))))}
                v = 0.0
            else:
                v = float(np.mean([r["total"] for r in x])); per[k] = round(v, 4)
            tot += W[k] * v
        seeds = sorted(set(r["seed"] for r in rr))
        out[lv] = dict(weighted=round(tot / sum(W.values()), 4) if complete else None, per_stint=per,
                       fails=sum(1 for r in rr if r["fails"]), n_seeds=len(seeds))
        EXTRA.setdefault("human_pub", {})[lv] = dict(n_runs=len(rr), min_v=round(min(r["min_v"] for r in rr), 2))
    return out


def gen(rows):
    out = {}
    for lv in LEVELS:
        rr = [r for r in rows if r["level"] == lv]
        if not rr:
            continue
        by = defaultdict(list)
        for r in rr:
            by[r["stint"]].append(r["total"])
        m = np.array([np.mean(v) for v in by.values()])     # per-stint mean over human seeds; SE over stints
        out[lv] = dict(mean=round(float(m.mean()), 4), se=round(float(m.std(ddof=1) / len(m) ** 0.5), 4) if len(m) > 1 else None,
                       n=len(m), fails=sum(1 for r in rr if r["fails"]), min_v=round(min(r["min_v"] for r in rr), 2))
        EXTRA.setdefault("gen", {})[lv] = dict(n_runs=len(rr), n_seeds=len(set(r["seed"] for r in rr)),
                                               fail_stints=sorted(set(int(r["stint"]) for r in rr if r["fails"])),
                                               fail_gates=sorted(set(str(g) for r in rr for g in (r["fails"] or []))))
    return out


def main():
    partial = "--partial" in sys.argv
    strats = json.load(open(os.path.join(D, "strats.json")))
    pub = json.load(open(os.path.join(D, "final_pub.json")))["rows"] if os.path.exists(os.path.join(D, "final_pub.json")) else []
    gn = json.load(open(os.path.join(D, "final_gen.json")))["rows"] if os.path.exists(os.path.join(D, "final_gen.json")) else []
    timing = {}
    tp = os.path.join(D, "timing.txt")
    if os.path.exists(tp):
        for ln in open(tp):
            p = ln.split()
            if len(p) > 10 and p[0].endswith(".py"):
                t = timing.setdefault(p[0], dict(mean_ms=0.0, max_ms=0.0, p99_ms=0.0))
                t["mean_ms"] = max(t["mean_ms"], float(p[5])); t["p99_ms"] = max(t["p99_ms"], float(p[8]))
                t["max_ms"] = max(t["max_ms"], float(p[11]))
    models = {}; md5s = {}; step = {}; checks = []; extra = {}
    for mid, sp in strats.items():
        f = sp["file"]
        md5s[f] = md5(os.path.join(HERE, f))
        off, st = official(mid)
        step[mid] = st
        EXTRA.clear()
        e = dict(file=f, official=off,
                 human_pub=human_pub([r for r in pub if r["strat"] == mid]) or None,
                 gen=gen([r for r in gn if r["strat"] == mid]) or None)
        models[mid] = e
        extra[mid] = dict(pedal_in_harness=bool(sp.get("pedal")), **{k: dict(v) for k, v in EXTRA.items()})
        # check: harness perfect level reproduces official test.py (non-pedal files)
        hp = (e["human_pub"] or {}).get("perfect")
        if off and hp and not sp.get("pedal"):
            for k in W:
                a = off.get(k); b = hp["per_stint"].get(k)
                if isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) > 0.006:
                    checks.append("MISMATCH %s %s official %.2f harness-perfect %.4f" % (mid, k, a, b))
    nonped = [m for m, sp in strats.items() if not sp.get("pedal") and models[m]["official"] and (models[m]["human_pub"] or {}).get("perfect")]
    if not any(c.startswith("MISMATCH") for c in checks):
        checks.append("harness perfect level == official test.py per stint (within 0.006) for all %d non-pedal files" % len(nonped))
    # check: pedal files play their partner exactly in test.py
    for p, q in (("m2s_p", "m2s"), ("m4s_p", "m4s"), ("m2n_p", "m2n"), ("m4n_p", "m4n")):
        a, b = (models.get(p) or {}).get("official"), (models.get(q) or {}).get("official")
        if a and b:
            same = all(a.get(k) == b.get(k) for k in W)
            checks.append("official %s == %s per stint: %s" % (p, q, same))
    meta = dict(
        date=time.strftime("%Y-%m-%d %H:%M BCDT"),
        protocol=("official: test.py on the 5 public stints, no pedal key, run locally. human_pub: our harness "
                  "human_sim.py/ha_eval.py (NOT the official score) on the 5 public stints, weighted as test.py, "
                  "perfect = seed 0, good/typical/tired = human seeds 0-9. gen: our harness on generated stints "
                  "7300000-7300099 (never used for tuning), perfect = seed 0, good/typical/tired = human seeds 0-2; "
                  "mean over stints of the per-stint mean, se over the 100 stints, fails counts runs, min_v over all runs. "
                  "Pedal files (*_p) carry the added key driver_lift in the harness only; official runs have no pedal key."),
        levels="perfect = official driver; good lift 0.30+-0.06 s, release 0.35+-0.08 s, miss 1 %; typical 0.45/0.50 s, "
               "miss 3 %; tired 0.60/0.70 s, miss 7 % (human_sim.LEVELS)",
        commit_note="not committed by this agent; md5s of every evaluated file are in meta.md5 (box copy identical)",
        notes=dict(
            gen_scoring="a run that breaks a gate scores 0 and is included in the mean; gates broken in gen runs: %s"
                        % sorted(set(g for x in extra.values() for v in (x.get("gen") or {}).values() for g in v["fail_gates"])),
            step_official="official test.py avg_step_ms, max over the 5 stints (4 test.py runs in parallel, so a ceiling): "
                          "highest %.3f ms (%s)" % (max(v for v in step.values() if v is not None),
                                                    max((v, k) for k, v in step.items() if v is not None)[1]),
            step_max_single_process="single-process slowest step on the public stints (st_timing.py): over 100 ms for %s; "
                                    "the others' slowest: %s" % (
                ", ".join(sorted(f for f, t in timing.items() if t["max_ms"] > 100)) or "none",
                ", ".join("%s %.1f ms" % (f, t["max_ms"]) for f, t in timing.items() if t["max_ms"] <= 100))),
        pub_seeds="human seeds 0-9 (perfect: seed 0)", gen_stints="100 (7300000-7300099)", gen_seed0=7300000,
        gen_human_seeds="0-2 (perfect: seed 0)", harness="solution/human_sim.py + solution/ha_eval.py, NOT the official score",
        md5=md5s, official_avg_step_ms_max_over_stints=step, step_timing_single_process=timing or None,
        neural_notes={
            "m2n": "nn_m2.py holds the behaviour-cloned network (ES gave no validated gain); same network as nn_m2_bc.py.",
            "m4n": "nn_m4.py holds the behaviour-cloned network (ES gave no validated gain); same network as nn_m4_bc.py.",
            "m2n_p": "file nn_m2_pedal_bc.py: behaviour cloning only, no ES run (nn_m2_pedal.py was not made).",
            "m4n_p": "file nn_m4_pedal_bc.py: behaviour cloning only, no ES run (nn_m4_pedal.py was not made).",
            "m3n": "nn_m3.py = BC then ES; ES gained only with the perfect driver and loses under simulated drivers.",
            "m1n": "nn_perfect.py = BC then ES (evolution strategies).",
            "m2n_bc": "nn_m2_bc.py: the BC network; same network as nn_m2.py (identical scores).",
            "m4n_bc": "nn_m4_bc.py: the BC network; same network as nn_m4.py (identical scores).",
            "m3n_bc": "nn_m3_bc.py: the BC network before ES."},
        checks=checks, extra_per_model=extra,
        paired_gen={"%s - %s" % (a, b): {lv: paired(gn, a, b, lv) for lv in LEVELS}
                    for a, b in (("m2s", "m4s"), ("m2s", "m3s"), ("m4s", "m3s"), ("m2n", "m2s"), ("m4n", "m4s"),
                                 ("m3n", "m3s"), ("m3n_bc", "m3s"), ("m1n", "m1s"), ("m1n_bc", "m1s"), ("m1n", "m1n_bc"),
                                 ("m2s_p", "m2s"), ("m4s_p", "m4s"), ("m2n_p", "m2n"), ("m4n_p", "m4n"), ("m2s", "m1s"))},
        raw=["final_pub.json/.txt", "final_gen.json/.txt", "official_<id>.json/.txt", "strats.json", "run_final.sh",
             "run_official.sh", "timing.txt"])
    if partial:
        meta["partial"] = "PARTIAL: not all runs finished"
    res = dict(models=models, meta=meta)
    json.dump(res, open(os.path.join(D, "results.json"), "w"), indent=1)
    print("\n".join(checks))
    print("%-7s %-24s %8s %8s %8s %8s %8s | %8s %6s %5s %6s" % ("id", "file", "official", "pub_perf", "pub_good",
                                                                "pub_typ", "pub_tired", "gen_typ", "se", "fails", "minV"))
    for mid, e in models.items():
        o = (e["official"] or {}).get("weighted"); hp = e["human_pub"] or {}; g = (e["gen"] or {}).get("typical") or {}
        f = lambda lv: "%8.2f" % hp[lv]["weighted"] if lv in hp and hp[lv]["weighted"] is not None else "       -"
        print("%-7s %-24s %8s %s %s %s %s | %8s %6s %5s %6s" % (mid, e["file"], "%.2f" % o if o is not None else "-",
              f("perfect"), f("good"), f("typical"), f("tired"), "%.2f" % g["mean"] if g else "-",
              "%.2f" % g["se"] if g.get("se") else "-", g.get("fails", "-"), g.get("min_v", "-")))


if __name__ == "__main__":
    main()
