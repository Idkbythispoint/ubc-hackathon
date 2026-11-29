"""hind_blocks2.py <name> [workers] ['<json penalties>'] ['<json prices>'] - cue plans with a penalty per switch, three ways,
all scored with the official scorer:
  hind1  : hindsight, row values recorded under the strategy's own flickering cue (as hind_blocks.py)
  hind2  : the same after one more pass: the hind1 cue is played, the row values are recorded again at the speeds it
           gives, the plan is solved again
  causal : lap k+1 is planned from lap k's recorded row values, placed by lap distance (lap 1: per-row rule on its own
           values); two passes like hind2.  The time price is still one constant per stint picked from the grid.
Per line: total, parts, chatter events, cue blocks per lap, median block length, median gap, blocks and gaps < 0.5 s."""
import os, sys, json, dataclasses, importlib.util
import numpy as np
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); DATA = os.path.join(ROOT, "Data for Algorithm")
_c = {}


def load(name):
    if name not in _c:
        spec = importlib.util.spec_from_file_location("official_test_hb2", os.path.join(ROOT, "test.py")); off = importlib.util.module_from_spec(spec)
        sys.modules["official_test_hb2"] = off; spec.loader.exec_module(off); off.plot_scenario_comparison = lambda *a, **k: ""
        row = [s for s in off.PUBLIC_DATASETS if s[0] == name][0]
        df = off.load_clean_csv(os.path.join(DATA, row[1])); tdf = off.load_clean_csv(os.path.join(DATA, "track.csv"))
        dnb = np.array([off.lookup_track_context(tdf, float(x))["dist_to_next_brake_m"] for x in df["lap_distance_m"].values])
        win = (dnb >= 10) & (dnb <= 85) & (df["brake_pct"].values == 0)
        laps = int(df["lap"].max()); f1v = np.where(win, 12.8, -4.0) / (laps * 700.0)
        _c[name] = (off, row, df, tdf, f1v, laps, df["lap"].values.astype(int), df["lap_distance_m"].values.astype(float))
    return _c[name]


