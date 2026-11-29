"""driver_mode.py <name> [workers] ['<json list of settings>'] - research prototype of a causal cue with few, long blocks.
Not the submission.  Each lap is planned from the row values recorded on the lap before (what a lift saves / costs on
each row, at the speeds actually driven) with the scorer's own switch cost (hind_blocks3.viterbi_exact), giving a list
of blocks by lap distance.  During the lap the blocks are replayed:
  slack = 0   : exactly at the planned metres (naive replay)
  slack > 0   : a block may start up to `slack` metres early or late, on the first row whose own value is positive,
                and ends at its planned end, later (up to slack) while the row value stays positive, or earlier once
                the value collected since its best point has dropped by `drop`.
Lap 1 has no plan and shows no cue.  One constant time price p per stint (grid), so no per-lap price control yet.
Scored with the official scorer."""
import os, sys, json, dataclasses, importlib.util
import numpy as np
from multiprocessing import Pool
import hind_blocks2 as hb
from hind_blocks3 import viterbi_exact
HERE = hb.HERE


def run(job):
    name, cfg = job
    p, c, slack, drop = cfg["p"], cfg["c"], cfg.get("slack", 0.0), cfg.get("drop", 9.9)
    off, row, df, tdf, f1v_all, laps, lap_arr, dist_arr = hb.load(name)
    sp = importlib.util.spec_from_file_location("strat_dm", os.path.join(HERE, "cand_v10.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    orig = m.Policy.__dict__["_rowval"]; f = orig.__func__ if isinstance(orig, staticmethod) else orig
    last = [None]

    def wrap(*a, **k):
        r = f(*a, **k); last[0] = r; return r
    m.Policy._rowval = staticmethod(wrap)
    match = cfg.get("match", 0)
    S = dict(lap=None, rows=[], blocks=[], bi=0, on=False, cum=0.0, peak=0.0, cur=None, cues=[], mem=[], err=[], d_off=-1e9, k=-1, tr=[])

    def plan(rows):
        d = np.array([r[0] for r in rows]); v = np.array([r[1] for r in rows]); far = np.array([r[2] for r in rows])
        cue = viterbi_exact(v, c, far)
        e = np.diff(np.concatenate([[0], cue, [0]])); on = np.flatnonzero(e == 1); of = np.flatnonzero(e == -1) - 1
        return [(float(d[a]), float(d[b])) for a, b in zip(on, of) if d[b] >= d[a]]

    def step(tel, trk):
        last[0] = None
        m.step(tel, trk)
        lap = int(tel["lap"]); d = float(tel["lap_distance_m"]); dnb = float(trk["dist_to_next_brake_m"]); brk = float(tel["brake_pct"])
        win = 10.0 <= dnb <= 85.0 and brk == 0
        fv = (12.8 if win else -4.0) / (laps * 700.0)
        val = (last[0][0] + fv - p * last[0][1]) if last[0] is not None else fv
        thr = float(tel["throttle_pct"])
        if lap != S["lap"]:
            if S["lap"] is not None and len(S["rows"]) > 300:
                S["blocks"] = plan(S["rows"])
                if match:
                    dd = np.array([r[0] for r in S["rows"]]); o = np.argsort(dd)
                    S["mem"].append((dd[o], np.array(S["tr"])[o], S["blocks"]))
                    S["mem"] = S["mem"][-match:]
            S["lap"] = lap; S["rows"] = []; S["bi"] = 0; S["tr"] = []; S["err"] = [0.0] * len(S["mem"]); S["d_off"] = -1e9
        S["rows"].append((d, val, dnb > 90.0)); S["tr"].append((thr, 1.0 if brk > 0 else 0.0))
        if match and S["mem"]:
            # which remembered lap does this one look like so far? (throttle and brake at the same place)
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
                    S["bi"] += 1                               # blocks that start before the last switch-off are done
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
                S["bi"] += 1                                   # that block's place is behind us
            if S["bi"] < len(B):
                a, b = B[S["bi"]]
                if (slack <= 0.0 and d >= a) or (slack > 0.0 and d >= a - slack and (val > 0.0 or d >= a + slack)):
                    S["on"] = True; S["cur"] = (a, b); S["bi"] += 1; S["cum"] = val; S["peak"] = val
        S["cues"].append(1 if S["on"] else 0)
        return {"lift_cue": 1 if S["on"] else 0}
    r = dataclasses.asdict(off.evaluate_scenario(name, df, tdf, step, ir_scale=row[2], plots_dir=os.environ.get("TEMP", "."))[0])
    cue = np.array(S["cues"][-len(df):], dtype=np.int8)
    e = np.diff(np.concatenate([[0], cue, [0]])); on = np.flatnonzero(e == 1); of = np.flatnonzero(e == -1)
    ln = (of - on) * 0.1035 if len(on) else np.array([0.0]); gp = (on[1:] - of[:-1]) * 0.1035 if len(on) > 1 else np.array([99.0])
    b = r["score_breakdown"]; ks = list(b)
    return dict(name=name, cfg=cfg, total=r["score_total"], parts=[b[k] for k in ks[:3]], events=r["chatter_events"], f1=r["spatial_f1"], blocks=len(on) / laps,
                med_on=float(np.median(ln)), med_gap=float(np.median(gp)), short_on=int((ln < 0.5).sum()), short_gap=int((gp < 0.5).sum()))


if __name__ == "__main__":
    names = sys.argv[1].split(","); nw = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    cfgs = json.loads(sys.argv[3]) if len(sys.argv) > 3 else [{"p": p, "c": c, "slack": s} for c in (0.03, 0.045, 0.06) for s in (0.0, 15.0, 30.0) for p in (2.0, 2.4, 2.8, 3.2)]
    with Pool(nw) as pool:
        res = pool.map(run, [(n, c) for n in names for c in cfgs], chunksize=1)
    json.dump(res, open(os.path.join(HERE, "runs_local", "driver_mode_%s.json" % "_".join(n[:3] for n in names)), "a"))
    for n in names:
        print(n, "| settings (best price per c, slack, drop) | total | pace energy ergonomics | events | blocks/lap | median block s | median gap s | blocks<0.5s | gaps<0.5s | F1")
        kf = lambda r: (r["cfg"]["c"], r["cfg"].get("slack", 0.0), r["cfg"].get("drop", 9.9), r["cfg"].get("match", 0))
        keys = sorted({kf(r) for r in res})
        for k in keys:
            rr = [r for r in res if r["name"] == n and kf(r) == k]
            r = max(rr, key=lambda r: r["total"])
            print("  c %.3f slack %4.0f drop %.2f match %2d: p %.1f | %6.2f | %s | %5d | %5.1f | %5.2f | %5.2f | %4d | %4d | %.3f" % (k[0], k[1], k[2], k[3], r["cfg"]["p"], r["total"],
                  " ".join("%.2f" % x for x in r["parts"]), r["events"], r["blocks"], r["med_on"], r["med_gap"], r["short_on"], r["short_gap"], r["f1"]))
