"""nnx_collect.py <model> <n> <seed0> <keep> <out.npz> [workers] [net.json | -] [--levels=a,b,..] [--cfg=json]
Collect (features, teacher label, weight) rows on generated stints for model m2 / m3 / m4 / m4p (nnx_lib.MODELS).
The simulated driver's level cycles through the model's objective levels (stint seed % n_levels), human seed =
stint seed.  Without net.json the teacher drives (behaviour-cloning data); with it the network drives and the
teacher's label of every visited state is recorded (DAgger data).  Rows are kept with probability `keep` (rows whose
desired cue cannot change the output, weight 0, are kept with probability keep / 4).  --levels overrides the
model's objective levels (e.g. --levels=perfect for the official-scorer regime of a human model); --cfg adds CONFIG
overrides (e.g. the late-driver protection sh_lead / sh_add)."""
import sys, time, json
import numpy as np
from multiprocessing import Pool
import nnx_lib as L

_net = None
_model = None
_lv = None
_cfg = None


def init(model, net_path, lv, cfg):
    global _net, _model, _lv, _cfg
    L.priority()
    _model = model; _lv = lv; _cfg = cfg
    if net_path and net_path != "-":
        _net = L.load_net(net_path)


def work(args):
    seed, keep = args
    lv = _lv or L.MODELS[_model]["levels"]
    level = lv[seed % len(lv)]
    r, p = L.run(seed, _model, net=_net, level=level, hseed=seed, record=True, cfg_extra=_cfg)
    x = np.asarray(p.rec["x"], np.float32)
    y = np.asarray(p.rec["y"], np.int8)
    w = np.asarray(p.rec["w"], np.int8)
    rng = np.random.default_rng(seed + 17)
    u = rng.random(len(y))
    k = u < np.where(w == 1, keep, keep / 4.0)
    return seed, level, x[k], y[k], w[k], L.slim(r)


if __name__ == "__main__":
    kw = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--"))
    argv = [a for a in sys.argv if not a.startswith("--")]
    lvo = kw["levels"].split(",") if "levels" in kw else None
    cfgo = json.loads(kw["cfg"]) if "cfg" in kw else None
    model = argv[1]; n = int(argv[2]); s0 = int(argv[3]); keep = float(argv[4]); out = argv[5]
    nw = int(argv[6]) if len(argv) > 6 else 4
    net_path = argv[7] if len(argv) > 7 else ""
    jobs = [(s, keep) for s in range(s0, s0 + n)]
    X, Y, Wt, S, R = [], [], [], [], []
    t0 = time.time()
    with Pool(nw, initializer=init, initargs=(model, net_path, lvo, cfgo)) as pool:
        for i, (seed, level, x, y, w, r) in enumerate(pool.imap_unordered(work, jobs, chunksize=1)):
            X.append(x); Y.append(y); Wt.append(w); S.append(np.full(len(y), seed, np.int64))
            R.append(dict(seed=seed, level=level, **r))
            if (i + 1) % 50 == 0:
                print("done %d / %d  %.0fs" % (i + 1, len(jobs), time.time() - t0), flush=True)
    np.savez_compressed(out, x=np.concatenate(X), y=np.concatenate(Y), w=np.concatenate(Wt), s=np.concatenate(S))
    json.dump(R, open(out.replace(".npz", "_scores.json"), "w"))
    tot = np.array([r["total"] for r in R])
    print("model %s stints %d rows %d  mean score %.3f  fails %d  agree %.5f  %.0fs" % (
        model, len(R), sum(len(y) for y in Y), tot.mean(), sum(1 for r in R if r["fails"]),
        1.0 - sum(r["n_diff"] for r in R) / max(1.0, sum(r["n_net"] for r in R)), time.time() - t0), flush=True)
