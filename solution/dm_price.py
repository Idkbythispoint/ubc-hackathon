"""dm_price.py <names,comma> [workers] ['<json list of settings>'] - driver_mode.py (few long cue blocks, research only) with a
CAUSAL per-lap time price instead of one constant per stint picked afterwards, and a rule for lap 1.
Everything else (row values from cand_v10.py, plan with the scorer's switch cost, replay by lap distance with slack / drop,
lap matching) is copied from driver_mode.py; with ctl "const", lap1 "none", fix 0 it reproduces driver_mode.run exactly.

Settings (one dict per run; the same for every stint):
  c, slack, drop, match : as driver_mode.py
  ctl     : "const" (price p for the whole stint) or "lap" (controller below)
  p       : constant price (ctl const and "tab"); p1 : price of lap 1 (default p)
  lap1    : "none" (no cue on lap 1), "row" (cue on every row whose value > 0), "latch" (on at the first row with value > 0,
            off at the brake or once the value collected since its best point has dropped by drop1)
  fix     : 1 = tell the strategy underneath which rows were really coasted (its saved-energy / lost-time bookkeeping and its
            logged-speed estimate then follow the cue that is played, not its own flicker cue)
  book    : "policy" (saved % and lost s from the strategy's shadow run of the no-cue car, needs fix 1) or "model" (sum of the
            row values' own save / loss on the cued rows)
  Controller at each lap start (lap >= 2; ctl "lap"): response table Sv(p), Tv(p) = % saved and s lost per lap (row values'
  own save / loss) when the last `tab` remembered laps are planned at price p (mean over them, monotone in p).
    real time per lap is predicted as Tp(p) = aT Tv(p) + aS Sv(p) + kT  (aT 1.04, aS 0.21 fitted on 378 laps of constant-price
    runs (p 2.4-30) of ds1/ds5/ds3, i.e. in-sample; kT = kt_w x mean residual of the last nk laps); real saving as kS Sv(p) (kS = mean realised/predicted).
    hor = min(laps_left, fuel) with fuel = cand_v10's horizon (no-cue SoC now - b_floor) / no-cue % per lap (`fuel` 1).
    energy counts (strategy's lam_e = 1) and saved < target:
      need = (target - saved) / max(1, hor * front)
      p_e  = largest p in [p_lo, p_hi] with kS Sv(p) >= need
      p_t  = smallest p in [p_lo, p_hi] with lost + Tp(p) rem + Tp(PR[-1]) (laps_left - rem) <= dt   (post 2),
             rem = min(hor, (target - saved) / (kS Sv(p)))
      p    = max(p_e, min(p_t, pfloor))       (beyond the time budget only rows worth at least pfloor)
      then at most a factor `smooth` from last lap's price.
    saved >= target: p = p_done.   energy does not count (lam_e = 0): value without the energy term, p = p_t with rem = laps_left.
  Best setting found (ds1 72.72, ds5 68.94, ds3 73.25): see runs_local/agent_price.md.
Official scorer."""
import os, sys, json, dataclasses, importlib.util, math
import numpy as np
from multiprocessing import Pool
import hind_blocks2 as hb
HERE = hb.HERE
PR = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.35, 1.5, 1.65, 1.8, 1.95, 2.1, 2.25, 2.4, 2.55, 2.7, 2.85, 3.0, 3.15, 3.3, 3.5, 3.7,
      3.9, 4.2, 4.5, 5.0, 5.5, 6.5, 8.0, 10.0, 14.0, 20.0, 30.0)
NEG = -1e18


