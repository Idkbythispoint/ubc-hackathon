"""dm_gen.py <n> <seed0> <kind|mix> '<json {name: cfg}>' <out.json> [workers]
The few-block "driver mode" planner of driver_mode.py as a fastsim step function, run paired
against the submission on generated stints (first variant = reference).

A cfg with "dm": true runs the driver mode: cand_v10.py underneath (only for its per-row values,
_rowval), its cue replaced by the planner.  Keys: p, c, slack, drop, match (as driver_mode.py) and
  follow : list of cand_v10 cue_reason values whose cue is passed through (OR-ed with the planner
           cue), e.g. ["limp", "derate"]: the strategy's own SoC / voltage protection.  Default [].
  writeback : 1 = after each step set cand_v10's prev_coast to the cue really applied (its power calibration
              and speed bookkeeping are gated on it); 2 = also prev_out.  Default 0 (as driver_mode.py).
  shield    : volts; own copy of cand_v10's voltage derate run on the planner's cue (hold 4+1 ticks), using
              cand_v10's calibration state.  Default None (off).
  strat_cfg : CONFIG overrides for cand_v10 underneath, e.g. {"v_guard_margin": 8.0}.
A cfg without "dm" is passed to harness.fresh (empty = the submission).
Fastsim's telemetry has lap, lap_distance_m, throttle_pct, brake_pct, total_laps (= logged laps);
the track row has dist_to_next_brake_m: all the planner needs."""
import sys, json, os, importlib.util
import numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
from hind_blocks3 import viterbi_exact
from paired_gen import low
HERE = os.path.dirname(os.path.abspath(__file__))
_track = None
_n = [0]


