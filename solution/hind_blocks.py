"""hind_blocks.py [name] [workers] - what a cue with few, long blocks can score (hindsight, official scorer).
Pass 1: run the strategy on the file and record, for every row, what a lift would save (% SoC) and cost (s).
Then, for a time price p and a penalty c per cue switch, choose the on/off sequence that maximises
sum(row value) - c * switches (Viterbi over the whole stint) and score exactly that cue with the official scorer.
c = 0 is the per-row rule; a large c leaves a few long blocks.  Lower bound on the hindsight frontier: the row
values were recorded under the flickering cue."""
import os, sys, json, dataclasses, importlib.util
import numpy as np
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); DATA = os.path.join(ROOT, "Data for Algorithm")


def load():
    spec = importlib.util.spec_from_file_location("official_test_hb", os.path.join(ROOT, "test.py")); off = importlib.util.module_from_spec(spec)
    sys.modules["official_test_hb"] = off; spec.loader.exec_module(off); off.plot_scenario_comparison = lambda *a, **k: ""
    return off


def record(name):
    off = load(); row = [s for s in off.PUBLIC_DATASETS if s[0] == name][0]
    df = off.load_clean_csv(os.path.join(DATA, row[1])); tdf = off.load_clean_csv(os.path.join(DATA, "track.csv"))
    sp = importlib.util.spec_from_file_location("strat_hb", os.path.join(HERE, "cand_v10.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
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
        return o
    off.simulate_trace(df, tdf, step, ir_scale=row[2])
    rec = np.array(rec)
    dnb = np.array([off.lookup_track_context(tdf, float(x))["dist_to_next_brake_m"] for x in df["lap_distance_m"].values])
    win = (dnb >= 10) & (dnb <= 85) & (df["brake_pct"].values == 0)
    laps = int(df["lap"].max())
    f1v = np.where(win, 12.8, -4.0) / (laps * 700.0)
    return rec, f1v, laps


def viterbi(val, c):
    n = len(val); off_s = 0.0; on_s = -c + 0.0; bp = np.zeros((n, 2), dtype=np.int8)
    off_s, on_s = 0.0, -1e18
    for t in range(n):
        a = off_s if off_s >= on_s - c else on_s - c; ba = 0 if off_s >= on_s - c else 1
        b = on_s if on_s >= off_s - c else off_s - c; bb = 1 if on_s >= off_s - c else 0
        off_s, on_s = a, b + val[t]; bp[t, 0] = ba; bp[t, 1] = bb
    s = 0 if off_s >= on_s - c else 1; cue = np.zeros(n, dtype=np.int8)
    for t in range(n - 1, -1, -1):
        cue[t] = s; s = bp[t, s]
    return cue


def score(job):
    name, p, c, w, cue = job
    off = load(); row = [s for s in off.PUBLIC_DATASETS if s[0] == name][0]
    df = off.load_clean_csv(os.path.join(DATA, row[1])); tdf = off.load_clean_csv(os.path.join(DATA, "track.csv"))
    i = [0]; n = len(cue)

    def step(tel, trk):
        o = {"lift_cue": int(cue[i[0] % n])}; i[0] += 1; return o
    r = dataclasses.asdict(off.evaluate_scenario(name, df, tdf, step, ir_scale=row[2], plots_dir=os.environ.get("TEMP", "."))[0])
    on = np.flatnonzero(np.diff(np.concatenate([[0], cue])) == 1); offs = np.flatnonzero(np.diff(np.concatenate([cue, [0]])) == -1)
    ln = (offs - on + 1) * 0.1035 if len(on) else np.array([0.0])
    return dict(p=p, c=c, w=w, total=r["score_total"], br=r["score_breakdown"], events=r["chatter_events"], f1=r["spatial_f1"], blocks=len(on),
                med_s=float(np.median(ln)), short=int((ln < 0.5).sum()), gates=r.get("gate_failures", r.get("failed_gates", "")))


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "ds1_unmanaged"; nw = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    CS = json.loads(sys.argv[3]) if len(sys.argv) > 3 else (0.0, 0.003, 0.01, 0.02, 0.04, 0.08, 0.15, 0.3)
    PS = json.loads(sys.argv[4]) if len(sys.argv) > 4 else (1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0)
    rec, f1v, laps = record(name)
    acts, save, loss = rec[:, 0] > 0, rec[:, 1], rec[:, 2]
    print(name, "rows %d, rows where a lift acts %d, laps %d" % (len(rec), acts.sum(), laps), flush=True)
    jobs = []
    for w in (1.0,):
        for c in CS:
            for p in PS:
                val = np.where(acts, save + w * f1v - p * loss, w * f1v)
                jobs.append((name, p, c, w, viterbi(val, c)))
    with Pool(nw) as pool:
        res = pool.map(score, jobs)
    json.dump(res, open(os.path.join(HERE, "runs_local", "hind_blocks_%s_%d.json" % (name, len(CS) * 100 + len(PS))), "w"))
    print("penalty c | best price | total | pace energy ergonomics | chatter events | cue blocks per lap | median block s | blocks < 0.5 s | F1")
    for c in sorted({r["c"] for r in res}):
        rr = [r for r in res if r["c"] == c]
        for r in sorted(rr, key=lambda r: -r["total"])[:1]:
            b = r["br"]; ks = list(b)
            print("  c %.3f | p %.1f | %6.2f | %s | events %5d | %5.1f | %5.2f | %4d | %.3f %s" % (c, r["p"], r["total"], " ".join("%.2f" % b[k] for k in ks[:3]), r["events"],
                  r["blocks"] / laps, r["med_s"], r["short"], r["f1"], r["gates"] or ""))
