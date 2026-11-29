"""nn_es.py <init.json> <outdir> [--gens G] [--pairs P] [--stints M] [--sigma S] [--lr LR] [--l2 L]
          [--val_n N] [--val_every K] [--workers W] [--hours H] [--patience K2]
Evolution strategy on top of the BC network, against the real score (perfect driver).

Each generation: M fresh generated stints (seeds 7000000 + g*M ..; never public files, never the
validation 6200000+ or test 6300000+ ranges) and P antithetic Gaussian directions eps_i over ALL
network weights.  Every stint is driven with theta +- sigma*eps_i (common random numbers: the same
stints for every candidate).  Fitness of a candidate = mean stint score; fitnesses are rank-shaped;
the step is Adam on  g = sum_i (r_i+ - r_i-) eps_i / (2 P sigma)  - l2 * (theta - theta_BC)
(the L2 pull toward the BC weights is the BC regulariser).  Every K generations the centre is
scored on N fixed validation stints (6200000..), paired against the teacher; the best validated
checkpoint is kept (best.json).  Stops after G generations, H hours, or `patience` validations
without a new best."""
import sys, os, json, time
import numpy as np
from multiprocessing import Pool
import nn_lib as L

args = sys.argv[1:]
init_path, outdir = args[0], args[1]
opt = {"--gens": "400", "--pairs": "8", "--stints": "6", "--sigma": "0.02", "--lr": "0.005", "--l2": "0.0",
       "--val_n": "60", "--val_every": "5", "--workers": "6", "--hours": "3.0", "--patience": "12", "--seed": "1", "--layers": "all", "--min_gain_se": "1.5"}
for k in range(2, len(args), 2):
    opt[args[k]] = args[k + 1]
G = int(opt["--gens"]); P = int(opt["--pairs"]); M = int(opt["--stints"]); SIG = float(opt["--sigma"])
LR = float(opt["--lr"]); L2 = float(opt["--l2"]); VN = int(opt["--val_n"]); VK = int(opt["--val_every"])
NW = int(opt["--workers"]); HOURS = float(opt["--hours"]); PAT = int(opt["--patience"])
os.makedirs(outdir, exist_ok=True)
BASE = L.load_net(init_path)


layer_mask = L.layer_mask
_scs = {}


def init():
    L.low_priority()


def work(job):
    theta, seed = job
    if seed not in _scs:
        if len(_scs) > 40:
            _scs.clear()
        _scs[seed] = L.scenario(seed)
    r, _ = L.run(_scs[seed], net=L.unflat(theta, BASE))
    return r["total"], r["fails"] != [], r["min_v"]


def ranks(x):
    """Centered ranks in [-0.5, 0.5] (ties averaged)."""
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
    MASK = layer_mask(BASE, opt["--layers"]).astype(float)
    MS = float(opt["--min_gain_se"])
    m_ = np.zeros(D); v_ = np.zeros(D); b1, b2 = 0.9, 0.999
    val_seeds = list(range(6200000, 6200000 + VN))
    tcache = os.path.join(L.OUT, "teacher_val_%d.json" % VN)
    log = open(os.path.join(outdir, "es_log.txt"), "a")

    def say(s):
        print(s, flush=True)
        log.write(s + "\n")
        log.flush()
    rng = np.random.default_rng(int(opt["--seed"]))
    with Pool(NW, initializer=init) as pool:
        if os.path.exists(tcache):
            tval = json.load(open(tcache))
        else:
            tval = [r["total"] for r in pool.map(_teacher_val, val_seeds, chunksize=2)]
            json.dump(tval, open(tcache, "w"))
        tval = np.array(tval)

        def validate(th):
            res = pool.map(work, [(th, s) for s in val_seeds], chunksize=2)
            sc = np.array([r[0] for r in res])
            d = sc - tval
            return sc.mean(), d.mean(), d.std(ddof=1) / len(d) ** 0.5, sum(r[1] for r in res), min(r[2] for r in res), sc
        v0 = validate(theta)
        sc0 = v0[5]
        best = (v0[0], 0)
        json.dump(L.to_json(L.unflat(theta, BASE)), open(os.path.join(outdir, "best.json"), "w"))
        say("D %d (moved %d)  P %d M %d sigma %g lr %g l2 %g layers %s | gen 0 val %.3f (teacher %.3f) diff %+.3f +- %.3f fails %d minV %.1f"
            % (D, int(MASK.sum()), P, M, SIG, LR, L2, opt["--layers"], v0[0], tval.mean(), v0[1], v0[2], v0[3], v0[4]))
        since = 0
        for g in range(1, G + 1):
            t0 = time.time()
            seeds = [7000000 + (g - 1) * M + j for j in range(M)]
            eps = rng.standard_normal((P, D)) * MASK
            jobs = []
            for i in range(P):
                for sgn in (1.0, -1.0):
                    th = theta + sgn * SIG * eps[i]
                    jobs += [(th, s) for s in seeds]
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
                if v[0] > best[0] and v[3] == 0 and dbm > MS * dbse:
                    best = (v[0], g)
                    since = 0
                    tag = "  * new best"
                    json.dump(L.to_json(L.unflat(theta, BASE)), open(os.path.join(outdir, "best.json"), "w"))
                else:
                    since += 1
                json.dump(L.to_json(L.unflat(theta, BASE)), open(os.path.join(outdir, "last.json"), "w"))
                say("VAL gen %3d  val %.3f  vs BC %+.3f +- %.3f  vs teacher %+.3f +- %.3f  fails %d  minV %.1f  (best %.3f @ %d)%s"
                    % (g, v[0], dbm, dbse, v[1], v[2], v[3], v[4], best[0], best[1], tag))
                if since >= PAT:
                    say("early stop: %d validations without a new best" % since)
                    break
            if time.time() - t_start > HOURS * 3600:
                say("time limit reached")
                break
        say("done. best val %.3f at gen %d" % best)


def _teacher_val(seed):
    r, _ = L.run(L.scenario(seed), net=None)
    return L.slim(r)


if __name__ == "__main__":
    main()
