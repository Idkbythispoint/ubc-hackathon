"""human_dm_edges.py - dm_edges.py's driver-mode step function as a reusable factory (for human_sim.py).

dm_edges.py builds its step function as a closure inside run(), tied to one public stint and the official
scorer.  make_step(cfg, laps) below is a line-for-line copy of that closure (dm_edges.py lines 82-223 at the
time of writing), with only two changes:
  * `laps` (logged laps of the stint) is an argument instead of coming from hind_blocks2.load(name);
  * the per-row cue list S["cues"] is kept (as in dm_edges) so callers can inspect it.
viterbi_min is imported from dm_edges.py itself (not copied).  Parity with dm_edges.run() is checked by
human_parity.py.  Nothing in dm_edges.py is modified.

Recommended setting (runs_local/agent_edges.md): DME_CFG with p 3.10 on ds1, 2.40 on ds5.
"""
import os
import importlib.util
import numpy as np
from hind_blocks3 import viterbi_exact
from dm_edges import viterbi_min

HERE = os.path.dirname(os.path.abspath(__file__))
DME_CFG = {"c": 0.0, "nmax": 12, "pmin": 6, "min_on": 6, "min_off": 6, "maxb": 12, "match": 6, "mwin": 150,
           "slack": 10, "drop": 9.9}
DME_P = {"ds1_unmanaged": 3.10, "ds5_time_optimal": 2.40}
_N = [0]