def vit(v, c, far):
    """Pure-python copy of hind_blocks3.viterbi_exact (same states, same tie order)."""
    n = len(v)
    sc = [0.0, NEG, NEG, NEG, NEG, NEG]           # index q*3+k
    bp = [None] * n
    for t in range(n):
        vt = v[t]
        if far[t]:
            best = NEG; arg = 0
            for s in range(6):
                if sc[s] > best:
                    best = sc[s]; arg = s
            new = [best, NEG, NEG, best + vt, NEG, NEG]
            bp[t] = (arg, 0, 0, arg, 0, 0)
        else:
            new = [NEG] * 6; b = [0] * 6
            for q in (0, 1):
                o = 1 - q; add = vt if q else 0.0
                # k = 0: stay only
                best = NEG; arg = 0
                if sc[q * 3] > best:
                    best = sc[q * 3]; arg = q * 3
                new[q * 3] = best + add; b[q * 3] = arg
                # k = 1: stay or switch from (o, 0)
                best = NEG; arg = 0
                if sc[q * 3 + 1] > best:
                    best = sc[q * 3 + 1]; arg = q * 3 + 1
                if sc[o * 3] > best:
                    best = sc[o * 3]; arg = o * 3
                new[q * 3 + 1] = best + add; b[q * 3 + 1] = arg
                # k = 2: stay, switch from (o, 1), or from (o, 2) at cost c
                best = NEG; arg = 0
                if sc[q * 3 + 2] > best:
                    best = sc[q * 3 + 2]; arg = q * 3 + 2
                if sc[o * 3 + 1] > best:
                    best = sc[o * 3 + 1]; arg = o * 3 + 1
                if sc[o * 3 + 2] - c > best:
                    best = sc[o * 3 + 2] - c; arg = o * 3 + 2
                new[q * 3 + 2] = best + add; b[q * 3 + 2] = arg
            bp[t] = b
        sc = new
    s = max(range(6), key=lambda i: (sc[i], -i))
    cue = np.zeros(n, dtype=np.int8)
    for t in range(n - 1, -1, -1):
        cue[t] = 1 if s >= 3 else 0
        s = bp[t][s]
    return cue


def lap_values(L, p, lam):
    return np.where(L["acts"], lam * L["save"] + L["fv"] - p * L["loss"], L["fv"])


def blocks_of(L, cue):
    d = L["d"]; e = np.diff(np.concatenate([[0], cue, [0]])); on = np.flatnonzero(e == 1); of = np.flatnonzero(e == -1) - 1
    return [(float(d[a]), float(d[b])) for a, b in zip(on, of) if d[b] >= d[a]]


def response(L, p, lam, c):
    cue = vit(lap_values(L, p, lam), c, L["far"]).astype(bool) & L["acts"]
    return float(L["save"][cue].sum()), float(L["loss"][cue].sum())


