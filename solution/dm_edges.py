"""dm_edges.py <names> [workers] ['<json list of settings>'] - copy of driver_mode.py (research prototype of a causal cue
with few, long blocks) with knobs for block placement.  All new knobs default to the driver_mode.py behaviour.

Base (as driver_mode.py): each lap is planned from the best-matching remembered lap's row values with the scorer's switch
cost (hind_blocks3.viterbi_exact); blocks replayed by lap distance with `slack` / `drop`; one time price p per stint.

New knobs:
  min_on, min_off : online, rows.  A block, once on, stays on for at least min_on rows; after a block ends no new block
                    starts for min_off rows (5 rows = 0.52 s at the logged 0.1035 s/row).
  pmin            : rows; plan with a minimum block and gap length (viterbi_min) instead of viterbi_exact.
  maxb            : at most this many blocks started per lap (online).
  nmax            : plan at most this many blocks per lap (extra cost per block found by bisection).
  fw              : weight on the lift-window term of the row value (F1 proxy), 1 = as before.
  fpw             : weight on the outside-window (false positive) term, default = fw.
  brake_off       : 1 = a block ends on the first braking row (brake_pct > 0) once min_on is met.
  free_ext        : 1 = a block is not ended while the row is a "free" window row (window, throttle <= 5), even if the
                    end rule would fire (found to be a no-op: those rows already have a positive value).
  free_start      : 1 = a block may also start on a free window row (when no block is on, min_off and maxb allow).
  mfeat           : lap matching feature: "tb" (throttle+brake at the same lap distance, as before).
  mwin            : rows; 0 = cumulative match error since lap start (as before); > 0 = only the last mwin rows count.
  anchor          : 1 = at each brake release of this lap, the remembered lap's blocks are shifted by the distance
                    between it and the nearest brake release of the matched lap (within anchor_r m); 2 = also at onsets.
  avg             : 0 = plan from the matched lap's own row values; k > 0 = from the mean of that lap and its k most
                    similar remembered laps (whole-lap throttle/brake distance), resampled onto its lap distance.
Scored with the official scorer; extra diagnostics: TP / FP split (brake rows, < 10 m, > 85 m), FN."""
import os, sys, json, dataclasses, importlib.util
import numpy as np
from multiprocessing import Pool
import hind_blocks2 as hb
from hind_blocks3 import viterbi_exact
HERE = hb.HERE


def viterbi_min(val, c, far, m, lam=0.0):
    """viterbi_exact with every block and every gap at least m rows (except at the ends of the lap) and an extra cost
    lam for every block started."""
    n = len(val); NEG = -1e18; m = max(1, int(m))
    if m <= 1 and lam == 0.0:
        return viterbi_exact(val, c, far)
    sc = np.full((2, 3, m), NEG); sc[0, 0, m - 1] = 0.0
    bp = np.zeros((n, 2, 3, m, 3), dtype=np.int16)
    for t in range(n):
        new = np.full((2, 3, m), NEG); b = bp[t]
        fr = bool(far[t]); vt = float(val[t])
        for q in (0, 1):
            add = vt if q else 0.0
            # stay in q: r -> min(r+1, m)
            for k in (0, 1, 2):
                for r in range(m):
                    s = sc[q, k, r]
                    if s <= NEG / 2:
                        continue
                    kk = 0 if fr else k; rr = min(r + 1, m - 1)
                    if s + add > new[q, kk, rr]:
                        new[q, kk, rr] = s + add; b[q, kk, rr] = (q, k, r)
            # switch into q from 1-q with r = m (index m-1)
            for k in (0, 1, 2):
                s = sc[1 - q, k, m - 1]
                if s <= NEG / 2:
                    continue
                if fr:
                    kk, cost = 0, 0.0
                elif k == 0:
                    kk, cost = 1, 0.0
                elif k == 1:
                    kk, cost = 2, 0.0
                else:
                    kk, cost = 2, c
                if q == 1:
                    cost += lam
                if s - cost + add > new[q, kk, 0]:
                    new[q, kk, 0] = s - cost + add; b[q, kk, 0] = (1 - q, k, m - 1)
        sc = new
    q, k, r = np.unravel_index(np.argmax(sc), sc.shape); cue = np.zeros(n, dtype=np.int8)
    for t in range(n - 1, -1, -1):
        cue[t] = q; q, k, r = bp[t, q, k, r]
    return cue


