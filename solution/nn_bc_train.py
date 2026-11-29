"""nn_bc_train.py <out.json> <data1.npz> [data2.npz ...] [--epochs E] [--hidden H] [--val_from SEED] [--init net.json]
Behaviour cloning: 2 x H tanh MLP classifier of the teacher's cue on rows no hard rule forced.
Stints with seed >= val_from (and < 6100000) are held out for accuracy.  Training runs on the GPU
(torch, training only); the exported JSON is read by the numpy forward pass in nn_core.py."""
import sys, json, time
import numpy as np
import torch
import torch.nn as nn

args = sys.argv[1:]
opt = {"--epochs": "12", "--hidden": "64", "--val_from": "6001900", "--init": "", "--lr": "2e-3", "--wd": "0"}
files = []
out = args[0]
i = 1
while i < len(args):
    if args[i] in opt:
        opt[args[i]] = args[i + 1]
        i += 2
    else:
        files.append(args[i])
        i += 1
E = int(opt["--epochs"]); H = int(opt["--hidden"]); VAL = int(opt["--val_from"])
X, Y, S = [], [], []
for fn in files:
    d = np.load(fn)
    keep = d["f"] == 0
    X.append(d["x"][keep]); Y.append(d["y"][keep]); S.append(d["s"][keep])
    print(fn, "rows", len(d["y"]), "unforced", int(keep.sum()), flush=True)
X = np.concatenate(X).astype(np.float32); Y = np.concatenate(Y).astype(np.float32); S = np.concatenate(S)
va = (S >= VAL) & (S < 6100000)
tr = ~va
mu = X[tr].mean(0)
sd = X[tr].std(0)
sd = np.where(sd < 1e-3, 1.0, sd)
if opt["--init"]:
    ini = json.load(open(opt["--init"]))
    mu = np.asarray(ini["mu"], np.float32); sd = np.asarray(ini["sd"], np.float32)
dev = "cuda" if torch.cuda.is_available() else "cpu"


def prep(a):
    return torch.tensor(np.clip((a - mu) / sd, -6, 6), dtype=torch.float32, device=dev)


Xt, Yt = prep(X[tr]), torch.tensor(Y[tr], device=dev)
Xv, Yv = prep(X[va]), torch.tensor(Y[va], device=dev)
nf = X.shape[1]
net = nn.Sequential(nn.Linear(nf, H), nn.Tanh(), nn.Linear(H, H), nn.Tanh(), nn.Linear(H, 1)).to(dev)
if opt["--init"]:
    with torch.no_grad():
        for k, li in enumerate([0, 2, 4]):
            net[li].weight.copy_(torch.tensor(ini["W"][k])); net[li].bias.copy_(torch.tensor(ini["b"][k]))
opt_ = torch.optim.Adam(net.parameters(), lr=float(opt["--lr"]), weight_decay=float(opt["--wd"]))
B = 8192
steps = E * (len(Yt) // B + 1)
sched = torch.optim.lr_scheduler.OneCycleLR(opt_, max_lr=float(opt["--lr"]), total_steps=steps)
lossf = nn.BCEWithLogitsLoss()
print("train rows %d  val rows %d  cue rate %.3f  features %d  device %s" % (len(Yt), len(Yv), Y.mean(), nf, dev), flush=True)
t0 = time.time()
curve = []


def evaluate(Xa, Ya):
    with torch.no_grad():
        z = torch.cat([net(Xa[k:k + 65536]).squeeze(1) for k in range(0, len(Xa), 65536)])
        l = lossf(z, Ya).item()
        acc = ((z > 0).float() == Ya).float().mean().item()
    return l, acc, z


for ep in range(E):
    perm = torch.randperm(len(Yt), device=dev)
    net.train()
    tl = 0.0
    for k in range(0, len(Yt), B):
        idx = perm[k:k + B]
        z = net(Xt[idx]).squeeze(1)
        loss = lossf(z, Yt[idx])
        opt_.zero_grad(); loss.backward(); opt_.step(); sched.step()
        tl += loss.item() * len(idx)
    net.eval()
    vl, vacc, _ = evaluate(Xv, Yv)
    _, tacc, _ = evaluate(Xt[:2000000], Yt[:2000000])
    curve.append((ep + 1, tl / len(Yt), tacc, vl, vacc))
    print("epoch %2d  train loss %.5f acc %.5f | val loss %.5f acc %.5f  %.0fs" % (ep + 1, tl / len(Yt), tacc, vl, vacc, time.time() - t0), flush=True)

# per-mode accuracy on validation rows
_, _, zv = evaluate(Xv, Yv)
pv = (zv > 0).cpu().numpy().astype(np.float32)
yv = Y[va]; xv = X[va]
from nn_core import FEATURES  # noqa: E402
fi = {n: k for k, n in enumerate(FEATURES)}
groups = {"row mode": xv[:, fi["row_ok"]] > 0.5, "pulse mode": xv[:, fi["pulse_mode"]] > 0.5}
groups["other"] = ~(groups["row mode"] | groups["pulse mode"])
groups["approach rows"] = xv[:, fi["in_approach"]] > 0.5
prev = xv[:, fi["prev_cue"]]
groups["label changes vs prev cue"] = np.abs(yv - prev) > 0.5
stats = {"curve": curve, "val_acc": float((pv == yv).mean()), "groups": {}}
for g, m in groups.items():
    if m.sum():
        tp = ((pv == 1) & (yv == 1) & m).sum(); fp = ((pv == 1) & (yv == 0) & m).sum(); fn = ((pv == 0) & (yv == 1) & m).sum()
        stats["groups"][g] = dict(n=int(m.sum()), acc=float((pv[m] == yv[m]).mean()), cue_rate=float(yv[m].mean()),
                                  fp=int(fp), fn=int(fn), tp=int(tp))
        print("  %-28s n %8d  acc %.5f  cue rate %.3f  fp %d fn %d" % (g, m.sum(), (pv[m] == yv[m]).mean(), yv[m].mean(), fp, fn))
W = [net[li].weight.detach().cpu().numpy().tolist() for li in (0, 2, 4)]
b = [net[li].bias.detach().cpu().numpy().tolist() for li in (0, 2, 4)]
json.dump({"mu": mu.tolist(), "sd": sd.tolist(), "W": W, "b": b, "thr": 0.0, "features": FEATURES, "stats": stats},
          open(out, "w"))
print("saved", out)
