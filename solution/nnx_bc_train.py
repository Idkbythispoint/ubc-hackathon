"""nnx_bc_train.py <out.json> <data1.npz> [data2.npz ...] [--epochs E] [--hidden H] [--val_from SEED] [--val_to SEED]
                 [--init net.json] [--lr LR] [--w0 W0]
Behaviour cloning for the neural M2 / M3 / M4: 2 x H tanh MLP classifier of the teacher's desired cue (nnx_core.py
FEATURES).  Loss weight 1 on rows where the desired cue can change the output (record weight w = 1), W0 (default 0.05)
on rows a hard rule decides anyway.  Stints with val_from <= seed < val_to are held out for accuracy.  Training on
the GPU (torch, training only); the exported JSON is read by the numpy forward pass in nnx_core.py."""
import sys, json, time
import numpy as np
import torch
import torch.nn as nn

args = sys.argv[1:]
opt = {"--epochs": "14", "--hidden": "48", "--val_from": "7050400", "--val_to": "7060000", "--init": "", "--lr": "2e-3",
       "--wd": "0", "--w0": "0.05"}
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
E = int(opt["--epochs"]); H = int(opt["--hidden"]); V0 = int(opt["--val_from"]); V1 = int(opt["--val_to"]); W0 = float(opt["--w0"])
X, Y, Wt, S = [], [], [], []
for fn in files:
    d = np.load(fn)
    X.append(d["x"]); Y.append(d["y"]); Wt.append(d["w"]); S.append(d["s"])
    print(fn, "rows", len(d["y"]), "w=1", int((d["w"] == 1).sum()), flush=True)
X = [x if x.shape[1] == 50 else np.concatenate([x, x[:, 10:11] - x[:, 14:15], x[:, 11:12] - x[:, 15:16]], 1) for x in X]
X = np.concatenate(X).astype(np.float32); Y = np.concatenate(Y).astype(np.float32)
Wt = np.concatenate(Wt).astype(np.float32); S = np.concatenate(S)
va = (S >= V0) & (S < V1)
tr = ~va
mu = X[tr].mean(0)
sd = X[tr].std(0)
sd = np.where(sd < 1e-3, 1.0, sd)
ini = None
if opt["--init"]:
    ini = json.load(open(opt["--init"]))
    mu = np.asarray(ini["mu"], np.float32); sd = np.asarray(ini["sd"], np.float32)
dev = "cuda" if torch.cuda.is_available() else "cpu"


def prep(a):
    return torch.tensor(np.clip((a - mu) / sd, -6, 6), dtype=torch.float32, device=dev)


lw = np.where(Wt == 1, 1.0, W0).astype(np.float32)
Xt, Yt, Lt = prep(X[tr]), torch.tensor(Y[tr], device=dev), torch.tensor(lw[tr], device=dev)
Xv, Yv = prep(X[va]), torch.tensor(Y[va], device=dev)
mv = Wt[va] == 1
nf = X.shape[1]
net = nn.Sequential(nn.Linear(nf, H), nn.Tanh(), nn.Linear(H, H), nn.Tanh(), nn.Linear(H, 1)).to(dev)
if ini is not None:
    with torch.no_grad():
        for k, li in enumerate([0, 2, 4]):
            net[li].weight.copy_(torch.tensor(ini["W"][k])); net[li].bias.copy_(torch.tensor(ini["b"][k]))
opt_ = torch.optim.Adam(net.parameters(), lr=float(opt["--lr"]), weight_decay=float(opt["--wd"]))
B = 8192
steps = E * (len(Yt) // B + 1)
sched = torch.optim.lr_scheduler.OneCycleLR(opt_, max_lr=float(opt["--lr"]), total_steps=steps)
lossf = nn.BCEWithLogitsLoss(reduction="none")
print("train rows %d (w=1 %d)  val rows %d (w=1 %d)  cue rate %.3f  features %d  device %s" % (
    len(Yt), int((Wt[tr] == 1).sum()), len(Yv), int(mv.sum()), Y.mean(), nf, dev), flush=True)
t0 = time.time()
curve = []


def logits(Xa):
    with torch.no_grad():
        return torch.cat([net(Xa[k:k + 65536]).squeeze(1) for k in range(0, len(Xa), 65536)])


for ep in range(E):
    perm = torch.randperm(len(Yt), device=dev)
    net.train()
    tl = 0.0
    for k in range(0, len(Yt), B):
        idx = perm[k:k + B]
        z = net(Xt[idx]).squeeze(1)
        loss = (lossf(z, Yt[idx]) * Lt[idx]).sum() / Lt[idx].sum()
        opt_.zero_grad(); loss.backward(); opt_.step(); sched.step()
        tl += loss.item() * len(idx)
    net.eval()
    zv = logits(Xv).cpu().numpy()
    pv = (zv > 0).astype(np.float32)
    yv = Y[va]
    vacc = float((pv[mv] == yv[mv]).mean())
    vacc_all = float((pv == yv).mean())
    curve.append((ep + 1, tl / len(Yt), vacc, vacc_all))
    print("epoch %2d  train loss %.5f | val acc (w=1 rows) %.5f  all rows %.5f  %.0fs" % (ep + 1, tl / len(Yt), vacc, vacc_all,
                                                                                         time.time() - t0), flush=True)

zv = logits(Xv).cpu().numpy()
pv = (zv > 0).astype(np.float32)
yv = Y[va]; xv = X[va]
from nnx_core import FEATURES  # noqa: E402
fi = {n: k for k, n in enumerate(FEATURES)}
op = xv[:, fi["out_prev"]] > 0.5
groups = {"w=1 rows": mv, "w=1, light on (end decisions)": mv & op, "w=1, light off (start decisions)": mv & ~op,
          "w=1, label != light": mv & (np.abs(yv - xv[:, fi["out_prev"]]) > 0.5), "lap 1": mv & (xv[:, fi["lap1"]] > 0.5)}
stats = {"curve": curve, "val_acc_w1": float((pv[mv] == yv[mv]).mean()), "groups": {}, "n_train": int(len(Yt)),
         "n_train_w1": int((Wt[tr] == 1).sum()), "n_val": int(len(yv)), "n_val_w1": int(mv.sum()),
         "n_train_stints": int(len(np.unique(S[tr]))), "n_val_stints": int(len(np.unique(S[va])))}
for g, m in groups.items():
    if m.sum():
        tp = int(((pv == 1) & (yv == 1) & m).sum()); fp = int(((pv == 1) & (yv == 0) & m).sum()); fn = int(((pv == 0) & (yv == 1) & m).sum())
        stats["groups"][g] = dict(n=int(m.sum()), acc=float((pv[m] == yv[m]).mean()), cue_rate=float(yv[m].mean()), fp=fp, fn=fn, tp=tp)
        print("  %-34s n %8d  acc %.5f  cue rate %.3f  fp %d fn %d" % (g, m.sum(), (pv[m] == yv[m]).mean(), yv[m].mean(), fp, fn))
W = [net[li].weight.detach().cpu().numpy().tolist() for li in (0, 2, 4)]
b = [net[li].bias.detach().cpu().numpy().tolist() for li in (0, 2, 4)]
json.dump({"mu": mu.tolist(), "sd": sd.tolist(), "W": W, "b": b, "thr": 0.0, "features": FEATURES, "stats": stats},
          open(out, "w"))
print("saved", out)
