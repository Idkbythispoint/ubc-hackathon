"""Chatter-free teacher: one cue pulse per chatter segment (3 per lap).
Per-zone tables are additive, so score for any (zone triple, k triple) is computed exactly from tables."""
import numpy as np, itertools, pickle
import fastsim as fs
from simnb import NB
from teacher import zone_starts, zone_onsets, make_cues

K = 30
SEG = [[3, 4, 5, 6, 7, 8], [9, 10, 11, 12, 13, 14], [0, 1, 2]]

def tables(nb, zo, nz):
    G = np.zeros((nz, K + 1)); T = np.zeros((nz, K + 1)); TP = np.zeros((nz, K + 1)); FP = np.zeros((nz, K + 1))
    for z in range(nz):
        for k in range(1, K + 1):
            ks = [0] * nz; ks[z] = k
            st = nb.stats(make_cues(nb, zo, ks))
            G[z, k] = st["norm_final_soc"] - nb.base["norm_final_soc"]
            T[z, k] = st["norm_time_s"] - nb.base["norm_time_s"]
            TP[z, k] = st["tp"]; FP[z, k] = st["fp"]
    return G, T, TP, FP

def best_for_triple(nb, tabs, tri, need_gain=0.0):
    G, T, TP, FP = tabs
    W = nb.base["fn"]                      # total window rows
    b = nb.base["norm_final_soc"]
    a, c, d = tri
    g = G[a][:, None, None] + G[c][None, :, None] + G[d][None, None, :]
    t = T[a][:, None, None] + T[c][None, :, None] + T[d][None, None, :]
    tp = TP[a][:, None, None] + TP[c][None, :, None] + TP[d][None, None, :]
    fp = FP[a][:, None, None] + FP[c][None, :, None] + FP[d][None, None, :]
    pace = 45 * np.clip(1 - np.maximum(0, t - 3) / 30, 0, 1)
    m = b + g
    en = np.minimum(25, np.where(b >= 25, np.maximum(g, m), np.maximum(g, 0)))
    f1 = 7 * 2 * tp / np.maximum(1, 2 * tp + fp + (W - tp))
    tot = pace + en + 8 + f1
    tot = np.where(g >= need_gain, tot, -1)
    i = np.unravel_index(tot.argmax(), tot.shape)
    return tot[i], i, g[i], t[i], f1[i]

if __name__ == "__main__":
    track = fs.load_track(); zs = zone_starts(track); nz = len(zs)
    allt = {}
    for (name, f, ir, wt) in fs.PUBLIC:
        nb = NB(fs.load_scenario(f, name=name, ir_scale=ir), track); zo = zone_onsets(nb, zs)
        tabs = tables(nb, zo, nz); allt[name] = (nb, zo, tabs, wt)
    pickle.dump({n: v[2] for n, v in allt.items()}, open("zone_tables.pkl", "wb"))
    # gate needs: minimum gain to pass gates, found by sim on scaled plans (approx: use known needs)
    res = {}
    for tri in itertools.product(*SEG):
        tot = 0; row = []
        for name, (nb, zo, tabs, wt) in allt.items():
            s, ks, g, t, f1 = best_for_triple(nb, tabs, tri)
            # verify gates with real sim; if failing, raise need_gain until pass
            need = 0.0
            for _ in range(40):
                ksf = [0] * nz
                for z, k in zip(tri, ks): ksf[z] = int(k)
                r = nb.score(make_cues(nb, zo, ksf))
                if not r["fails"]: break
                need = g + 0.5
                s, ks, g, t, f1 = best_for_triple(nb, tabs, tri, need)
                if s < 0: r = {"total": 0.0, "fails": ["x"], "min_v": 0}; break
            row.append((name, r["total"], tuple(int(x) for x in ks), g, t, f1, r["min_v"]))
            tot += r["total"] * wt
        res[tri] = (tot / 5.5, row)
    top = sorted(res.items(), key=lambda kv: -kv[1][0])[:8]
    for tri, (s, row) in top:
        print("triple zones", tri, "at m", [int(zs[z]) for z in tri], "weighted %.2f" % s)
        for name, tt, ks, g, t, f1, mv in row:
            print(f"    {name:18s} tot {tt:6.2f} ks {ks} gain {g:5.2f} dt {t:5.2f} f1 {f1:.2f} minV {mv:.0f}")
    # per-dataset best triple
    for name in allt:
        b = max(res.items(), key=lambda kv: [r[1] for r in kv[1][1] if r[0] == name][0])
        print(name, "best own triple", b[0], [r for r in b[1][1] if r[0] == name][0][1:])
