"""nnx_eval.py <model> '<json {name: net.json | "teacher"}>' <levels,comma> <seed0> <n_stints> <n_hseeds> <out.json> [workers]
Human-in-the-loop evaluation (NOT the official score; level "perfect" = official scorer physics) of networks for
model m2 / m3 / m4 / m4p on generated stints seed0 .. seed0+n-1 (or "pub" = the 5 public stints, weighted as
test.py).  Same stints and human seeds for every entry (common random numbers); paired differences vs the first."""
import sys, json, time
import numpy as np
from multiprocessing import Pool
import nnx_lib as L

_N = {}
WPUB = [1.0, 1.0, 1.2, 1.2, 1.1]


def init(nets):
    L.priority()
    for k, v in nets.items():
        _N[k] = None if v == "teacher" else L.load_net(v)


def work(job):
    model, name, level, seed, hs = job
    t0 = time.time()
    r, P = L.run(seed, model, net=_N[name], level=level, hseed=hs)
    return dict(name=name, level=level, stint=seed, hseed=hs, secs=time.time() - t0, **L.slim(r))


def table(rows, names, levels, pub):
    out = []
    for lv in levels:
        base = {}
        for nm in names:
            rr = sorted([r for r in rows if r["name"] == nm and r["level"] == lv], key=lambda r: (r["stint"], r["hseed"]))
            if pub:
                # weighted public score per human seed, then mean over seeds
                hsd = sorted(set(r["hseed"] for r in rr))
                v = np.array([sum(WPUB[-r["stint"] - 1] * r["total"] for r in rr if r["hseed"] == h) / sum(WPUB) for h in hsd])
            else:
                v = np.array([r["total"] for r in rr])
            nf = sum(1 for r in rr if r["fails"]); fv = sum(1 for r in rr if "V" in str(r["fails"]) or "volt" in str(r["fails"]).lower())
            mv = min(r["min_v"] for r in rr) if rr else float("nan")
            ev = np.mean([r["events"] for r in rr]); f1 = np.mean([r["f1pts"] for r in rr])
            if not base:
                base = dict(v=v)
                d = ""
            else:
                dd = v - base["v"]
                d = "  diff vs %s %+.3f +- %.3f" % (names[0], dd.mean(), dd.std(ddof=1) / np.sqrt(len(dd)) if len(dd) > 1 else 0.0)
            se = v.std(ddof=1) / np.sqrt(len(v)) if len(v) > 1 else 0.0
            line = "%-8s %-22s n %4d  mean %.3f +- %.3f  fail runs %d (V %d) min V %.1f  events %.2f  f1pts %.3f%s" % (
                lv, nm, len(v), v.mean(), se, nf, fv, mv, ev, f1, d)
            out.append(line)
    return out


if __name__ == "__main__":
    model = sys.argv[1]; nets = json.loads(sys.argv[2]); levels = sys.argv[3].split(",")
    pub = sys.argv[4] == "pub"
    s0 = 0 if pub else int(sys.argv[4]); n = int(sys.argv[5]); nh = int(sys.argv[6]); out = sys.argv[7]
    nw = int(sys.argv[8]) if len(sys.argv) > 8 else 4
    seeds = [-1, -2, -3, -4, -5] if pub else list(range(s0, s0 + n))
    names = list(nets)
    jobs = [(model, nm, lv, s, h) for s in seeds for lv in levels for h in range(nh if lv != "perfect" else 1) for nm in names]
    t0 = time.time()
    rows = []
    with Pool(nw, initializer=init, initargs=(nets,)) as pool:
        for i, r in enumerate(pool.imap_unordered(work, jobs, chunksize=1)):
            rows.append(r)
            if (i + 1) % 200 == 0:
                print("done %d / %d  %.0fs" % (i + 1, len(jobs), time.time() - t0), flush=True)
    lines = table(rows, names, levels, pub)
    print("\n".join(lines))
    json.dump({"model": model, "nets": nets, "levels": levels, "seeds": [seeds[0], seeds[-1]], "n_hseeds": nh,
               "rows": rows, "table": lines}, open(out, "w"))