def make_dm(cfg):
    p, c, slack, drop = cfg["p"], cfg["c"], cfg.get("slack", 0.0), cfg.get("drop", 9.9)
    match = cfg.get("match", 0)
    follow = set(cfg.get("follow", []))
    shield = cfg.get("shield")             # volts: own voltage derate on the planner's cue (None = off)
    wb = int(cfg.get("writeback", 0))     # 1: write the applied coast flag back into cand_v10; 2: also its prev_out
    _n[0] += 1
    sp = importlib.util.spec_from_file_location("strat_dmg_%d" % _n[0], os.path.join(HERE, "cand_v10.py"))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    orig = m.Policy.__dict__["_rowval"]; f = orig.__func__ if isinstance(orig, staticmethod) else orig
    last = [None]

    def wrap(*a, **k):
        r = f(*a, **k); last[0] = r; return r
    m.Policy._rowval = staticmethod(wrap)
    m.CONFIG.update(cfg.get("strat_cfg", {}))     # CONFIG overrides for the strategy underneath (e.g. v_guard_margin)
    m._POLICY = m.Policy()
    S = dict(lap=None, rows=[], blocks=[], bi=0, on=False, cum=0.0, peak=0.0, cur=None, mem=[], err=[], d_off=-1e9, k=-1, tr=[],
             n_follow=0, reasons={}, out_prev=0)

    def plan(rows):
        d = np.array([r[0] for r in rows]); v = np.array([r[1] for r in rows]); far = np.array([r[2] for r in rows])
        cue = viterbi_exact(v, c, far)
        e = np.diff(np.concatenate([[0], cue, [0]])); on = np.flatnonzero(e == 1); of = np.flatnonzero(e == -1) - 1
        return [(float(d[a]), float(d[b])) for a, b in zip(on, of) if d[b] >= d[a]]

    def step(tel, trk):
        last[0] = None
        o = m.step(tel, trk) or {}
        laps = int(tel.get("total_laps", 22))
        lap = int(tel["lap"]); d = float(tel["lap_distance_m"]); dnb = float(trk["dist_to_next_brake_m"]); brk = float(tel["brake_pct"])
        win = 10.0 <= dnb <= 85.0 and brk == 0
        fv = (12.8 if win else -4.0) / (laps * 700.0)
        val = (last[0][0] + fv - p * last[0][1]) if last[0] is not None else fv
        thr = float(tel["throttle_pct"])
        if lap != S["lap"]:
            if S["lap"] is not None and len(S["rows"]) > 300:
                S["blocks"] = plan(S["rows"])
                if match:
                    dd = np.array([r[0] for r in S["rows"]]); oo = np.argsort(dd)
                    S["mem"].append((dd[oo], np.array(S["tr"])[oo], S["blocks"]))
                    S["mem"] = S["mem"][-match:]
            S["lap"] = lap; S["rows"] = []; S["bi"] = 0; S["tr"] = []; S["err"] = [0.0] * len(S["mem"]); S["d_off"] = -1e9
        S["rows"].append((d, val, dnb > 90.0)); S["tr"].append((thr, 1.0 if brk > 0 else 0.0))
        if match and S["mem"]:
            for k, (dm, tm, _b) in enumerate(S["mem"]):
                j = min(len(dm) - 1, int(np.searchsorted(dm, d)))
                S["err"][k] += abs(thr - tm[j, 0]) / 100.0 + abs((1.0 if brk > 0 else 0.0) - tm[j, 1])
            kb = len(S["mem"]) - 1
            for k in range(len(S["mem"]) - 1, -1, -1):
                if S["err"][k] < S["err"][kb] - 1e-9:
                    kb = k
            if kb != S["k"] or S["bi"] == 0:
                S["k"] = kb; S["blocks"] = S["mem"][kb][2]
                S["bi"] = 0
                while S["bi"] < len(S["blocks"]) and S["blocks"][S["bi"]][0] < S["d_off"]:
                    S["bi"] += 1
        B = S["blocks"]
        if S["on"]:
            a, b = S["cur"]
            S["cum"] += val; S["peak"] = max(S["peak"], S["cum"])
            if slack <= 0.0:
                if d > b: S["on"] = False
            elif (d > b and val <= 0.0) or d > b + slack or S["cum"] < S["peak"] - drop:
                S["on"] = False
            if not S["on"]:
                S["d_off"] = d
        if not S["on"]:
            while S["bi"] < len(B) and d > B[S["bi"]][1]:
                S["bi"] += 1
            if S["bi"] < len(B):
                a, b = B[S["bi"]]
                if (slack <= 0.0 and d >= a) or (slack > 0.0 and d >= a - slack and (val > 0.0 or d >= a + slack)):
                    S["on"] = True; S["cur"] = (a, b); S["bi"] += 1; S["cum"] = val; S["peak"] = val
        out = 1 if S["on"] else 0
        rs = o.get("cue_reason", "")
        if o.get("lift_cue") and rs:
            S["reasons"][rs] = S["reasons"].get(rs, 0) + 1
        if not out and o.get("lift_cue") and rs in follow:
            out = 1; S["n_follow"] += 1
        if shield is not None:
            # own copy of cand_v10's voltage derate (its lines 1325-1378), run on the planner's cue: cand_v10's
            # shield only runs when its OWN cue is off, so with its row cue on it does not protect the planner's 0
            P = m._POLICY; cur = float(tel.get("bus_current_a", 0.0)); soc = float(tel.get("soc_pct", 50.0))
            if brk <= 1.0 and thr > 5.0 and not out:
                SC = m.CONFIG; voc = m.ocv(soc)
                r = max(P.r_est, P.r_now) * SC["r_factor"]
                cs = min(700.0, max(0.0, cur))
                p_raw = max(0.0, cur) * max(350.0, voc - 0.42 * abs(cur)) / 1000.0
                if cs != cur:
                    p_raw = cs * max(350.0, voc - 0.42 * cs) / 1000.0
                p_ub = cs * (588.0 - 0.42 * cs) / 1000.0
                k = max(P.k_pow, P.k_fast)
                risky = P.ticks_in_lap < 25 or abs(P.k_fast - P.k_pow) > 0.03 * P.k_pow
                p_s = p_raw * k * (1.10 if risky else 1.04)
                if P.cal_fresh < SC["seam_samples"] or P.calf_den < SC["seam_den"]:
                    p_s = p_ub
                p_s = min(p_s, p_ub)
                p_w = min(75.0, p_s + 1.8) * 1000.0
                disc = voc * voc - 4.0 * r * p_w
                v_pred = voc - (voc - disc ** 0.5) / 2.0 if disc > 0 else 0.0
                if v_pred < 392.0 + shield:
                    S["dhold"] = 5
                if S.get("dhold", 0) > 0:
                    S["dhold"] -= 1; out = 1; S["n_shield"] = S.get("n_shield", 0) + 1
            else:
                S["dhold"] = 0
        S["out_prev"] = out
        if wb:
            # tell the strategy underneath which cue was really applied: its power calibration (k_pow, k_fast)
            # and speed bookkeeping skip / treat rows by its own prev_coast, which otherwise is its own cue
            P = m._POLICY
            P.prev_coast = bool(out) and thr > 5.0 and brk <= 1.0
            if wb > 1:
                P.prev_out = int(out)
        return {"lift_cue": out}
    return step, S, m