def run(job):
    name, cfg = job
    c, slack, drop = cfg["c"], cfg.get("slack", 0.0), cfg.get("drop", 9.9)
    match = max(1, int(cfg.get("match", 6)))
    ctl = cfg.get("ctl", "const"); p_const = cfg["p"]; lap1 = cfg.get("lap1", "none"); drop1 = cfg.get("drop1", drop)
    fix = int(cfg.get("fix", 0)); book = cfg.get("book", "policy" if fix else "model")
    target = cfg.get("target", 25.5); dt_tgt = cfg.get("dt", 2.8); pfloor = cfg.get("pfloor", 1.5); p_done = cfg.get("p_done", 10.0)
    front = cfg.get("front", 1.0); nk = int(cfg.get("nk", 3)); kt_w = cfg.get("kt_w", 1.0); use_lam = int(cfg.get("lam", 1)); aT = cfg.get("aT", 1.0); aS = cfg.get("aS", 0.0); p_lo = cfg.get("p_lo", PR[0]); p_hi = cfg.get("p_hi", PR[-1]); force = int(cfg.get("force", 1)); smooth = cfg.get("smooth", 0.0); post = int(cfg.get("post", 0)); p1 = cfg.get("p1", p_const); use_fuel = int(cfg.get("fuel", 0)); tab_n = int(cfg.get("tab", 0))
    off, row, df, tdf, f1v_all, laps, lap_arr, dist_arr = hb.load(name)
    sp = importlib.util.spec_from_file_location("strat_dmp", os.path.join(HERE, "cand_v10.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    orig = m.Policy.__dict__["_rowval"]; f = orig.__func__ if isinstance(orig, staticmethod) else orig
    last = [None]

    def wrap(*a, **k):
        r = f(*a, **k); last[0] = r; return r
    m.Policy._rowval = staticmethod(wrap)
    scale = m.TOTAL_LAPS_NOMINAL / float(laps); pack = m.PACK_KWH / scale
    S = dict(lap=None, rows=[], blocks=[], bi=0, on=False, cum=0.0, peak=0.0, cur=None, cues=[], mem=[], mbl=[], err=[], d_off=-1e9, k=-1, tr=[],
             p=p_const, lam=1.0, Gm=0.0, Tm=0.0, G0=0.0, T0=0.0, pred=None, kS=1.0, kT=0.0, rS=[], rT=[], log=[], planned=False, nlap=0, on1=False, cum1=0.0, peak1=0.0)

    def booked():
        P = m._POLICY
        if book == "policy":
            return P.saved_kwh / pack * 100.0, P.dt_lost * scale
        return S["Gm"], S["Tm"]

    def lap_start(lap):
        P = m._POLICY
        if S["lap"] is not None and len(S["rows"]) > 300:
            R = S["rows"]
            L = dict(d=np.array([r[0] for r in R]), save=np.array([r[1] for r in R]), loss=np.array([r[2] for r in R]),
                     fv=np.array([r[3] for r in R]), acts=np.array([r[4] for r in R], dtype=bool), far=np.array([r[5] for r in R], dtype=bool))
            o = np.argsort(L["d"]); L["dd"] = L["d"][o]; L["tm"] = np.array(S["tr"])[o]
            S["mem"].append(L); S["mem"] = S["mem"][-match:]
        G, T = booked()
        if S["pred"] is not None:
            ps, pt = S["pred"]; dG = G - S["G0"]; dT = T - S["T0"]
            if ps > 0.05:
                S["rS"].append(min(1.5, max(0.5, dG / ps)))
            S["rT"].append(dT - pt)
            S["rS"] = S["rS"][-nk:]; S["rT"] = S["rT"][-nk:]
            if S["rS"]:
                S["kS"] = sum(S["rS"]) / len(S["rS"])
            S["kT"] = kt_w * sum(S["rT"]) / len(S["rT"])          # additive bias of the time prediction, s per lap
        S["G0"], S["T0"] = G, T; S["pred"] = None
        lam = float(P.lam_e) if use_lam else 1.0
        p = p_const; info = {}
        h = P.lap_hist; fuel = None
        if h:
            # cand_v10's horizon: at its recent pace the logged car has charge (and so offers savings) for this many more laps
            e_pct = max(0.05, sum(x["e"] for x in h[-2:]) / len(h[-2:]) / pack * 100.0)
            fuel = (100.0 - P.e_base / pack * 100.0 - m.CONFIG["b_floor"]) / e_pct
            info["fuel"] = round(fuel, 1)
        if ctl in ("lap", "tab") and S["mem"]:
            laps_left = max(1, laps - lap + 1)
            hor = float(laps_left) if (not use_fuel or fuel is None) else max(1.0, min(float(laps_left), fuel))
            tabm = S["mem"] if tab_n <= 0 else S["mem"][-tab_n:]
            tab = np.array([[response(L, q, lam, c) for L in tabm] for q in PR]).mean(axis=1)   # (len(PR), 2)
            Sv = np.maximum.accumulate(tab[::-1, 0])[::-1]; Tv = np.maximum.accumulate(tab[::-1, 1])[::-1]
            kS, kT = S["kS"], S["kT"]
            Tp = aT * Tv + aS * Sv          # real seconds per lap: the row losses miss a cost that grows with the energy saved
            if lam > 0.5 and G >= target:
                p = p_done
            else:
                JR = [j for j, q in enumerate(PR) if p_lo - 1e-9 <= q <= p_hi + 1e-9]
                p_t = PR[JR[-1]]
                for j in JR:
                    q = PR[j]; rem = laps_left
                    if lam > 0.5:
                        rem = min(hor, max(0.0, target - G) / max(1e-3, kS * Sv[j]))
                    if post == 2:
                        t_after = (laps_left - rem) * float(Tp[-1])     # laps after the target / the horizon: free rows only
                    else:
                        t_after = (laps_left - rem) * (float(np.interp(math.log(p_done), np.log(PR), Tp)) + kT) if post else 0.0
                    tfin = T + (Tp[j] + kT) * rem + t_after
                    if j == JR[0] or tfin <= dt_tgt:
                        info["Tfin"] = round(tfin, 2); info["rem"] = round(rem, 1)
                    if tfin <= dt_tgt:
                        p_t = q; break
                if lam > 0.5:
                    need = (target - G) / max(1.0, hor * front)
                    p_e = PR[JR[0]]
                    for j in JR[::-1]:
                        if kS * Sv[j] >= need:
                            p_e = PR[j]; break
                    p = max(p_e, min(p_t, pfloor))
                    info.update(need=round(need, 3), p_e=p_e)
                else:
                    p = p_t
                info["p_t"] = p_t
                if smooth > 1.0 and S["p"] < p_done and S["planned"]:
                    p = min(max(p, S["p"] / smooth), S["p"] * smooth)        # at most this factor from last lap's price
                    p = min(PR, key=lambda q: abs(math.log(q / p)))
            if ctl == "tab":
                p = p_const
            lp = np.log(PR)
            S["pred"] = (float(np.interp(math.log(p), lp, Sv)), float(np.interp(math.log(p), lp, Tp)))
            info["pS"] = round(S["pred"][0], 3); info["pT"] = round(S["pred"][1], 3)
        S["planned"] = bool(S["mem"]) and ctl == "lap"
        if not S["mem"]:
            p = p1                                  # lap 1 (nothing remembered yet)
        S["p"], S["lam"] = p, lam
        S["mbl"] = [blocks_of(L, vit(lap_values(L, p, lam), c, L["far"])) for L in S["mem"]]
        S["log"].append(dict(lap=lap, p=p, lam=lam, G=round(G, 2), T=round(T, 2), kS=round(S["kS"], 3), kT=round(S["kT"], 3), **info))
        S["lap"] = lap; S["rows"] = []; S["bi"] = 0; S["tr"] = []; S["err"] = [0.0] * len(S["mem"]); S["d_off"] = -1e9; S["k"] = -1
        S["blocks"] = S["mbl"][-1] if S["mbl"] else []; S["on1"] = False

    def step(tel, trk):
        last[0] = None
        m.step(tel, trk)
        P = m._POLICY
        lap = int(tel["lap"]); d = float(tel["lap_distance_m"]); dnb = float(trk["dist_to_next_brake_m"]); brk = float(tel["brake_pct"])
        thr = float(tel["throttle_pct"])
        win = 10.0 <= dnb <= 85.0 and brk == 0
        fv = (12.8 if win else -4.0) / (laps * 700.0)
        acts = last[0] is not None
        sv, ls = (last[0][0], last[0][1]) if acts else (0.0, 0.0)
        if lap != S["lap"]:
            lap_start(lap)
        p, lam = S["p"], S["lam"]
        val = (lam * sv + fv - p * ls) if acts else fv
        S["rows"].append((d, sv, ls, fv, acts, dnb > 90.0)); S["tr"].append((thr, 1.0 if brk > 0 else 0.0))
        if not S["mem"]:
            # lap 1 (nothing remembered yet)
            if lap1 == "row":
                on = val > 0.0 if acts else win
            elif lap1 == "latch":
                if S["on1"]:
                    S["cum1"] += val; S["peak1"] = max(S["peak1"], S["cum1"])
                    if brk > 0.0 or S["cum1"] < S["peak1"] - drop1:
                        S["on1"] = False
                elif acts and val > 0.0:
                    S["on1"] = True; S["cum1"] = val; S["peak1"] = val
                on = S["on1"]
            else:
                on = False
        else:
            if len(S["mem"]) >= 1:
                for k, L in enumerate(S["mem"]):
                    dm, tm = L["dd"], L["tm"]
                    j = min(len(dm) - 1, int(np.searchsorted(dm, d)))
                    S["err"][k] += abs(thr - tm[j, 0]) / 100.0 + abs((1.0 if brk > 0 else 0.0) - tm[j, 1])
                kb = len(S["mem"]) - 1
                for k in range(len(S["mem"]) - 1, -1, -1):
                    if S["err"][k] < S["err"][kb] - 1e-9:
                        kb = k
                if kb != S["k"] or S["bi"] == 0:
                    S["k"] = kb; S["blocks"] = S["mbl"][kb]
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
                    if (slack <= 0.0 and d >= a) or (slack > 0.0 and d >= a - slack and (val > 0.0 or (force and d >= a + slack))):
                        S["on"] = True; S["cur"] = (a, b); S["bi"] += 1; S["cum"] = val; S["peak"] = val
            on = S["on"]
        cue = 1 if on else 0
        if cue and acts:
            S["Gm"] += sv; S["Tm"] += ls
        if fix:
            P.prev_coast = bool(cue) and thr > 5.0 and brk <= 1.0
        S["cues"].append(cue)
        return {"lift_cue": cue}
    r = dataclasses.asdict(off.evaluate_scenario(name, df, tdf, step, ir_scale=row[2], plots_dir=os.environ.get("TEMP", "."))[0])
    cue = np.array(S["cues"][-len(df):], dtype=np.int8)
    e = np.diff(np.concatenate([[0], cue, [0]])); on = np.flatnonzero(e == 1); of = np.flatnonzero(e == -1)
    ln = (of - on) * 0.1035 if len(on) else np.array([0.0]); gp = (on[1:] - of[:-1]) * 0.1035 if len(on) > 1 else np.array([99.0])
    b = r["score_breakdown"]; ks = list(b)
    G, T = booked()
    return dict(name=name, cfg=cfg, total=r["score_total"], parts=[b[k] for k in ks[:3]], events=r["chatter_events"], f1=r["spatial_f1"], blocks=len(on) / laps,
                med_on=float(np.median(ln)), med_gap=float(np.median(gp)), short_on=int((ln < 0.5).sum()), short_gap=int((gp < 0.5).sum()),
                gain=round(r["final_soc_pct"] - r["orig_final_soc_pct"], 2), dtime=round(r["sim_time_s"] - r["orig_time_s"], 2),
                orig_soc=r["orig_final_soc_pct"], soc=r["final_soc_pct"], minv=r["min_voltage_v"], gate=r["failure_reason"],
                book_G=round(G, 2), book_T=round(T, 2), log=S["log"])


def fmt(r):
    return "%-17s %6.2f | %s | ev %4d | bl/lap %5.2f | med %4.2f s | <0.5s %3d | F1 %.3f | gain %5.2f%% dt %5.2fs (booked %5.2f / %5.2f) | %s" % (
        r["name"], r["total"], " ".join("%.2f" % x for x in r["parts"]), r["events"], r["blocks"], r["med_on"], r["short_on"], r["f1"],
        r["gain"], r["dtime"], r["book_G"], r["book_T"], r["gate"])


if __name__ == "__main__":
    names = sys.argv[1].split(","); nw = min(4, int(sys.argv[2]) if len(sys.argv) > 2 else 4)
    cfgs = json.loads(sys.argv[3])
    tag = sys.argv[4] if len(sys.argv) > 4 else "x"
    with Pool(nw) as pool:
        res = pool.map(run, [(n, c) for c in cfgs for n in names], chunksize=1)
    with open(os.path.join(HERE, "runs_local", "dm_price_%s.json" % tag), "w") as fo:
        json.dump(res, fo)
    for i, cf in enumerate(cfgs):
        print("cfg %d %s" % (i, json.dumps(cf)))
        for r in res:
            if r["cfg"] == cf:
                print("   " + fmt(r))
