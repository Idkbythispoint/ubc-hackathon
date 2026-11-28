"""Train the brain (stint state -> log price) on hindsight labels and embed it in team_submission.py."""
import numpy as np, pickle, sys, re, os
from labels2 import PRICES

TAU = 0.3          # softness of the target over the price grid (score points)
HID = (32, 16)

def load(paths):
    X, Y, G = [], [], []
    lp = np.log(np.array(PRICES))
    for path in paths:
        for r in pickle.load(open(path, "rb")):
            s = np.array(r["scores"])
            if s.max() <= 0: continue
            w = np.exp((s - s.max()) / TAU); w /= w.sum()
            y = float((w * lp).sum())
            for f in r["feats"]:
                for row in f:
                    X.append(row); Y.append(y); G.append(r["seed"])
    return np.array(X, dtype=np.float64), np.array(Y), np.array(G)

def train(X, Y, G, epochs=40, seed=0, verbose=True):
    rng = np.random.default_rng(seed)
    groups = np.unique(G); rng.shuffle(groups)
    val_g = set(groups[: max(1, len(groups) * 15 // 100)].tolist())
    vm = np.array([g in val_g for g in G]); tm = ~vm
    mu = X[tm].mean(0); sd = X[tm].std(0) + 1e-6
    Xn = (X - mu) / sd
    sizes = [X.shape[1], *HID, 1]
    W = [rng.normal(0, np.sqrt(2.0 / sizes[i]), (sizes[i + 1], sizes[i])) for i in range(len(sizes) - 1)]
    b = [np.zeros(sizes[i + 1]) for i in range(len(sizes) - 1)]
    b[-1][:] = Y[tm].mean()
    params = W + b
    m = [np.zeros_like(p) for p in params]; v = [np.zeros_like(p) for p in params]
    def fwd(x):
        acts = [x]; h = x
        for i in range(len(W)):
            h = h @ W[i].T + b[i]
            if i < len(W) - 1: h = np.maximum(h, 0)
            acts.append(h)
        return acts
    Xt, Yt = Xn[tm], Y[tm]; n = len(Xt); t = 0; lr0 = 3e-3
    for ep in range(epochs):
        lr = lr0 * 0.5 * (1 + np.cos(np.pi * ep / epochs))
        perm = rng.permutation(n)
        for k in range(0, n, 512):
            idx = perm[k:k + 512]; acts = fwd(Xt[idx])
            d = (acts[-1][:, 0] - Yt[idx])[:, None] * (2.0 / len(idx))
            gW, gb = [None] * len(W), [None] * len(W)
            for i in reversed(range(len(W))):
                gW[i] = d.T @ acts[i] + 1e-4 * W[i]; gb[i] = d.sum(0)
                if i > 0: d = (d @ W[i]) * (acts[i] > 0)
            t += 1
            for j, g in enumerate(gW + gb):
                m[j] = 0.9 * m[j] + 0.1 * g; v[j] = 0.999 * v[j] + 0.001 * g * g
                params[j] -= lr * (m[j] / (1 - 0.9 ** t)) / (np.sqrt(v[j] / (1 - 0.999 ** t)) + 1e-8)
        if verbose and (ep % 10 == 9 or ep == epochs - 1):
            tr = np.sqrt(np.mean((fwd(Xt)[-1][:, 0] - Yt) ** 2)); va = np.sqrt(np.mean((fwd(Xn[vm])[-1][:, 0] - Y[vm]) ** 2))
            print(f"  epoch {ep+1:3d} train rmse(log price) {tr:.3f} val {va:.3f}  (predict-the-mean val {np.sqrt(np.mean((Y[vm]-Yt.mean())**2)):.3f})")
    return {"mu": mu, "sd": sd, "W": W, "b": b}

def embed(net, path="team_submission.py"):
    def fmt(a): return np.round(np.asarray(a), 5).tolist()
    blob = "BRAIN = {\n    'mu': %r,\n    'sd': %r,\n    'W': %r,\n    'b': %r,\n}" % (
        fmt(net["mu"]), fmt(net["sd"]), [fmt(w) for w in net["W"]], [fmt(x) for x in net["b"]])
    s = open(path, encoding="utf-8").read()
    if "# <<BRAIN_BEGIN>>" in s:
        a = s.index("# <<BRAIN_BEGIN>>"); e = s.index("# <<BRAIN_END>>")
        s = s[:a] + "# <<BRAIN_BEGIN>>\n" + blob + "\n" + s[e:]
    else:
        s = s.replace("BRAIN = None\n# <<BRAIN_WEIGHTS>>", "# <<BRAIN_BEGIN>>\n" + blob + "\n# <<BRAIN_END>>")
    open(path, "w", encoding="utf-8").write(s)
    print("embedded brain in", path, f"({os.path.getsize(path)/1024:.0f} kB)")

if __name__ == "__main__":
    # usage: train_brain.py [labels.pkl ...] [--json out.json]   (with --json the weights go to a file
    # instead of into team_submission.py, so candidates can be compared first)
    args = sys.argv[1:]; out_json = None
    if "--json" in args:
        k = args.index("--json"); out_json = args[k + 1]; args = args[:k] + args[k + 2:]
    paths = args or ["labels_train.pkl"]
    X, Y, G = load(paths)
    print("samples", X.shape, "stints", len(np.unique(G)), "target price: median %.2f, 10%% %.2f, 90%% %.2f" % tuple(np.exp(np.quantile(Y, [0.5, 0.1, 0.9]))))
    net = train(X, Y, G)
    if out_json:
        import json
        json.dump({"mu": np.round(net["mu"], 5).tolist(), "sd": np.round(net["sd"], 5).tolist(),
                   "W": [np.round(w, 5).tolist() for w in net["W"]], "b": [np.round(x, 5).tolist() for x in net["b"]]}, open(out_json, "w"))
        print("weights written to", out_json)
    else:
        embed(net)