def work(args):
    global _track
    seed, kind, name, cfg = args
    cfg = dict(cfg)
    if _track is None:
        _track = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _track, kind=None if kind == "mix" else kind, idx=seed)
    extra = {}
    if cfg.get("dm"):
        step, S, m = make_dm(cfg)
    else:
        if "path" in cfg:
            cfg["path"] = os.path.join(HERE, cfg["path"])
        m = h.fresh(**cfg); S = None
        reasons = {}

        def step(tel, trk):
            o = m.step(tel, trk)
            if o.get("lift_cue") and o.get("cue_reason"):
                reasons[o["cue_reason"]] = reasons.get(o["cue_reason"], 0) + 1
            return o
    st = fs.run(sc, _track, step_fn=step, record=True)
    rec = st.pop("rec")
    r = fs.score(sc, _track, st)
    cue = rec["cue"].astype(int)
    e = np.diff(np.concatenate([[0], cue, [0]]))
    extra["blocks_per_lap"] = float((e == 1).sum()) / sc.logged_laps
    extra["reasons"] = S["reasons"] if S is not None else reasons
    if S is not None:
        extra["n_follow"] = S["n_follow"]; extra["n_shield"] = S.get("n_shield", 0)
    iv = int(np.argmin(rec["volt"])); extra["min_v_row"] = iv; extra["min_v_lap"] = int(sc.lap[iv])
    extra["max_p"] = float(st["max_p_kw"])
    return dict(seed=seed, name=name, kind=sc.kind, total=r["total"], base_soc=r["base_soc"], fails=list(r["fails"]),
                dt=r["dt"], min_v=r["min_v"], soc=r["soc"], pace=r["pace"], energy=r["energy"], chatter=r["chatter"],
                f1=r["f1"], events=r["events"], row_used=bool(getattr(m._POLICY, "row_mode", False)), **extra)


def summarize(res, names):
    by = {nm: {r["seed"]: r for r in res if r["name"] == nm} for nm in names}
    b0 = by[names[0]]
    for nm in names:
        rr = list(by[nm].values())
        fl = {}
        for r in rr:
            for g in r["fails"]:
                fl[g] = fl.get(g, 0) + 1
        lowc = [r for r in rr if b0[r["seed"]]["base_soc"] < 0]
        print("%-10s n %d mean %.3f (low-charge n %d mean %.3f) | fail stints %d %s | minV %.2f minSoC %.2f | mean events %.1f | pace %.3f en %.3f ch %.3f f1 %.3f | blocks/lap %.1f" % (
            nm, len(rr), np.mean([r["total"] for r in rr]), len(lowc), np.mean([r["total"] for r in lowc]) if lowc else float("nan"),
            sum(1 for r in rr if r["fails"]), fl, min(r["min_v"] for r in rr), min(r["soc"] for r in rr),
            np.mean([r["events"] for r in rr]), np.mean([r["pace"] for r in rr]), np.mean([r["energy"] for r in rr]),
            np.mean([r["chatter"] for r in rr]), np.mean([r["f1"] for r in rr]), np.mean([r["blocks_per_lap"] for r in rr])), flush=True)
        print("%-10s near misses: minV<393 %d, final SoC<3 %d" % (nm, sum(1 for r in rr if r["min_v"] < 393.0), sum(1 for r in rr if r["soc"] < 3.0)))
    sel = [("ALL", lambda r: True), ("low-charge", lambda r: r["base_soc"] < 0), ("base>=0", lambda r: r["base_soc"] >= 0)]
    for nm in names[1:]:
        sel2 = sel + [("both pass", lambda r, nm=nm: not r["fails"] and not by[nm][r["seed"]]["fails"]),
                      ("lowc pass", lambda r, nm=nm: r["base_soc"] < 0 and not r["fails"] and not by[nm][r["seed"]]["fails"])]
        for lab, f in sel2:
            ks = [k for k in b0 if k in by[nm] and f(b0[k])]
            if len(ks) < 2:
                continue
            d = np.array([by[nm][k]["total"] - b0[k]["total"] for k in ks])
            comp = " ".join("%s %+.3f" % (c, np.mean([by[nm][k][c] - b0[k][c] for k in ks])) for c in ("pace", "energy", "chatter", "f1", "dt", "events"))
            print("%-10s [%-10s n %4d]: %+.4f +- %.4f (worst %+.2f best %+.2f) | %s" % (
                nm, lab, len(ks), d.mean(), d.std(ddof=1) / len(d) ** 0.5, d.min(), d.max(), comp), flush=True)
        both = [k for k in b0 if k in by[nm] and by[nm][k]["fails"] and not b0[k]["fails"]]
        print("%-10s fails where ref passes: %s" % (nm, [(k, by[nm][k]["fails"], round(by[nm][k]["min_v"], 2), round(by[nm][k]["soc"], 2)) for k in both]))


