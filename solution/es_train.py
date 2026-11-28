"""Fine-tune the brain directly on the scorer with an evolution strategy.

Each generation: draw M fresh generated stints and P random directions in weight space.
Every stint is driven with the centre weights and with centre +/- sigma*direction
(the same stints for all candidates), and the weights move along the directions that scored better.
Usage: es_train.py <generations> <pairs P> <stints M> <processes> [sigma] [lr] [start_json]
Writes es_brain_gNNN.json checkpoints and es_log.txt."""
import numpy as np, json, sys, time, os
from multiprocessing import Pool
import fastsim as fs, gen, harness as h

HERE = os.path.dirname(os.path.abspath(__file__))
THETA_FILE = os.path.join(HERE, "_es_theta.npy")
META_FILE = os.path.join(HERE, "_es_meta.json")
_track = None; _mod = None; _shapes = None

def shapes_of(brain):
    return [(len(W), len(W[0])) for W in brain["W"]]

def flat(brain):
    return np.concatenate([np.asarray(W, float).ravel() for W in brain["W"]] + [np.asarray(b, float) for b in brain["b"]])

def unflat(theta, shapes):
    W, b, k = [], [], 0
    for r, c in shapes:
        W.append(theta[k:k + r * c].reshape(r, c).tolist()); k += r * c
    for r, c in shapes:
        b.append(theta[k:k + r].tolist()); k += r
    return W, b

def work(args):
    """One stint, all candidates. Returns the score of each candidate."""
    global _track, _mod, _shapes
    seed, extreme = args
    if _track is None:
        _track = fs.load_track(); _mod = h.fresh()
    meta = json.load(open(META_FILE))
    _shapes = [tuple(x) for x in meta["shapes"]]
    rng = np.random.default_rng(seed)
    gen.ENDGAME_RANGE = (5.30, 5.60) if extreme else (5.05, 5.30)
    sc = gen.random_scenario(rng, _track, kind="endgame" if extreme else None, idx=seed)
    base = fs.baseline(sc, _track)
    thetas = np.load(THETA_FILE)
    mu, sd = meta["mu"], meta["sd"]
    out = np.zeros(len(thetas))
    for i, th in enumerate(thetas):
        W, b = unflat(th, _shapes)
        _mod.BRAIN = {"mu": mu, "sd": sd, "W": W, "b": b}
        _mod._POLICY = _mod.Policy()
        out[i] = fs.score(sc, _track, fs.run(sc, _track, step_fn=_mod.step), base=base)["total"]
    return out

def evaluate(pool, thetas, seeds, extreme_frac=0.0):
    np.save(THETA_FILE, np.asarray(thetas))
    n_ext = int(round(len(seeds) * extreme_frac))
    res = pool.map(work, [(s, i < n_ext) for i, s in enumerate(seeds)], chunksize=1)
    return np.array(res)                     # [stints, candidates]

def save(theta, shapes, mu, sd, name):
    W, b = unflat(theta, shapes)
    json.dump({"mu": mu, "sd": sd, "W": [np.round(w, 5).tolist() for w in W], "b": [np.round(x, 5).tolist() for x in b]},
              open(os.path.join(HERE, name), "w"))

if __name__ == "__main__":
    G, P, M, NP = (int(x) for x in sys.argv[1:5])
    sigma = float(sys.argv[5]) if len(sys.argv) > 5 else 0.03
    lr = float(sys.argv[6]) if len(sys.argv) > 6 else 0.02
    start = sys.argv[7] if len(sys.argv) > 7 else None
    m0 = h.fresh(**({"_brain": start} if start else {}))
    shapes = shapes_of(m0.BRAIN); mu, sd = m0.BRAIN["mu"], m0.BRAIN["sd"]
    theta = flat(m0.BRAIN); n = len(theta)
    json.dump({"shapes": shapes, "mu": list(mu), "sd": list(sd)}, open(META_FILE, "w"))
    rng = np.random.default_rng(12345); mom = np.zeros(n)
    VAL = list(range(900000, 900000 + 8 * NP))          # fixed held-out stints for the progress curve
    log = open(os.path.join(HERE, "es_log.txt"), "a")
    def say(s):
        print(s, flush=True); log.write(s + "\n"); log.flush()
    say(f"ES: {n} weights, {G} generations, {P} pairs, {M} stints/generation, sigma {sigma}, lr {lr}, start {start or 'embedded'}")
    with Pool(NP) as pool:
        v0 = evaluate(pool, [theta], VAL)[:, 0]
        say(f"gen   0 | held-out mean {v0.mean():.3f} (gate fails {int((v0 == 0).sum())}/{len(VAL)})")
        best = (v0.mean(), theta.copy())
        for g in range(1, G + 1):
            t0 = time.time()
            eps = rng.normal(0, 1, (P, n))
            cands = [theta] + [theta + sgn * sigma * e for e in eps for sgn in (1, -1)]
            seeds = [1000000 + g * 10000 + k for k in range(M)]
            F = evaluate(pool, cands, seeds, extreme_frac=0.15)
            f = F.mean(0)
            d = f[1::2] - f[2::2]                           # score(+) - score(-) for each direction
            grad = (d / (d.std() + 1e-9)) @ eps / P
            mom = 0.9 * mom + grad
            theta = theta + lr * mom
            msg = f"gen {g:3d} | minibatch centre {f[0]:.3f} best candidate {f.max():.3f} | mean |score diff| {np.abs(d).mean():.4f} | {time.time()-t0:.0f}s"
            if g % 5 == 0 or g == G:
                v = evaluate(pool, [theta], VAL)[:, 0]
                msg += f" | held-out mean {v.mean():.3f} (start {v0.mean():.3f}, gate fails {int((v == 0).sum())})"
                save(theta, shapes, mu, sd, f"es_brain_g{g:03d}.json")
                if v.mean() > best[0]:
                    best = (v.mean(), theta.copy()); save(theta, shapes, mu, sd, "es_brain_best.json")
            say(msg)
    say(f"best held-out mean {best[0]:.3f} (start {v0.mean():.3f}) -> es_brain_best.json")
