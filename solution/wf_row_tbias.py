"""wf_row_tbias.py <n> <seed0> <kind> [cfg json]: in row mode, the response table's seconds/percent at the price
actually used on a lap against what that lap really cost/saved (policy's own shadow bookkeeping, which matches the
simulator).  Laps with derate ticks are reported separately."""
import sys, json, math, numpy as np
from multiprocessing import Pool
import fastsim as fs, gen, harness as h
_T = None

def at(m, tabv, p):
    P = m.ROW_PRICES; n = len(P)
    if p <= P[0]: return tabv[0]
    for j in range(n - 1):
        if p <= P[j + 1]:
            w = math.log(p / P[j]) / math.log(P[j + 1] / P[j]); return tabv[j] + w * (tabv[j + 1] - tabv[j])
    return tabv[-1]

def work(a):
    global _T
    seed, kind, cfg = a
    if _T is None: _T = fs.load_track()
    sc = gen.random_scenario(np.random.default_rng(seed), _T, kind=kind, idx=seed)
    cfg = dict(cfg); path = cfg.pop("path", None)
    m = h.fresh(path=path, **cfg); P = m._POLICY
    st = {"lap": None}
    rows = []
    def stepf(tel, trk):
        lap0 = P.lap
        if lap0 is not None and tel["lap"] != lap0:
            # lap ends: P.sh_s / sh_t hold this lap's table (computed with this lap's decisions)
            s0 = st.get("s"); 
            if s0 is not None and P.row_mode and P.row_energy and st["row"]:
                pu = st["price"]
                S = list(P.sh_s); Tt = list(P.sh_t)
                sc_ = 22.0 / P.total_laps
                rows.append((seed, P.lap, pu, at(m, S, pu), at(m, Tt, pu), (P.saved_kwh - s0) / 5.04 * 100 * sc_, (P.dt_lost - st["dt"]) * sc_,
                             P.n_derate - st["der"], P.total_laps - P.lap))
        out = m.step(tel, trk)
        if P.lap != lap0:
            st.update(s=P.saved_kwh, dt=P.dt_lost, der=P.n_derate, price=P.row_price, row=P.row_mode and P.row_energy)
        return out
    fs.run(sc, _T, step_fn=stepf)
    return rows

if __name__ == "__main__":
    n = int(sys.argv[1]); s0 = int(sys.argv[2]); kind = sys.argv[3]; cfg = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
    with Pool(8) as pool:
        R = pool.map(work, [(s, kind, cfg) for s in range(s0, s0 + n)])
    A = np.array([r for rr in R for r in rr])
    print("laps", len(A))
    for lab, msk in (("no derate", A[:, 7] == 0), ("derate", A[:, 7] > 0)):
        B = A[msk]
        print("%-10s n %4d | tab S %.3f real S %.3f (ratio %.3f) | tab T %.3f real T %.3f (diff %+.3f)" % (
            lab, len(B), B[:, 3].mean(), B[:, 5].mean(), B[:, 5].sum() / B[:, 3].sum(), B[:, 4].mean(), B[:, 6].mean(), (B[:, 6] - B[:, 4]).mean()))
        for lo, hi in ((0, 1.6), (1.6, 2.4), (2.4, 3.5), (3.5, 8), (8, 100)):
            mm = (B[:, 2] >= lo) & (B[:, 2] < hi)
            if mm.sum() < 3: continue
            print("    price %4.1f-%4.1f n %4d tab T %.3f real T %.3f | tab S %.3f real S %.3f" % (lo, hi, mm.sum(), B[mm, 4].mean(), B[mm, 6].mean(), B[mm, 3].mean(), B[mm, 5].mean()))