def run(job):
    name, cfg = job
    p, c, slack, drop = cfg["p"], cfg["c"], cfg.get("slack", 0.0), cfg.get("drop", 9.9)
    min_on, min_off, pmin, maxb = int(cfg.get("min_on", 0)), int(cfg.get("min_off", 0)), int(cfg.get("pmin", 0)), int(cfg.get("maxb", 999))
    fw, brake_off, free_ext, free_start = cfg.get("fw", 1.0), cfg.get("brake_off", 0), cfg.get("free_ext", 0), cfg.get("free_start", 0)
    mwin, avg = int(cfg.get("mwin", 0)), int(cfg.get("avg", 0))
    nmax = int(cfg.get("nmax", 999)); fpw = cfg.get("fpw", fw)
    anchor, anchor_r = int(cfg.get("anchor", 0)), float(cfg.get("anchor_r", 30.0))
    off, row, df, tdf, f1v_all, laps, lap_arr, dist_arr = hb.load(name)
    sp = importlib.util.spec_from_file_location("strat_dme", os.path.join(HERE, "cand_v10.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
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
        """mean of this lap's row values and those of its `avg` most similar remembered laps, on this lap's distances."""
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
        freew = win and thr <= 5.0             # window row on which the cue changes nothing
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
                    S["mev"].append((ds_[1:][bf[:-1] & ~bf[1:]], ds_[1:][~bf[:-1] & bf[1:]]))   # brake releases, brake onsets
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
                    S["shift"] = d - float(ev[j])          # this lap runs that far ahead of / behind the remembered one here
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
        elif not S["on"]:
            pass
        S["cues"].append(1 if S["on"] else 0)
        return {"lift_cue": 1 if S["on"] else 0}
    r = dataclasses.asdict(off.evaluate_scenario(name, df, tdf, step, ir_scale=row[2], plots_dir=os.environ.get("TEMP", "."))[0])
    cue = np.array(S["cues"][-len(df):], dtype=np.int8)
    e = np.diff(np.concatenate([[0], cue, [0]])); on = np.flatnonzero(e == 1); of = np.flatnonzero(e == -1)
    ln = (of - on) * 0.1035 if len(on) else np.array([0.0]); gp = (on[1:] - of[:-1]) * 0.1035 if len(on) > 1 else np.array([99.0])
    b = r["score_breakdown"]; ks = list(b)
    if cfg.get("dump"):
        np.save(os.path.join(HERE, "runs_local", "edges_tmp", cfg["dump"] + "_" + name[:3] + ".npy"), cue)
    dnb = np.array([off.lookup_track_context(tdf, float(x))["dist_to_next_brake_m"] for x in dist_arr]); brk = df["brake_pct"].values
    win = (dnb >= 10) & (dnb <= 85) & (brk == 0); cu = cue == 1
    bpl = np.bincount(lap_arr[on], minlength=laps + 1)[1:] if len(on) else np.zeros(laps)
    diag = dict(tp=int((cu & win).sum()), fp_brake=int((cu & (brk > 0)).sum()), fp_near=int((cu & ~win & (brk == 0) & (dnb < 10)).sum()),
                fp_far=int((cu & ~win & (brk == 0) & (dnb > 85)).sum()), fn=int((~cu & win).sum()), max_bpl=int(bpl.max()))
    return dict(name=name, cfg=cfg, total=r["score_total"], parts=[b[k] for k in ks[:3]], events=r["chatter_events"], f1=r["spatial_f1"], blocks=len(on) / laps,
                med_on=float(np.median(ln)), med_gap=float(np.median(gp)), short_on=int((ln < 0.5).sum()), short_gap=int((gp < 0.5).sum()),
                soc=r["final_soc_pct"], dt=r["sim_time_s"] - r["orig_time_s"], gate=r["failure_reason"], **diag)


def fmt(r):
    return ("%6.2f | %s | %4d | %.3f | %5.1f (max %2d) | %4.2f | %4.2f | %3d | %3d | tp %4d fpB %4d fpN %4d fpF %4d fn %4d | dt %5.2f soc %5.2f %s" % (
        r["total"], " ".join("%5.2f" % x for x in r["parts"]), r["events"], r["f1"], r["blocks"], r["max_bpl"], r["med_on"], r["med_gap"], r["short_on"], r["short_gap"],
        r["tp"], r["fp_brake"], r["fp_near"], r["fp_far"], r["fn"], r["dt"], r["soc"], "" if r["gate"] == "PASS" else r["gate"]))


if __name__ == "__main__":
    names = sys.argv[1].split(","); nw = min(4, int(sys.argv[2]) if len(sys.argv) > 2 else 4)
    cfgs = json.loads(sys.argv[3])
    tag = sys.argv[4] if len(sys.argv) > 4 else "x"
    with Pool(nw) as pool:
        res = pool.map(run, [(n, c) for n in names for c in cfgs], chunksize=1)
    with open(os.path.join(HERE, "runs_local", "dm_edges_runs.jsonl"), "a") as fh:
        for r in res:
            fh.write(json.dumps(dict(tag=tag, **r)) + "\n")
    print("total | pace energy ergo | events | F1 | blocks/lap (max) | med block s | med gap s | blocks<0.5 | gaps<0.5 | rows | dt soc")
    for n in names:
        print(n)
        for r in [r for r in res if r["name"] == n]:
            cf = {k: v for k, v in r["cfg"].items()}
            print("  %s\n     %s" % (json.dumps(cf), fmt(r)))