def stats(res, pairs):
    """Near misses, dt quantiles, per-kind means, and fix cost (b - a on stints where a passed)."""
    by = {}
    for r in res:
        by.setdefault(r["name"], {})[r["seed"]] = r
    s = by["sub"]; kinds = sorted({r["kind"] for r in s.values()})
    for nm, rr in by.items():
        mv = np.array([r["min_v"] for r in rr.values()]); dt = np.array([r["dt"] for r in rr.values()])
        print("%-8s minV<396 %2d <400 %2d | dt q10/50/90/max %s, dt>3 %d, dt>10 %d | limp rows %d | by kind %s" % (
            nm, (mv < 396).sum(), (mv < 400).sum(), np.round(np.percentile(dt, [10, 50, 90, 100]), 2), (dt > 3).sum(), (dt > 10).sum(),
            sum(r["reasons"].get("limp", 0) for r in rr.values()),
            {k: round(float(np.mean([rr[q]["total"] for q in s if s[q]["kind"] == k])), 2) for k in kinds}))
        fl = [q for q in rr if rr[q]["fails"]]
        if fl:
            print("         failing seeds (seed, kind, lap of min V, final SoC):", [(q, rr[q]["kind"], rr[q]["min_v_lap"], round(rr[q]["soc"], 2)) for q in sorted(fl)])
    for a, b in pairs:
        if a not in by or b not in by:
            continue
        ks = [q for q in by[a] if q in by[b] and not by[a][q]["fails"]]
        d = np.array([by[b][q]["total"] - by[a][q]["total"] for q in ks]); fk = [q for q in by[a] if q in by[b] and by[a][q]["fails"]]
        print("%s - %s on %d stints where %s passed: %+.4f +- %.4f | events %+.2f | on %d stints %s failed: mean %s %.2f" % (
            b, a, len(ks), a, d.mean(), d.std(ddof=1) / len(d) ** 0.5, np.mean([by[b][q]["events"] - by[a][q]["events"] for q in ks]),
            len(fk), a, b, np.mean([by[b][q]["total"] for q in fk]) if fk else float("nan")))


def pub(cfgs):
    """Driver mode on the five public stints with fastsim (exact vs test.py)."""
    tr = fs.load_track()
    for sc in fs.load_public():
        for cfg in cfgs:
            step, S, m = make_dm(dict(cfg, dm=True))
            r = fs.score(sc, tr, fs.run(sc, tr, step_fn=step))
            print("%-17s %s | %.3f | pace %.2f en %.2f ch %.2f F1 %.4f | ev %d | minV %.2f | fails %s" % (
                sc.name, json.dumps(cfg), r["total"], r["pace"], r["energy"], r["chatter"], r["f1"] / 7.0, r["events"], r["min_v"], r["fails"]))


if __name__ == "__main__":
    if sys.argv[1] == "pub":
        # dm_gen.py pub '<json list of cfgs>'
        pub(json.loads(sys.argv[2])); sys.exit(0)
    if sys.argv[1] == "stats":
        # dm_gen.py stats out1.json,... '<json list of [a, b] pairs>'
        res = []
        for fn in sys.argv[2].split(","):
            res += json.load(open(fn))["rows"]
        seen = {}; res = [seen.setdefault((r["name"], r["seed"]), r) for r in res if (r["name"], r["seed"]) not in seen]
        stats(res, json.loads(sys.argv[3]) if len(sys.argv) > 3 else []); sys.exit(0)
    if sys.argv[1] == "sum":
        # dm_gen.py sum out1.json,out2.json,...  : merge chunk files and summarize
        res = []; names = None
        for fn in sys.argv[2].split(","):
            dd = json.load(open(fn)); res += dd["rows"]; names = names or list(dd["variants"])
        summarize(res, names); sys.exit(0)
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); kind = sys.argv[3]; V = json.loads(sys.argv[4]); out = sys.argv[5]
    nw = min(4, int(sys.argv[6]) if len(sys.argv) > 6 else 4)
    jobs = [(s, kind, k, c) for s in range(s0, s0 + n) for k, c in V.items()]
    res = []
    with Pool(nw, initializer=low) as pool:
        for i, r in enumerate(pool.imap_unordered(work, jobs, chunksize=1)):
            res.append(r)
            if (i + 1) % 50 == 0:
                print("done %d / %d" % (i + 1, len(jobs)), flush=True)
    json.dump({"n": n, "seed0": s0, "kind": kind, "variants": V, "rows": res}, open(out, "w"))
    summarize(res, list(V))
