"""nn_collect.py <n> <seed0> <keep> <out.npz> [workers] [net.json]
Collect (features, teacher label, forced) rows on generated stints (mix).  Without net.json the
teacher drives (behaviour cloning data); with it the network drives and the teacher's label of
every visited state is recorded (DAgger data).  Rows are kept with probability `keep`
(all rows of the five public stints are collected separately with seed0 = -1)."""
import sys, time, json
import numpy as np
from multiprocessing import Pool
import nn_lib as L

_net = None


def init(net_path):
    global _net
    L.low_priority()
    if net_path:
        _net = L.load_net(net_path)


def work(args):
    seed, keep = args
    if seed < 0:
        import fastsim as fs
        sc = fs.load_public()[-seed - 1]
    else:
        sc = L.scenario(seed)
    r, p = L.run(sc, net=_net, record=True)
    x = np.asarray(p.rec["x"], np.float32)
    y = np.asarray(p.rec["y"], np.int8)
    f = np.asarray(p.rec["f"], np.int8)
    o = np.asarray(p.rec["o"], np.int8)
    rng = np.random.default_rng(abs(seed) + 17)
    k = rng.random(len(y)) < keep
    return seed, x[k], y[k], f[k], o[k], L.slim(r)


if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); keep = float(sys.argv[3]); out = sys.argv[4]
    nw = int(sys.argv[5]) if len(sys.argv) > 5 else 6
    net_path = sys.argv[6] if len(sys.argv) > 6 else ""
    jobs = [(-k, 1.0) for k in range(1, 6)] if s0 < 0 else [(s, keep) for s in range(s0, s0 + n)]
    X, Y, F, O, S, R = [], [], [], [], [], []
    t0 = time.time()
    with Pool(nw, initializer=init, initargs=(net_path,)) as pool:
        for i, (seed, x, y, f, o, r) in enumerate(pool.imap_unordered(work, jobs, chunksize=2)):
            X.append(x); Y.append(y); F.append(f); O.append(o); S.append(np.full(len(y), seed, np.int64)); R.append(dict(seed=seed, **r))
            if (i + 1) % 100 == 0:
                print("done %d / %d  %.0fs" % (i + 1, len(jobs), time.time() - t0), flush=True)
    np.savez_compressed(out, x=np.concatenate(X), y=np.concatenate(Y), f=np.concatenate(F), o=np.concatenate(O),
                        s=np.concatenate(S))
    json.dump(R, open(out.replace(".npz", "_scores.json"), "w"))
    tot = np.array([r["total"] for r in R])
    print("stints %d rows %d  mean score %.3f  fails %d  %.0fs" % (len(R), sum(len(y) for y in Y), tot.mean(),
          sum(1 for r in R if r["fails"]), time.time() - t0), flush=True)
