"""GPU training round for the brain (PyTorch).

Trains a sweep of networks on the hindsight labels, all on the GPU: several sizes,
several label temperatures (TAU) and several random seeds. Every model is written as a
JSON weight file (same format the submission embeds), with its validation error.
The closed-loop winner is chosen afterwards by select_brain.py (CPU rollouts).

Usage: train_brain_gpu.py labels.pkl [labels2.pkl ...] [--out DIR] [--epochs N]"""
import sys, os, json, pickle, time
import numpy as np
import torch

from labels2 import PRICES

ARCHS = [(32, 16), (64, 32), (64, 64)]
TAUS = [0.15, 0.3, 0.6, 1.2]
SEEDS = [0, 1, 2]
BATCH = 8192      # 1.6 million rows: large batches keep the GPU busy instead of the Python loop

def load(paths, tau):
    X, Y, G = [], [], []
    lp = np.log(np.array(PRICES))
    for path in paths:
        for r in pickle.load(open(path, "rb")):
            s = np.array(r["scores"])
            if s.max() <= 0:
                continue
            w = np.exp((s - s.max()) / tau); w /= w.sum()
            y = float((w * lp).sum())
            for f in r["feats"]:
                for row in f:
                    X.append(row); Y.append(y); G.append(r["seed"])
    return np.array(X, dtype=np.float64), np.array(Y), np.array(G)

def train_one(X, Y, G, arch, seed, epochs, dev):
    rng = np.random.default_rng(1000 + seed)
    groups = np.unique(G); rng.shuffle(groups)
    val_g = set(groups[: max(1, len(groups) * 15 // 100)].tolist())     # split by stint, never by lap
    vm = np.array([g in val_g for g in G]); tm = ~vm
    mu = X[tm].mean(0); sd = X[tm].std(0) + 1e-6
    Xt = torch.tensor((X[tm] - mu) / sd, dtype=torch.float32, device=dev)
    Yt = torch.tensor(Y[tm], dtype=torch.float32, device=dev)
    Xv = torch.tensor((X[vm] - mu) / sd, dtype=torch.float32, device=dev)
    Yv = torch.tensor(Y[vm], dtype=torch.float32, device=dev)
    torch.manual_seed(seed)
    sizes = [X.shape[1], *arch, 1]
    layers = []
    for i in range(len(sizes) - 1):
        layers.append(torch.nn.Linear(sizes[i], sizes[i + 1]))
        if i < len(sizes) - 2:
            layers.append(torch.nn.ReLU())
    net = torch.nn.Sequential(*layers).to(dev)
    with torch.no_grad():
        net[-1].bias.fill_(float(Yt.mean()))
    opt = torch.optim.AdamW(net.parameters(), lr=3e-3, weight_decay=1e-4)
    n = len(Xt); steps = epochs * ((n + BATCH - 1) // BATCH)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=steps)
    best = (1e9, None)
    for ep in range(epochs):
        perm = torch.randperm(n, device=dev)
        net.train()
        for k in range(0, n, BATCH):
            idx = perm[k:k + BATCH]
            loss = torch.mean((net(Xt[idx])[:, 0] - Yt[idx]) ** 2)
            opt.zero_grad(set_to_none=True); loss.backward(); opt.step(); sched.step()
        net.eval()
        with torch.no_grad():
            va = float(torch.sqrt(torch.mean((net(Xv)[:, 0] - Yv) ** 2)))
        if va < best[0]:
            best = (va, {k: v.detach().cpu().numpy().copy() for k, v in net.state_dict().items()})
    with torch.no_grad():
        tr = float(torch.sqrt(torch.mean((net(Xt)[:, 0] - Yt) ** 2)))
        base = float(torch.sqrt(torch.mean((Yv - Yt.mean()) ** 2)))
    sdict = best[1]
    lin = [k for k in sdict if k.endswith("weight")]
    W = [sdict[k] for k in lin]; b = [sdict[k.replace("weight", "bias")] for k in lin]
    return {"mu": mu, "sd": sd, "W": W, "b": b}, tr, best[0], base

if __name__ == "__main__":
    args = sys.argv[1:]; out = "brains"; epochs = 30
    if "--out" in args:
        k = args.index("--out"); out = args[k + 1]; args = args[:k] + args[k + 2:]
    if "--epochs" in args:
        k = args.index("--epochs"); epochs = int(args[k + 1]); args = args[:k] + args[k + 2:]
    paths = args
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("torch", torch.__version__, "| device:", dev, "|", torch.cuda.get_device_name(0) if dev.type == "cuda" else "NO GPU - running on CPU")
    os.makedirs(out, exist_ok=True)
    t00 = time.time(); rows = []
    for tau in TAUS:
        X, Y, G = load(paths, tau)
        print(f"TAU {tau}: samples {X.shape}, stints {len(np.unique(G))}, target price median {np.exp(np.median(Y)):.2f} "
              f"(10% {np.exp(np.quantile(Y, 0.1)):.2f}, 90% {np.exp(np.quantile(Y, 0.9)):.2f})", flush=True)
        for arch in ARCHS:
            for seed in SEEDS:
                t0 = time.time()
                net, tr, va, base = train_one(X, Y, G, arch, seed, epochs, dev)
                name = f"brain_t{tau}_a{'x'.join(map(str, arch))}_s{seed}.json"
                json.dump({"mu": np.round(net["mu"], 5).tolist(), "sd": np.round(net["sd"], 5).tolist(),
                           "W": [np.round(w, 5).tolist() for w in net["W"]], "b": [np.round(x, 5).tolist() for x in net["b"]],
                           "tau": tau, "arch": list(arch), "seed": seed, "val_rmse": va}, open(os.path.join(out, name), "w"))
                rows.append((tau, arch, seed, tr, va, base, name))
                print(f"  {name:38s} train rmse {tr:.3f} val {va:.3f} (predict-the-mean {base:.3f}) {time.time()-t0:.0f}s", flush=True)
    print(f"{len(rows)} models in {time.time()-t00:.0f}s on {dev}")
    if dev.type == "cuda":
        print("peak GPU memory %.0f MB" % (torch.cuda.max_memory_allocated() / 1e6))