def make_step(cfg, laps):
    p, c, slack, drop = cfg["p"], cfg["c"], cfg.get("slack", 0.0), cfg.get("drop", 9.9)
    min_on, min_off, pmin, maxb = int(cfg.get("min_on", 0)), int(cfg.get("min_off", 0)), int(cfg.get("pmin", 0)), int(cfg.get("maxb", 999))
    fw, brake_off, free_ext, free_start = cfg.get("fw", 1.0), cfg.get("brake_off", 0), cfg.get("free_ext", 0), cfg.get("free_start", 0)
    mwin, avg = int(cfg.get("mwin", 0)), int(cfg.get("avg", 0))
    nmax = int(cfg.get("nmax", 999)); fpw = cfg.get("fpw", fw)
    anchor, anchor_r = int(cfg.get("anchor", 0)), float(cfg.get("anchor_r", 30.0))
    _N[0] += 1
    sp = importlib.util.spec_from_file_location("strat_hdme_%d_%d" % (os.getpid(), _N[0]), os.path.join(HERE, "cand_v10.py"))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    orig = m.Policy.__dict__["_rowval"]; f = orig.__func__ if isinstance(orig, staticmethod) else orig
    last = [None]

    def wrap(*a, **k):
        r = f(*a, **k); last[0] = r; return r
    m.Policy._rowval = staticmethod(wrap)
    match = cfg.get("match", 0)
    S = dict(lap=None, rows=[], blocks=[], bi=0, on=False, cum=0.0, peak=0.0, cur=None, cues=[], mem=[], err=[], d_off=-1e9, k=-1, tr=[],
             non=0, noff=10 ** 6, nbl=0, hist=[], mev=[], shift=0.0, pbrk=None)

    def plan_vals(d, v, far):
        cue = viterbi_min(v, c, far, pmin) if pmin > 1 else viterbi_exact(v, c, far)
        if nmax < 999 and int((np.diff(np.concatenate([[0], cue])) == 1).sum()) > nmax:
            lo, hi = 0.0, 0.4; best = None
            for _ in range(9):                         # smallest extra cost per block that keeps the plan at <= nmax blocks
                mid = 0.5 * (lo + hi); cu = viterbi_min(v, c, far, pmin, mid)
                if int((np.diff(np.concatenate([[0], cu])) == 1).sum()) <= nmax:
                    hi = mid; best = cu
                else:
                    lo = mid
            cue = best if best is not None else viterbi_min(v, c, far, pmin, hi)
        e = np.diff(np.concatenate([[0], cue, [0]])); on = np.flatnonzero(e == 1); of = np.flatnonzero(e == -1) - 1
        return [(float(d[a]), float(d[b])) for a, b in zip(on, of) if d[b] >= d[a]]

    def plan(rows):
        d = np.array([r[0] for r in rows]); v = np.array([r[1] for r in rows]); far = np.array([r[2] for r in rows])
        return plan_vals(d, v, far)

    def lap_avg_plan(rows, tr_sorted, dd_sorted):
        d = np.array([r[0] for r in rows]); v = np.array([r[1] for r in rows]); far = np.array([r[2] for r in rows])
        H = S["hist"]
        if not H:
            return plan_vals(d, v, far)
        errs = []
        for (hd, hv, htr) in H:
            j = np.clip(np.searchsorted(hd, dd_sorted), 0, len(hd) - 1)
            errs.append(float(np.mean(np.abs(tr_sorted[:, 0] - htr[j, 0]) / 100.0 + np.abs(tr_sorted[:, 1] - htr[j, 1]))))
        o = np.argsort(errs)[:avg]
        acc = v.copy(); cnt = 1
        for k in o:
            hd, hv, htr = H[k]
            j = np.clip(np.searchsorted(hd, d), 0, len(hd) - 1)
            acc = acc + hv[j]; cnt += 1
        return plan_vals(d, acc / cnt, far)

    def step(tel, trk):
        last[0] = None
        m.step(tel, trk)
        lap = int(tel["lap"]); d = float(tel["lap_distance_m"]); dnb = float(trk["dist_to_next_brake_m"]); brk = float(tel["brake_pct"])
        thr = float(tel["throttle_pct"])
        win = 10.0 <= dnb <= 85.0 and brk == 0
        fv = (fw * 12.8 if win else fpw * -4.0) / (laps * 700.0)
        val = (last[0][0] + fv - p * last[0][1]) if last[0] is not None else fv
        freew = win and thr <= 5.0
        if lap != S["lap"]:
            if S["lap"] is not None and len(S["rows"]) > 300:
                dd = np.array([r[0] for r in S["rows"]]); o = np.argsort(dd); trs = np.array(S["tr"])[o]
                S["blocks"] = lap_avg_plan(S["rows"], trs, dd[o]) if avg > 0 else plan(S["rows"])
                if avg > 0:
                    S["hist"].append((dd[o], np.array([r[1] for r in S["rows"]])[o], trs)); S["hist"] = S["hist"][-12:]
                if match:
                    S["mem"].append((dd[o], trs, S["blocks"]))
                    S["mem"] = S["mem"][-match:]
                    ds_ = dd[o]; bf = trs[:, 1] > 0
                    S["mev"].append((ds_[1:][bf[:-1] & ~bf[1:]], ds_[1:][~bf[:-1] & bf[1:]]))
                    S["mev"] = S["mev"][-match:]
            S["lap"] = lap; S["rows"] = []; S["bi"] = 0; S["tr"] = []; S["err"] = [0.0] * len(S["mem"]); S["d_off"] = -1e9; S["nbl"] = 0
            S["errh"] = [[] for _ in S["mem"]]; S["shift"] = 0.0
        S["rows"].append((d, val, dnb > 90.0)); S["tr"].append((thr, 1.0 if brk > 0 else 0.0))
        if match and S["mem"]:
            for k, (dm, tm, _b) in enumerate(S["mem"]):
                j = min(len(dm) - 1, int(np.searchsorted(dm, d)))
                e = abs(thr - tm[j, 0]) / 100.0 + abs((1.0 if brk > 0 else 0.0) - tm[j, 1])
                if mwin > 0:
                    S["errh"][k].append(e)
                    if len(S["errh"][k]) > mwin:
                        S["err"][k] -= S["errh"][k].pop(0)
                S["err"][k] += e
            kb = len(S["mem"]) - 1
            for k in range(len(S["mem"]) - 1, -1, -1):
                if S["err"][k] < S["err"][kb] - 1e-9:
                    kb = k
            if kb != S["k"] or S["bi"] == 0:
                S["k"] = kb; S["blocks"] = S["mem"][kb][2]
                S["bi"] = 0
                while S["bi"] < len(S["blocks"]) and S["blocks"][S["bi"]][0] < S["d_off"]:
                    S["bi"] += 1
        bnow = brk > 0
        if anchor and match and S["mem"] and S["k"] >= 0 and S["pbrk"] is not None and bnow != S["pbrk"]:
            rel, ons = S["mev"][S["k"]]
            ev = rel if not bnow else (ons if anchor >= 2 else None)
            if ev is not None and len(ev):
                j = int(np.argmin(np.abs(ev - d)))
                if abs(ev[j] - d) <= anchor_r:
                    S["shift"] = d - float(ev[j])
        S["pbrk"] = bnow
        B = S["blocks"]
        if anchor and S["shift"] != 0.0:
            B = [(a_ + S["shift"], b_ + S["shift"]) for a_, b_ in B]
        if S["on"]:
            a, b = S["cur"]
            S["cum"] += val; S["peak"] = max(S["peak"], S["cum"])
            S["non"] += 1
            if S["non"] > min_on:
                endnow = False
                if slack <= 0.0:
                    if d > b: endnow = True
                elif (d > b and val <= 0.0) or d > b + slack or S["cum"] < S["peak"] - drop:
                    endnow = True
                if brake_off and brk > 0:
                    endnow = True
                if free_ext and freew and not (brake_off and brk > 0):
                    endnow = False
                if endnow:
                    S["on"] = False; S["d_off"] = d; S["noff"] = 0
        else:
            S["noff"] += 1
        if not S["on"] and (S["noff"] > 0 or min_off == 0):
            while S["bi"] < len(B) and d > B[S["bi"]][1]:
                S["bi"] += 1
            can = S["noff"] >= min_off and S["nbl"] < maxb
            if can and S["bi"] < len(B):
                a, b = B[S["bi"]]
                if (slack <= 0.0 and d >= a) or (slack > 0.0 and d >= a - slack and (val > 0.0 or d >= a + slack)):
                    S["on"] = True; S["cur"] = (a, b); S["bi"] += 1; S["cum"] = val; S["peak"] = val
            if can and not S["on"] and free_start and freew:
                S["on"] = True; S["cur"] = (d, d); S["cum"] = val; S["peak"] = val
            if S["on"]:
                S["non"] = 1; S["nbl"] += 1
        S["cues"].append(1 if S["on"] else 0)
        return {"lift_cue": 1 if S["on"] else 0}
    return step, S, m