def record(name, forced=None):
    """Row values (acts, save, loss) with the strategy's own cue, or with a given cue played instead."""
    off, row, df, tdf, f1v, laps, lap, dist = load(name)
    sp = importlib.util.spec_from_file_location("strat_hb2", os.path.join(HERE, "cand_v10.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    orig = m.Policy.__dict__["_rowval"]; f = orig.__func__ if isinstance(orig, staticmethod) else orig
    last = [None]

    def wrap(*a, **k):
        r = f(*a, **k); last[0] = r; return r
    m.Policy._rowval = staticmethod(wrap)
    rec = []

    def step(tel, trk):
        last[0] = None
        o = m.step(tel, trk)
        rec.append((1.0, last[0][0], last[0][1]) if last[0] is not None else (0.0, 0.0, 0.0))
        if forced is not None:
            o = dict(o); o["lift_cue"] = int(forced[len(rec) - 1])
        return o
    off.simulate_trace(df, tdf, step, ir_scale=row[2])
    return np.array(rec)


def viterbi(val, c):
    n = len(val); bp = np.zeros((n, 2), dtype=np.int8); off_s, on_s = 0.0, -1e18
    for t in range(n):
        ba = 0 if off_s >= on_s - c else 1; a = off_s if ba == 0 else on_s - c
        bb = 1 if on_s >= off_s - c else 0; b = on_s if bb == 1 else off_s - c
        off_s, on_s = a, b + val[t]; bp[t, 0] = ba; bp[t, 1] = bb
    s = 0 if off_s >= on_s - c else 1; cue = np.zeros(n, dtype=np.int8)
    for t in range(n - 1, -1, -1):
        cue[t] = s; s = bp[t, s]
    return cue


def values(name, rec, p):
    f1v = load(name)[4]
    return np.where(rec[:, 0] > 0, rec[:, 1] + f1v - p * rec[:, 2], f1v)


def plan_hind(name, rec, p, c):
    return viterbi(values(name, rec, p), c)


def plan_causal(name, rec, p, c):
    off, row, df, tdf, f1v, laps, lap, dist = load(name)
    val = values(name, rec, p); cue = np.zeros(len(val), dtype=np.int8)
    for L in range(1, laps + 1):
        k = np.flatnonzero(lap == L)
        if L == 1:
            cue[k] = viterbi(val[k], 0.0); continue
        kp = np.flatnonzero(lap == L - 1); dp = dist[kp]; o = np.argsort(dp); dps = dp[o]
        j = np.clip(np.searchsorted(dps, dist[k]), 1, len(dps) - 1)
        j = np.where(np.abs(dps[j - 1] - dist[k]) <= np.abs(dps[j] - dist[k]), j - 1, j)
        cue[k] = viterbi(val[kp][o][j], c)          # last lap's value at the same place on the track
    return cue


def score(name, cue):
    off, row, df, tdf, f1v, laps, lap, dist = load(name)
    i = [0]; n = len(cue)

    def step(tel, trk):
        o = {"lift_cue": int(cue[i[0] % n])}; i[0] += 1; return o
    r = dataclasses.asdict(off.evaluate_scenario(name, df, tdf, step, ir_scale=row[2], plots_dir=os.environ.get("TEMP", "."))[0])
    d = np.diff(np.concatenate([[0], cue, [0]])); on = np.flatnonzero(d == 1); of = np.flatnonzero(d == -1)
    ln = (of - on) * 0.1035 if len(on) else np.array([0.0]); gp = (on[1:] - of[:-1]) * 0.1035 if len(on) > 1 else np.array([99.0])
    b = r["score_breakdown"]; ks = list(b)
    return dict(total=r["score_total"], parts=[b[k] for k in ks[:3]], events=r["chatter_events"], f1=r["spatial_f1"], blocks=len(on) / laps,
                med_on=float(np.median(ln)), med_gap=float(np.median(gp)), short_on=int((ln < 0.5).sum()), short_gap=int((gp < 0.5).sum()))


def job(a):
    name, mode, p, c = a
    rec0 = record(name)
    plan = plan_causal if mode == "causal" else plan_hind
    cue = plan(name, rec0, p, c)
    out = {"mode": "hind1" if mode == "hind" else "causal1", "p": p, "c": c, **score(name, cue)}
    res = [out]
    for it in (2, 3):
        rec = record(name, forced=cue); cue = plan(name, rec, p, c)
        res.append({"mode": ("hind%d" if mode == "hind" else "causal%d") % it, "p": p, "c": c, **score(name, cue)})
    return res


if __name__ == "__main__":
    name = sys.argv[1]; nw = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    CS = json.loads(sys.argv[3]) if len(sys.argv) > 3 else [0.0, 0.01, 0.03, 0.05]
    PS = json.loads(sys.argv[4]) if len(sys.argv) > 4 else [2.0, 2.5, 3.0]
    jobs = [(name, mode, p, c) for mode in ("hind", "causal") for c in CS for p in PS]
    with Pool(nw) as pool:
        res = [x for r in pool.map(job, jobs, chunksize=1) for x in r]
    json.dump(res, open(os.path.join(HERE, "runs_local", "hind_blocks2_%s.json" % name), "w"))
    print(name, "| mode c: best price | total | pace energy ergonomics | events | blocks/lap | median block s | median gap s | blocks<0.5s | gaps<0.5s | F1")
    for mode in ("hind1", "hind2", "hind3", "causal1", "causal2", "causal3"):
        for c in CS:
            rr = [r for r in res if r["mode"] == mode and r["c"] == c]
            r = max(rr, key=lambda r: r["total"])
            print("  %-7s c %.3f: p %.1f | %6.2f | %s | %5d | %5.1f | %5.2f | %5.2f | %4d | %4d | %.3f" % (mode, c, r["p"], r["total"], " ".join("%.2f" % x for x in r["parts"]),
                  r["events"], r["blocks"], r["med_on"], r["med_gap"], r["short_on"], r["short_gap"], r["f1"]))
