"""nnx_es.py <model> <init.json> <outdir> [--gens G] [--pairs P] [--stints M] [--sigma S] [--lr LR] [--l2 L]
           [--val_n N] [--val_every K] [--workers W] [--hours H] [--patience K2] [--seed0 S0] [--min_gain_se Z]
Evolution strategy on top of the BC network of model m2 / m3 / m4 / m4p (nnx_lib.MODELS), against the
human-in-the-loop score at the model's objective levels (m3: perfect driver = official scorer physics; m2 / m4:
good / typical / tired).  The score already contains chatter (8 x (1 - events / budget)) and the gates (0 if failed).

Each generation: M fresh generated stints (seeds S0 + g*M ..; default S0 7060000, inside the 7000000-7099999 training
range; never public files, never validation 6200000+ or the reserved 7300000-7300099); stint j gets level
levels[j % n] and human seed = its seed (common random numbers: the same stints, levels and human draws for every
candidate).  P antithetic Gaussian directions over all weights; fitness = mean stint score, rank-shaped; step = Adam on
the ES gradient - l2 (theta - theta_BC).  Every K generations the centre is scored on N fixed validation stints
(6200000 ..) at EVERY objective level (human seed 0), paired against the BC network and the teacher; a new best is
kept only with no more gate failures than BC and a gain over BC of more than Z standard errors (best.json)."""
import sys, os, json, time
import numpy as np
from multiprocessing import Pool
import nnx_lib as L

args = sys.argv[1:]
model, init_path, outdir = args[0], args[1], args[2]
opt = {"--gens": "400", "--pairs": "8", "--stints": "9", "--sigma": "0.02", "--lr": "0.003", "--l2": "0.5",
       "--val_n": "40", "--val_every": "5", "--workers": "22", "--hours": "2.5", "--patience": "10", "--seed": "1",
       "--seed0": "7060000", "--min_gain_se": "1.5"}
for k in range(3, len(args), 2):
    opt[args[k]] = args[k + 1]
G = int(opt["--gens"]); P = int(opt["--pairs"]); M = int(opt["--stints"]); SIG = float(opt["--sigma"])
LR = float(opt["--lr"]); L2 = float(opt["--l2"]); VN = int(opt["--val_n"]); VK = int(opt["--val_every"])
NW = int(opt["--workers"]); HOURS = float(opt["--hours"]); PAT = int(opt["--patience"]); S0 = int(opt["--seed0"])
LEVELS = L.MODELS[model]["levels"]
os.makedirs(outdir, exist_ok=True)
BASE = L.load_net(init_path)


def init():
    L.priority()


def work(job):
    theta, seed, level, hs = job
    net = None if theta is None else L.unflat(theta, BASE)
    r, _ = L.run(seed, model, net=net, level=level, hseed=hs)
    return r["total"], r["fails"] != [], r["min_v"], r["events"]


def ranks(x):
    x = np.asarray(x)
    order = x.argsort()
    rk = np.empty(len(x))
    rk[order] = np.arange(len(x))
    for v in np.unique(x):
        m = x == v
        if m.sum() > 1:
            rk[m] = rk[m].mean()
    return rk / (len(x) - 1) - 0.5


def main():
    t_start = time.time()
    theta0 = L.flat(BASE)
    theta = theta0.copy()
    D = len(theta)
    m_ = np.zeros(D); v_ = np.zeros(D); b1, b2 = 0.9, 0.999
    vjobs = [(s, lv, 0) for s in range(6200000, 6200000 + VN) for lv in LEVELS]
    log = open(os.path.join(outdir, "es_log.txt"), "a")

    def say(s):
        print(s, flush=True)
        log.write(s + "\n")
        log.flush()
    rng = np.random.default_rng(int(opt["--seed"]))
    with Pool(NW, initializer=init) as pool:
        tcache = os.path.join(outdir, "teacher_val.json")
        if os.path.exists(tcache):
            tval = np.array(json.load(open(tcache)))
        else:
            tval = np.array([r[0] for r in pool.map(work, [(None,) + j for j in vjobs], chunksize=1)])
            json.dump(tval.tolist(), open(tcache, "w"))

        def validate(th):
            res = pool.map(work, [(th,) + j for j in vjobs], chunksize=1)
            sc = np.array([r[0] for r in res])
            d = sc - tval
            return sc.mean(), d.mean(), d.std(ddof=1) / len(d) ** 0.5, sum(r[1] for r in res), min(r[2] for r in res), sc
        v0 = validate(theta)
        sc0 = v0[5]
        nf0 = v0[3]          # gate failures of the BC network on the validation runs: a new best may not have more
        best = (v0[0], 0)
        json.dump(L.to_json(L.unflat(theta, BASE)), open(os.path.join(outdir, "best.json"), "w"))
        json.dump({"bc": sc0.tolist(), "teacher": tval.tolist(), "jobs": vjobs}, open(os.path.join(outdir, "val_gen0.json"), "w"))
        say("model %s levels %s  D %d  P %d M %d sigma %g lr %g l2 %g | gen 0 val %.3f (teacher %.3f) diff %+.3f +- %.3f fails %d minV %.1f  n %d"
            % (model, LEVELS, D, P, M, SIG, LR, L2, v0[0], tval.mean(), v0[1], v0[2], v0[3], v0[4], len(vjobs)))
        since = 0
        for g in range(1, G + 1):
            t0 = time.time()
            seeds = [S0 + (g - 1) * M + j for j in range(M)]
            st = [(s, LEVELS[j % len(LEVELS)], s) for j, s in enumerate(seeds)]
            eps = rng.standard_normal((P, D))
            jobs = []
            for i in range(P):
                for sgn in (1.0, -1.0):
                    th = theta + sgn * SIG * eps[i]
                    jobs += [(th,) + j for j in st]
            res = pool.map(work, jobs, chunksize=1)
            F = np.array([r[0] for r in res]).reshape(2 * P, M).mean(1)
            nfail = sum(r[1] for r in res)
            Fp, Fm = F[0::2], F[1::2]
            R = ranks(F)
            Rp, Rm = R[0::2], R[1::2]
            grad = ((Rp - Rm)[:, None] * eps).sum(0) / (2 * P * SIG)
            grad -= L2 * (theta - theta0)
            m_ = b1 * m_ + (1 - b1) * grad
            v_ = b2 * v_ + (1 - b2) * grad * grad
            mh = m_ / (1 - b1 ** g); vh = v_ / (1 - b2 ** g)
            theta = theta + LR * mh / (np.sqrt(vh) + 1e-8)
            say("gen %3d  F mean %.3f  best %.3f worst %.3f  |F+ - F-| %.3f  fails %d  |dtheta| %.3f  %.0fs"
                % (g, F.mean(), F.max(), F.min(), np.abs(Fp - Fm).mean(), nfail, np.linalg.norm(theta - theta0), time.time() - t0))
            if g % VK == 0:
                v = validate(theta)
                db = v[5] - sc0
                dbm, dbse = db.mean(), db.std(ddof=1) / len(db) ** 0.5
                tag = ""
                if v[0] > best[0] and v[3] <= nf0 and dbm > float(opt["--min_gain_se"]) * dbse:
                    best = (v[0], g)
                    since = 0
                    tag = "  * new best"
                    json.dump(L.to_json(L.unflat(theta, BASE), {"gen": g}), open(os.path.join(outdir, "best.json"), "w"))
                else:
                    since += 1
                json.dump(L.to_json(L.unflat(theta, BASE), {"gen": g}), open(os.path.join(outdir, "last.json"), "w"))
                say("VAL gen %3d  val %.3f  vs BC %+.3f +- %.3f  vs teacher %+.3f +- %.3f  fails %d  minV %.1f  (best %.3f @ %d)%s"
                    % (g, v[0], dbm, dbse, v[1], v[2], v[3], v[4], best[0], best[1], tag))
                if since >= PAT:
                    say("early stop: %d validations without a new best" % since)
                    break
            if time.time() - t_start > HOURS * 3600:
                say("time limit reached")
                break
        say("done. best val %.3f at gen %d" % best)


if __name__ == "__main__":
    main()
