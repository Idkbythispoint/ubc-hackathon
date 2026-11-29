"""nnx_core.py - NEURAL core for the human-facing models M2 / M3 / M4 (research; NOT the submission).

A copy of human_aware.py (which is driver_mode_v2.py plus the human-aware layer) with ONE change in
Policy.step: the per-row "desired cue" of the planner / replay (or the lap-1 latch) is made by a small tanh
MLP (numpy forward pass, weights in NET) that reads features the teacher computes at that point (row value
terms, price, plan geometry of the matched lap, output-run state, block budget, learned driver delays,
observed applied action, track position; see FEATURES).  The teacher's own replay decision is NOT an input.
Hard rules kept on top of the network, unchanged: the block state machine (min_on / min_off / maxb, so the
anti-flicker rule is structural), the follow of cand_v10's protective cues (limp, derate), the voltage
shield and keep_v, the last-lap end rule.  With NET = None the file behaves exactly like human_aware.py
with the CONFIG overrides in CFG (nnx_export.py writes both).  Model choice is by CONFIG:
  M3  obs "cue", lead 0                      (teacher = driver_mode_v2.py)
  M4  obs "energy" (official keys only)      (teacher = human_aware.py)
  M4 pedal  obs "pedal" (reads driver_lift; falls back to the no-pedal path when the key is absent)
  M2  loose block rules (see the export header)
The original description of the teacher follows.

driver_mode_v2.py - standalone "driver mode" strategy (research; NOT the submission).

A cue a human can follow: at most `maxb` (12) cue blocks per lap, every block and every gap at least
`min_on` / `min_off` (6) rows.  6 rows are >= 0.545 s on the scorer's clock (its time per row is
0.1 s / speed ratio, and the ratio is capped at 1.10), so the 0.5 s rule holds by construction.

Merged from three research prototypes:
  dm_edges.py  block-budget planner: each finished lap is planned from its own row values with a minimum
               block / gap length (pmin) and at most nmax blocks (extra cost per block by bisection);
               online replay by lap distance (slack / drop), lap matching on the last mwin rows.
  dm_price.py  causal per-lap time price: response table of the last `tab` laps over a price grid, fitted
               time model Tp = aT*Tv + aS*Sv + bias, fuel horizon, energy / time targets.
  dm_gen.py    safety: pass through cand_v10's protective cues (follow), write the applied coast flag back
               into cand_v10 (writeback = dm_price's fix 1), own voltage-derate check on the played cue (shield).
Added here:
  * a fast planner (run-length DP, vectorised over the price grid; same plans as dm_edges.viterbi_min +
    bisection, checked by merge_check_planner.py / merge_check_c.py);
  * protection kept inside the driver rules where it can be: rows where the derate prediction came within
    plan_v volts last lap are planned inside a block, and a block is not ended while it is within keep_v;
  * laps where energy does not count (cand_v10 lam_e 0): the plan pays the scorer's switch cost (c0 x the
    price of one chatter event, while the chatter score is alive), a heavier lift-window weight fw0 and a
    lower price floor p_lo0; the lap-1 latch starts a block only where the approach has no switch yet;
  * price smoothing is not applied across an energy on/off switch.
cand_v10.py (same folder) runs underneath for its per-row values (save, loss) and its protection.

All cue sources (planner, lap-1 latch, protection) go through ONE block state machine:
  * a block, once on, stays on >= min_on rows (extending a cue is always safe for the gates);
  * a new block needs >= min_off rows of gap and fewer than maxb blocks started in this lap;
  * only a protective cue may break the last rule (short gap / 13th block); such cases are counted
    in Policy.viol (they are needed for a gate by construction of the protective cue).
Causal: every decision uses the current and earlier packets only.  test.py loads this file fresh for every
stint; a harness that imports it once is handled by the clock-backwards reset (as team_submission.py).
"""
import os
import math
import importlib.util

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PR = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.35, 1.5, 1.65, 1.8, 1.95, 2.1, 2.25, 2.4, 2.55, 2.7, 2.85, 3.0, 3.15, 3.3, 3.5, 3.7,
      3.9, 4.2, 4.5, 5.0, 5.5, 6.5, 8.0, 10.0, 14.0, 20.0, 30.0)
LOG_PR = np.log(np.array(PR))
NEG = -1e18

CONFIG = {
    # --- planner (dm_edges recommended, 6-row version)
    "nmax": 12, "pmin": 6, "min_on": 6, "min_off": 6, "maxb": 12, "match": 6, "mwin": 150, "slack": 10.0, "drop": 9.9,
    "fw": 1.0,
    # --- price (dm_price best setting, ctl "lap")
    "ctl": "lap", "p": 3.0, "p1": 6.0, "lap1": "latch", "drop1": 0.06, "aT": 1.04, "aS": 0.21, "p_done": 5.0,
    "p_lo": 2.4, "p_hi": 6.5, "fuel": 1, "nk": 8, "post": 2, "tab": 3, "smooth": 1.1, "kt_w": 0.5, "dt": 2.8,
    "pfloor": 3.2, "front": 0.8, "target": 25.5, "lam": 1,
    # --- safety (dm_gen "ws")
    "follow": ["limp", "derate"], "writeback": 1, "shield": 4.0, "shield_hold": 5,
    # --- keeping protection inside the driver rules
    "keep_v": 3.0,   # volts above the shield level: a block is not ended while the derate prediction is this close
    "plan_v": 10.0,   # volts above the shield level: rows that close last lap are planned inside a block (counted in nmax)
    "dres": 0,        # blocks per lap kept free for protective cues on laps planned from a lap with such rows
    # --- laps where energy does not count (cand_v10 lam_e 0): plan with the scorer's switch cost
    "p_lo0": 0.6,    # lowest price on laps where energy does not count (None = p_lo)
    "fw0": 3.0,       # lift-window weight on those laps
    "lap1_app": 1,    # 1 = the lap-1 latch starts a block only where the approach has no switch yet
    "dt0": None,      # time target (s) on those laps (None = dt)
    "c0": 2.0,        # multiple of 8 / chatter budget (the price of one chatter event) used as switch cost c; 0 = off
    "end_rows": 8,    # last lap: no non-protective block starts unless this many rows (at current speed) remain before the
                      # line (lap length = longest lap distance seen on earlier laps); 0 = off
    # --- human-aware layer (human_aware.py only)
    "obs": "energy",  # how the policy learns what the driver actually did on a row:
                      #   "energy" = from the cumulative energy counter (official telemetry keys only),
                      #   "pedal"  = from the added telemetry key "driver_lift" (NOT in the official data),
                      #   "cue"    = assume the driver did what the light said (= driver_mode_v2)
    "lead": 1,        # 1 = start / end planned blocks early by the driver's learned reaction delays
    "lead_on0": 0.0, "lead_off0": 0.0,   # prior delays (s) before enough blocks are observed
    "lead_n": 9,      # delays: median of the last lead_n observed blocks
    "lead_min": 3,    # observations needed before the learned value replaces the prior
    "lead_cap": 1.2,  # longest lead (s)
    "e_thr": 0.00025, # kWh: rows expected to draw more than this are judged from the energy counter
    # --- protection against a late driver (all 0 = off; only act once a lift delay has been learned)
    "sh_lead": 0.0,   # shield / keep / plan_v use the derate prediction extrapolated sh_lead x (lift delay) rows ahead
                      # along its last one-row fall
    "sh_add": 0.0,    # volts per row of learned lift delay added to the shield / keep / plan_v margins
    "sh_floor": 0,    # 1 = the shifted prediction (sh_lead / sh_add) is not taken below the prediction at 75 kW
                      # (the power limit), so a healthy pack never triggers it
    "map_sh": 0,      # danger map: rows of the matched last lap whose derate prediction came within map_v volts of the
                      # shield level are cued (as protection) from (learned lift delay + map_sh) rows ahead; 0 = off
    "map_v": 4.0,
    "sh_pw": 0.0,     # kW per row of learned lift delay: the shield / keep / plan_v also use the prediction at that much
                      # more power (capped at 75 kW), i.e. a driver who keeps pushing while he reacts; 0 = off
    "sh_arm": 0.0,    # sh_pw only on laps after a lap (or in a lap) whose derate prediction came within sh_arm volts of the
                      # shield level (0 = always armed)
    "sh_hard": 0.0,   # kW per row used instead of sh_pw while the 75 kW prediction (last row) is under 392 V (0 = off)
    "sh_where": "all",  # sh_pw acts on "all" voltage checks (shield, keep_v, plan_v) or on the "shield" only
    "sh_q": None,     # lift delay used by sh_lead / sh_add: None = the median (lead_rows), else this quantile of the
                      # last lead_n observed lift delays (e.g. 0.9 = a slow reaction), capped at lead_cap
    "don_guard": 0,   # 1 = a lift delay is recorded only if every row from the cue to the lift was observable
                      # (as the release delays already are); 0 = also when unobservable rows came between
    "pedal_fb": "energy",   # obs "pedal" without the key driver_lift in the first packet (official data): use this obs
    "recue": 0,       # rows past the learned lift delay after which a protective block the driver has visibly not
                      # followed (throttle still on) is re-cued: one row off, then a new block (0 = off)
}


CFG = {}   # <<CFG>>  (export writes the model's CONFIG overrides here)
CONFIG.update(CFG)

# ----------------------------------------------------------------------------- neural decision layer
FEATURES = [
    "val", "save", "loss", "fv", "acts", "log_p", "lam", "lap1", "has_blk", "in_blk", "da", "db", "blen",
    "d_prev_end", "lon_m", "loff_m", "kon", "koff", "out_prev", "run", "run_ge_on", "run_ge_off", "nbl_frac",
    "can", "cap_ok", "ocum", "odraw", "dnb", "win", "braking", "throttle", "speed", "sin_d", "cos_d",
    "lap_frac", "app_prev", "sw", "dng", "vmargin", "soc", "booked_G", "booked_T", "chat_used", "far",
    "prot0", "end_zone", "n_don", "cue_mismatch",
    "da_lead", "db_lead",    # da - lon_m, db - loff_m: distance to the planned block start / end net of the learned lead
]
NET = None   # <<NET>>  (export writes the weights here)


class NetDecider:
    """y = w3 . tanh(W2 tanh(W1 x' + b1) + b2) + b3, x' = clip((x - mu) / sd, -6, 6); desired cue if y > thr."""

    def __init__(self, net):
        self.mu = np.asarray(net["mu"], float)
        self.isd = 1.0 / np.asarray(net["sd"], float)
        self.W = [np.asarray(w, float) for w in net["W"]]
        self.b = [np.asarray(b, float) for b in net["b"]]
        self.thr = float(net.get("thr", 0.0))

    def logit(self, feat):
        x = (np.asarray(feat, float) - self.mu) * self.isd
        np.clip(x, -6.0, 6.0, out=x)
        W, b = self.W, self.b
        for k in range(len(W) - 1):
            x = np.tanh(W[k] @ x + b[k])
        return float((W[-1] @ x)[0] + b[-1][0])

    def __call__(self, feat):
        return 1 if self.logit(feat) > self.thr else 0


_DECIDER = None   # set below once NET is known
_REC = [None]     # research: a dict {"x": [], "y": [], "w": []} records (features, teacher label, weight)


def _load_cand(tag):
    sp = importlib.util.spec_from_file_location("dmv2_cand_%s" % tag, os.path.join(HERE, "cand_v10.py"))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


# ----------------------------------------------------------------------------- planner
def _forward(V, lam, m):
    """Run-length DP (switch cost 0, every block and gap >= m rows except at the ends of the lap, cost lam per
    block started), vectorised over the rows of V (one row = one price).  Same model as dm_edges.viterbi_min
    with c = 0.  F[t] = best value with the cue on at t in a run of >= m rows, G[t] = same for off."""
    P, n = V.shape
    S = np.zeros((P, n + 1))
    np.cumsum(V, axis=1, out=S[:, 1:])
    lam = np.broadcast_to(np.asarray(lam, dtype=float), (P,))
    F = np.full((n, P), NEG); G = np.full((n, P), NEG)
    NF = np.zeros((n, P), dtype=np.int32); NG = np.zeros((n, P), dtype=np.int32)
    chF = np.zeros((n, P), dtype=bool); chG = np.zeros((n, P), dtype=bool)
    zero = np.zeros(P); zi = np.zeros(P, dtype=np.int32); negv = np.full(P, NEG)
    VT = V.T
    for t in range(n):
        j = t - m
        if j >= 0:
            gs, ngs, fs_, nfs = G[j], NG[j], F[j], NF[j]
        elif j == -1:
            gs, ngs, fs_, nfs = zero, zi, negv, zi
        else:
            gs, ngs, fs_, nfs = negv, zi, negv, zi
        if t >= 1:
            fp, nfp, gp, ngp = F[t - 1], NF[t - 1], G[t - 1], NG[t - 1]
        else:
            fp, nfp, gp, ngp = negv, zi, zero, zi
        if j >= -1:
            sw = gs - lam + (S[:, t] - S[:, t - m + 1])
        else:
            sw = negv
        c1 = sw >= fp
        F[t] = VT[t] + np.where(c1, sw, fp)
        NF[t] = np.where(c1, ngs + 1, nfp)
        chF[t] = c1
        c2 = fs_ >= gp
        G[t] = np.where(c2, fs_, gp)
        NG[t] = np.where(c2, nfs, ngp)
        chG[t] = c2
    # end states: B_0..B_{m-1}, A_0..A_{m-1}
    cand = []; cnt = []
    for r in range(m - 1):
        x = n - 2 - r
        cand.append(F[x] if x >= 0 else negv); cnt.append(NF[x] if x >= 0 else zi)
    cand.append(G[n - 1]); cnt.append(NG[n - 1])
    for r in range(m - 1):
        x = n - 2 - r
        g = G[x] if x >= 0 else (zero if x == -1 else negv)
        ng = NG[x] if x >= 0 else zi
        cand.append(g - lam + (S[:, n] - S[:, n - 1 - r])); cnt.append(ng + 1)
    cand.append(F[n - 1]); cnt.append(NF[n - 1])
    C = np.array(cand); K = np.array(cnt)
    end = np.argmax(C, axis=0)
    idx = np.arange(P)
    return dict(F=F, G=G, chF=chF, chG=chG, end=end, val=C[end, idx], nb=K[end, idx], n=n, m=m)


def _backtrack(fw, p):
    n, m = fw["n"], fw["m"]; chF, chG = fw["chF"][:, p], fw["chG"][:, p]
    cue = np.zeros(n, dtype=np.int8)
    e = int(fw["end"][p])
    if e < m - 1:
        st, t = 0, n - 2 - e            # B_r: off run of e+1 rows at the end, before it a saturated on run
        st = 1
    elif e == m - 1:
        st, t = 0, n - 1
    elif e < 2 * m - 1:
        r = e - m
        cue[n - 1 - r:] = 1
        st, t = 0, n - 2 - r
    else:
        st, t = 1, n - 1
    while t >= 0:
        if st == 1:                       # on, saturated run
            if chF[t]:
                cue[t - m + 1:t + 1] = 1; st = 0; t -= m
            else:
                cue[t] = 1; t -= 1
        else:
            if chG[t]:
                st = 1; t -= m
            else:
                t -= 1
    return cue


def plan_multi(V, m, nmax):
    """Cues (P, n) for the value rows V (P, n): minimum run m, at most nmax blocks (bisection on the extra cost per
    block exactly as dm_edges: lo 0, hi 0.4, 9 steps, smallest feasible cost; 0.4 if none is feasible)."""
    V = np.atleast_2d(np.asarray(V, dtype=float))
    P = V.shape[0]
    fw = _forward(V, 0.0, m)
    lamf = np.zeros(P)
    need = fw["nb"] > nmax
    if need.any():
        sub = np.flatnonzero(need); Vs = V[sub]
        lo = np.zeros(len(sub)); hi = np.full(len(sub), 0.4); best = np.full(len(sub), np.nan)
        for _ in range(9):
            mid = 0.5 * (lo + hi)
            f2 = _forward(Vs, mid, m)
            ok = f2["nb"] <= nmax
            hi = np.where(ok, mid, hi); lo = np.where(ok, lo, mid)
            best = np.where(ok, mid, best)
        lamf[sub] = np.where(np.isnan(best), 0.4, best)
        fw = _forward(V, lamf, m)
    return np.array([_backtrack(fw, p) for p in range(P)])


def _forward_c(V, lam, m, c, far, k0=0):
    """dm_edges.viterbi_min with switch cost c > 0 (the scorer's chatter model: 2 free switches per approach,
    a switch on a far row (> 90 m from the brake) is free and resets the count), vectorised over prices.
    k0: switch count the lap starts with (2 = the lap starts inside an approach that the previous lap's end
    already used; conservative seam rule).  Returns values, block counts and back-pointers."""
    P, n = V.shape
    assert m >= 2
    lam = np.broadcast_to(np.asarray(lam, dtype=float), (P,))
    NS = 6 * m
    base = np.arange(NS).reshape(2, 3, m)
    A = np.full((P, 2, 3, m), NEG); A[:, 0, k0, m - 1] = 0.0
    cnt = np.zeros((P, NS), dtype=np.int32)
    bp = np.zeros((n, P, NS), dtype=np.int16)
    onsw = np.zeros((2, 3, m), dtype=np.int32); onsw[1, :, 0] = 1; onsw = onsw.reshape(-1)
    pidx = np.arange(P)[:, None]
    for t in range(n):
        vt = V[:, t]
        sv = np.full((P, 2, 3, m), NEG); ss = np.zeros((P, 2, 3, m), dtype=np.int64)
        sv[..., 1:] = A[..., :-1]; ss[..., 1:] = base[..., :-1]
        bt = A[..., m - 1] > sv[..., m - 1]
        sv[..., m - 1] = np.where(bt, A[..., m - 1], sv[..., m - 1]); ss[..., m - 1] = np.where(bt, base[..., m - 1], ss[..., m - 1])
        if far[t]:
            v0 = sv[:, :, 0].copy(); s0 = ss[:, :, 0].copy()
            for k in (1, 2):
                b2 = sv[:, :, k] > v0
                v0 = np.where(b2, sv[:, :, k], v0); s0 = np.where(b2, ss[:, :, k], s0)
            sv[:, :, 0] = v0; ss[:, :, 0] = s0; sv[:, :, 1:] = NEG
        for q in (0, 1):
            src = A[:, 1 - q, :, m - 1]                  # (P, 3)
            sb = base[1 - q, :, m - 1]
            if far[t]:
                v0 = src[:, 0].copy(); s0 = np.full(P, sb[0])
                for k in (1, 2):
                    b2 = src[:, k] > v0
                    v0 = np.where(b2, src[:, k], v0); s0 = np.where(b2, sb[k], s0)
                sv[:, q, 0, 0] = v0; ss[:, q, 0, 0] = s0
            else:
                sv[:, q, 1, 0] = src[:, 0]; ss[:, q, 1, 0] = sb[0]
                b2 = (src[:, 2] - c) > src[:, 1]
                sv[:, q, 2, 0] = np.where(b2, src[:, 2] - c, src[:, 1]); ss[:, q, 2, 0] = np.where(b2, sb[2], sb[1])
        sv[:, 1, :, 0] -= lam[:, None]
        sv[:, 1] += vt[:, None, None]
        A = sv
        sf = ss.reshape(P, NS)
        cnt = np.take_along_axis(cnt, sf, axis=1) + onsw[None, :]
        bp[t] = sf
    Af = A.reshape(P, NS)
    end = np.argmax(Af, axis=1)
    return dict(bp=bp, end=end, nb=cnt[np.arange(P), end], val=Af[np.arange(P), end], n=n, m=m)


def _backtrack_c(fw, p):
    n, m = fw["n"], fw["m"]; bp = fw["bp"]
    cue = np.zeros(n, dtype=np.int8); s = int(fw["end"][p])
    for t in range(n - 1, -1, -1):
        cue[t] = 1 if s >= 3 * m else 0
        s = int(bp[t, p, s])
    return cue


def plan_multi_c(V, m, nmax, c, far, k0=0):
    """As plan_multi, with the scorer's switch cost c (state includes the approach's switch count)."""
    V = np.atleast_2d(np.asarray(V, dtype=float)); P = V.shape[0]
    fw = _forward_c(V, 0.0, m, c, far, k0)
    lamf = np.zeros(P); need = fw["nb"] > nmax
    if need.any():
        sub = np.flatnonzero(need); Vs = V[sub]
        lo = np.zeros(len(sub)); hi = np.full(len(sub), 0.4); best = np.full(len(sub), np.nan)
        for _ in range(9):
            mid = 0.5 * (lo + hi)
            f2 = _forward_c(Vs, mid, m, c, far, k0)
            ok = f2["nb"] <= nmax
            hi = np.where(ok, mid, hi); lo = np.where(ok, lo, mid); best = np.where(ok, mid, best)
        lamf[sub] = np.where(np.isnan(best), 0.4, best)
        fw = _forward_c(V, lamf, m, c, far, k0)
    return np.array([_backtrack_c(fw, p) for p in range(P)])


def blocks_of(d, cue):
    e = np.diff(np.concatenate([[0], cue, [0]])); on = np.flatnonzero(e == 1); of = np.flatnonzero(e == -1) - 1
    return [(float(d[a]), float(d[b])) for a, b in zip(on, of) if d[b] >= d[a]]


# ----------------------------------------------------------------------------- policy
_N = [0]


class Policy:
    def __init__(self, cfg=None):
        C = dict(CONFIG)
        if cfg:
            C.update(cfg)
        self.C = C
        _N[0] += 1
        m = _load_cand("%d_%d" % (os.getpid(), _N[0]))
        orig = m.Policy.__dict__["_rowval"]
        f = orig.__func__ if isinstance(orig, staticmethod) else orig
        last = [None]

        def wrap(*a, **k):
            r = f(*a, **k)
            last[0] = r
            return r
        m.Policy._rowval = staticmethod(wrap)
        m._POLICY = m.Policy()
        m._LAST_T[0] = None
        self.m = m; self.last = last
        self.follow = set(C["follow"])
        self.laps = None
        # planner / replay
        self.lap = None; self.rows = []; self.tr = []; self.mem = []; self.mbl = []; self.blocks = []; self.bi = 0
        self.on = False; self.cur = None; self.cum = 0.0; self.peak = 0.0; self.non = 0; self.err = []; self.errh = []
        self.d_off = -1e9; self.k = -1; self.lap_maxd = 0.0
        self.on1 = False; self.cum1 = 0.0; self.peak1 = 0.0
        # controller
        self.p = C["p"]; self.lam = 1.0; self.G0 = 0.0; self.T0 = 0.0; self.pred = None; self.kS = 1.0; self.kT = 0.0
        self.rS = []; self.rT = []; self.planned = False; self.log = []
        # block state machine on the final output
        self.out_prev = 0; self.run = 10 ** 6; self.nbl = 0; self.dhold = 0
        self.viol = {"short_gap": 0, "maxb": 0}
        self.viol_log = []                        # (lap, m, kind, source, rows since the last switch, blocks in lap, SoC, bus V)
        self.n = dict(rows=0, cue=0)              # rows with the cue on, by source (plan, lap1, limp, derate, shield, ext)
        self.tick = 0
        self.ev = 0; self.sw = 0; self.out_sc = 0      # chatter events as the scorer counts them (own copy)
        # human-aware layer
        self.h_prev = None          # (cum_energy, row was coastable, predicted applied) of the previous row
        self.h_on = None            # row index of the current block's start, waiting for the driver's lift
        self.h_off = None           # row index of the first row after a block, waiting for the release
        self.h_offok = True
        self.h_onok = True
        self.h_lifted = False
        self.don = []; self.doff = []; self.h_miss = 0; self.h_blocks = 0
        self.app_prev = 0           # applied action on the previous row (observed or predicted)
        self.cue_hist = []          # displayed cue per row (for the predicted applied action)
        # neural layer
        self.decide = _DECIDER
        self.rec = _REC[0]
        self.x_cum = 0.0; self.x_peak = 0.0      # sum / peak of the row values over the current output block
        self.n_net = 0; self.n_diff = 0          # rows the network decided; rows it disagreed with the teacher

        self.vp_prev = None         # derate prediction on the previous row (sh_lead)
        self.v75 = 0.0              # derate prediction at 75 kW on this row (sh_floor)
        self.v_pw = None            # derate prediction with sh_pw more power (sh_pw)
        self.dz_cur = []            # distances of this lap's rows close to the derate (map_sh)
        self.h_recue = False        # this row ends a missed protective block to re-cue it (recue)
        self.recue_next = False     # next row starts the re-cued block if the danger is still there

        self.vp_prev = None         # derate prediction on the previous row (sh_lead)
        self.v75 = 0.0              # derate prediction at 75 kW on this row (sh_floor)
        self.v_pw = None            # derate prediction with sh_pw more power (sh_pw)
        self.vmin_lap = 1e9; self.vmin_prev = 1e9   # lowest derate prediction this lap / last lap (sh_arm)
        self.dz_cur = []            # distances of this lap's rows close to the derate (map_sh)
        self.h_recue = False        # this row ends a missed protective block to re-cue it (recue)
        self.recue_next = False     # next row starts the re-cued block if the danger is still there

    # --- plans of a remembered lap at every grid price (cached per lam)
    def _cnow(self, lam):
        """switch cost for the plans: the price of one chatter event while the chatter score is still alive and
        energy does not count (lam 0); else 0."""
        bud = max(25.0, 8.0 * self.laps)
        if self.C["c0"] > 0.0 and lam < 0.5 and self.ev < bud:
            return float(self.C["c0"]) * 8.0 / bud
        return 0.0

    def _plan(self, V, L, c):
        if c > 0.0:
            return plan_multi_c(V, int(self.C["pmin"]), self._nmax(L), c, L["far"], 0 if L["far"][0] else 2)
        return plan_multi(V, int(self.C["pmin"]), self._nmax(L))

    def _lap_plans(self, L, lam):
        c = self._cnow(lam)
        key = (round(lam, 6), c)
        if L.get("lam_key") != key:
            fvl = self._fvw(L["fv"], lam)
            V = np.where(L["acts"][None, :], lam * L["save"][None, :] + fvl[None, :] - np.array(PR)[:, None] * L["loss"][None, :],
                         fvl[None, :])
            if L["dng"].any():
                V = np.where(L["dng"][None, :], 1.0, V)    # rows where the derate fired last time: inside a planned block
            cues = self._plan(V, L, c)
            act = cues.astype(bool) & L["acts"][None, :]
            L["Sv"] = (act * L["save"][None, :]).sum(axis=1); L["Tv"] = (act * L["loss"][None, :]).sum(axis=1)
            L["bl"] = {q: blocks_of(L["d"], cues[j]) for j, q in enumerate(PR)}
            L["lam_key"] = key
        return L

    def _fvw(self, fv, lam):
        """lift-window weight fw0 on laps where energy does not count"""
        if lam < 0.5 and self.C["fw0"] != 1.0:
            return np.where(fv > 0, fv * self.C["fw0"], fv)
        return fv

    def _nmax(self, L):
        return int(self.C["nmax"]) - (int(self.C["dres"]) if L["dng"].any() else 0)

    def _blocks_at(self, L, p, lam):
        self._lap_plans(L, lam)
        if p in L["bl"]:
            return L["bl"][p]
        kk = ("x", round(p, 6), self._cnow(lam))
        if kk not in L["bl"]:
            fvl = self._fvw(L["fv"], lam)
            V = np.where(L["acts"], lam * L["save"] + fvl - p * L["loss"], fvl)
            V = np.where(L["dng"], 1.0, V)
            L["bl"][kk] = blocks_of(L["d"], self._plan(V[None, :], L, self._cnow(lam))[0])
        return L["bl"][kk]

    def _booked(self):
        P = self.m._POLICY
        scale = self.m.TOTAL_LAPS_NOMINAL / float(self.laps); pack = self.m.PACK_KWH / scale
        return P.saved_kwh / pack * 100.0, P.dt_lost * scale

    def _lap_start(self, lap):
        C = self.C; m = self.m; P = m._POLICY
        if self.lap is not None and len(self.rows) > 300:
            R = self.rows
            L = dict(d=np.array([r[0] for r in R]), save=np.array([r[1] for r in R]), loss=np.array([r[2] for r in R]),
                     fv=np.array([r[3] for r in R]), acts=np.array([r[4] for r in R], dtype=bool),
                     dng=np.array([r[5] for r in R], dtype=bool), far=np.array([r[6] for r in R], dtype=bool))
            vr = np.array([r[7] for r in R])
            L["dz"] = np.sort(L["d"][vr < 392.0 + (C["shield"] if C["shield"] is not None else 4.0) + C["map_v"]])   # map_sh
            o = np.argsort(L["d"]); L["dd"] = L["d"][o]; L["tm"] = np.array(self.tr)[o]
            self.mem.append(L); self.mem = self.mem[-int(C["match"]):]
        G, T = self._booked()
        nk = int(C["nk"])
        if self.pred is not None:
            ps, pt = self.pred; dG = G - self.G0; dT = T - self.T0
            if ps > 0.05:
                self.rS.append(min(1.5, max(0.5, dG / ps)))
            self.rT.append(dT - pt)
            self.rS = self.rS[-nk:]; self.rT = self.rT[-nk:]
            if self.rS:
                self.kS = sum(self.rS) / len(self.rS)
            self.kT = C["kt_w"] * sum(self.rT) / len(self.rT)
        self.G0, self.T0 = G, T; self.pred = None
        lam = float(P.lam_e) if C["lam"] else 1.0
        p = C["p"]; info = {}
        laps = self.laps
        scale = m.TOTAL_LAPS_NOMINAL / float(laps); pack = m.PACK_KWH / scale
        h = P.lap_hist; fuel = None
        if h:
            e_pct = max(0.05, sum(x["e"] for x in h[-2:]) / len(h[-2:]) / pack * 100.0)
            fuel = (100.0 - P.e_base / pack * 100.0 - m.CONFIG["b_floor"]) / e_pct
            info["fuel"] = round(fuel, 1)
        target, dt_tgt, pfloor, p_done = C["target"], C["dt"], C["pfloor"], C["p_done"]
        if lam < 0.5 and C["dt0"] is not None:
            dt_tgt = C["dt0"]          # energy does not count now: keep most of the time budget for later laps where it may
        if C["ctl"] == "lap" and self.mem:
            laps_left = max(1, laps - lap + 1)
            hor = float(laps_left) if (not C["fuel"] or fuel is None) else max(1.0, min(float(laps_left), fuel))
            tabm = self.mem if int(C["tab"]) <= 0 else self.mem[-int(C["tab"]):]
            for L in tabm:
                self._lap_plans(L, lam)
            Sv = np.mean([L["Sv"] for L in tabm], axis=0); Tv = np.mean([L["Tv"] for L in tabm], axis=0)
            Sv = np.maximum.accumulate(Sv[::-1])[::-1]; Tv = np.maximum.accumulate(Tv[::-1])[::-1]
            kS, kT = self.kS, self.kT
            Tp = C["aT"] * Tv + C["aS"] * Sv
            if lam > 0.5 and G >= target:
                p = p_done
            else:
                plo = C["p_lo"] if (lam > 0.5 or C["p_lo0"] is None) else C["p_lo0"]
                JR = [j for j, q in enumerate(PR) if plo - 1e-9 <= q <= C["p_hi"] + 1e-9]
                p_t = PR[JR[-1]]
                for j in JR:
                    q = PR[j]; rem = laps_left
                    if lam > 0.5:
                        rem = min(hor, max(0.0, target - G) / max(1e-3, kS * Sv[j]))
                    if int(C["post"]) == 2:
                        t_after = (laps_left - rem) * float(Tp[-1])
                    elif int(C["post"]) == 1:
                        t_after = (laps_left - rem) * (float(np.interp(math.log(p_done), LOG_PR, Tp)) + kT)
                    else:
                        t_after = 0.0
                    tfin = T + (Tp[j] + kT) * rem + t_after
                    if j == JR[0] or tfin <= dt_tgt:
                        info["Tfin"] = round(float(tfin), 2); info["rem"] = round(float(rem), 1)
                    if tfin <= dt_tgt:
                        p_t = q
                        break
                if lam > 0.5:
                    need = (target - G) / max(1.0, hor * C["front"])
                    p_e = PR[JR[0]]
                    for j in JR[::-1]:
                        if kS * Sv[j] >= need:
                            p_e = PR[j]
                            break
                    p = max(p_e, min(p_t, pfloor))
                    info.update(need=round(float(need), 3), p_e=p_e)
                else:
                    p = p_t
                info["p_t"] = p_t
                sm = C["smooth"]
                if sm > 1.0 and self.p < p_done and self.planned and abs(self.lam - lam) < 0.5:   # not across an energy on/off switch
                    p = min(max(p, self.p / sm), self.p * sm)
                    p = min(PR, key=lambda q: abs(math.log(q / p)))
            self.pred = (float(np.interp(math.log(p), LOG_PR, Sv)), float(np.interp(math.log(p), LOG_PR, Tp)))
            info["pS"] = round(self.pred[0], 3); info["pT"] = round(self.pred[1], 3)
        self.planned = bool(self.mem) and C["ctl"] == "lap"
        if not self.mem:
            p = C["p1"]
        self.p, self.lam = p, lam
        self.mbl = [self._blocks_at(L, p, lam) for L in self.mem]
        self.log.append(dict(lap=lap, p=p, lam=lam, G=round(G, 2), T=round(T, 2), kS=round(self.kS, 3), kT=round(self.kT, 3), **info))
        # seam: a block still on keeps going on this lap's distance scale (end re-based by the last lap's length)
        if self.on and self.cur is not None:
            a, b = self.cur
            self.cur = (a - self.lap_maxd, b - self.lap_maxd)
        self.lap_len = max(getattr(self, "lap_len", 0.0), self.lap_maxd)
        self.dz_cur = []
        self.vmin_prev = self.vmin_lap if self.lap is not None else 1e9; self.vmin_lap = 1e9
        self.lap = lap; self.rows = []; self.tr = []; self.bi = 0; self.err = [0.0] * len(self.mem)
        self.errh = [[] for _ in self.mem]; self.d_off = -1e9; self.k = -1; self.lap_maxd = 0.0
        self.blocks = self.mbl[-1] if self.mbl else []
        self.on1 = False
        self.nbl = 0

    def _vpred(self, tel, P):
        """cand_v10's voltage-derate prediction (its lines 1325-1370): bus voltage if the driver gets the power the
        logged current asks for, from cand_v10's calibration (k_pow, k_fast) and resistance estimate."""
        m = self.m; SC = m.CONFIG
        soc = float(tel.get("soc_pct", 50.0)); cur = float(tel.get("bus_current_a", 0.0))
        voc = m.ocv(soc)
        r = max(P.r_est, P.r_now) * SC["r_factor"]
        cs = cur
        if SC["cur_hold"] > 1:
            cs = max(P.cur_hist[-SC["cur_hold"]:])
        if SC["cur_ramp"] > 0.0 and len(P.cur_hist) > 1:
            cs += SC["cur_ramp"] * max(0.0, cur - P.cur_hist[-2])
        cs = min(700.0, max(0.0, cs))
        p_raw = cs * max(350.0, voc - 0.42 * cs) / 1000.0
        p_ub = cs * (588.0 - 0.42 * cs) / 1000.0
        k = max(P.k_pow, P.k_fast)
        risky = P.ticks_in_lap < 25 or abs(P.k_fast - P.k_pow) > 0.03 * P.k_pow
        p_s = p_raw * k * (1.10 if risky else 1.04)
        if P.cal_fresh < SC["seam_samples"] or P.calf_den < SC["seam_den"]:
            p_s = p_raw * k * SC["seam_factor"] if SC["seam_factor"] > 0 else p_ub
        p_s = min(p_s, p_ub)
        p_w = min(75.0, p_s + 1.8) * 1000.0
        self.v_pw = None
        armed = (not self.C["sh_arm"]) or min(self.vmin_lap, self.vmin_prev) < 396.0 + self.C["sh_arm"]
        if self.C["sh_pw"] and armed:
            kh = self.lead_rows()[0]
            if kh > 0.0:                  # same prediction with sh_pw kW per row of lift delay more power (cap 75 kW)
                kw = self.C["sh_pw"]
                if self.C["sh_hard"] and self.v75 < 392.0:
                    kw = max(kw, self.C["sh_hard"])   # last row's 75 kW prediction under the gate: weak pack
                dp = voc * voc - 4.0 * r * min(75.0, p_s + 1.8 + kw * kh) * 1000.0
                self.v_pw = voc - (voc - dp ** 0.5) / 2.0 if dp > 0 else 0.0
        d75 = voc * voc - 4.0 * r * 75000.0
        self.v75 = voc - (voc - d75 ** 0.5) / 2.0 if d75 > 0 else 0.0     # same prediction at the 75 kW limit
        disc = voc * voc - 4.0 * r * p_w
        return voc - (voc - disc ** 0.5) / 2.0 if disc > 0 else 0.0

    # --- human-aware layer: what did the driver actually do?
    def _k(self, xs, prior):
        if len(xs) >= int(self.C["lead_min"]):
            return float(np.median(xs[-int(self.C["lead_n"]):]))
        return prior / 0.1

    def lead_rows(self):
        if not self.C["lead"]:
            return 0.0, 0.0
        cap = self.C["lead_cap"] / 0.1
        kon, koff = min(cap, self._k(self.don, self.C["lead_on0"])), min(cap, self._k(self.doff, self.C["lead_off0"]))
        if self.C["obs"] == "pedal":
            # with a zero-delay driver the pedal key shows the previous row's action, so a measured 1 row can be 0
            kon = 0.0 if kon <= 1.0 else kon
            koff = 0.0 if koff <= 1.0 else koff
        return kon, koff

    def _observe(self, j, app):
        """applied action `app` (0/1, or None = not observable) on row j: update the reaction-delay estimates"""
        if self.h_on is not None:
            if app is None and self.C["don_guard"]:
                self.h_onok = False
            if app == 1:
                if self.h_onok or not self.C["don_guard"]:
                    self.don.append(j - self.h_on)
                self.h_on = None; self.h_lifted = True
            elif j - self.h_on > 30:
                self.h_on = None; self.h_miss += 1
        if self.h_off is not None:
            if app is None:
                self.h_offok = False
            elif app == 0:
                if self.h_offok:
                    self.doff.append(j - self.h_off)
                self.h_off = None
            elif j - self.h_off > 30:
                self.h_off = None

    def _pre(self, tel):
        """before the base policy runs on row i: fix its bookkeeping of row i-1 to the observed applied action"""
        C = self.C; P = self.m._POLICY
        cum = float(tel.get("cum_energy_kwh", 0.0) or 0.0)
        i = self.tick - 1                      # index of this row (tick already counts it)
        if self.h_prev is not None:
            cum0, ok, pred, exp = self.h_prev
            app = None
            if ok:
                if C["obs"] == "energy":
                    app = int((cum - cum0) < 0.5 * exp) if exp > C["e_thr"] else None
                    P.prev_coast = bool(app) if app is not None else bool(pred)
                elif C["obs"] == "pedal":
                    app = self.app_prev
            if C["obs"] == "energy":
                self._observe(i - 1, app)
                if app is not None:
                    self.app_prev = app
        return cum

    def _post(self, tel, out, cum, thr, brk):
        """after the decision on row i: start / stop waiting for the driver, write back what will be booked"""
        C = self.C; P = self.m._POLICY
        i = self.tick - 1
        ok = thr > 5.0 and brk <= 1.0
        prev = self.cue_hist[-1] if self.cue_hist else 0
        self.cue_hist.append(int(out))
        if out and not prev:
            self.h_blocks += 1
            self.h_on = i if (self.app_prev == 0 and self.h_off is None) else None
            self.h_onok = True
            self.h_off = None
        elif prev and not out:
            self.h_off = i if self.h_on is None else None
            self.h_offok = True
            if self.h_recue:                      # re-cue of a missed block: no lift to time, no release to time
                self.h_on = None; self.h_off = None; self.h_recue = False; self.h_miss += 1
        kon, koff = self.lead_rows()
        kon = int(round(kon)); koff = int(round(koff))
        lo, hi = i - max(kon, koff), i - kon
        pred = int(any(self.cue_hist[c] for c in range(max(0, lo), hi + 1))) if hi >= 0 else 0
        if C["obs"] == "pedal":
            app = int(tel.get("driver_lift", pred))
            self._observe(i, app if ok else None)
            P.prev_coast = bool(app) and ok
        elif C["obs"] == "energy":
            P.prev_coast = bool(pred) and ok       # replaced by the observation on the next row when it is observable
            self.app_prev = pred
        exp = P.prev_p_raw * P.k_pow * 0.1 / 3600.0
        self.h_prev = (cum, ok, pred, exp)

    def step(self, tel, trk):
        C = self.C; m = self.m
        self.tick += 1
        self.last[0] = None
        if self.tick == 1 and C["obs"] == "pedal" and "driver_lift" not in tel and C["pedal_fb"]:
            C["obs"] = C["pedal_fb"]        # no pedal input (official data): play the no-pedal variant
        pedal = C["obs"] == "pedal" and "driver_lift" in tel
        if pedal:
            self.app_prev = int(tel["driver_lift"])          # applied action on THIS row (added input)
        cum = self._pre(tel)
        o = m.step(tel, trk) or {}
        P = m._POLICY
        if self.laps is None:
            self.laps = max(1, int(tel.get("total_laps", 22) or 22))
        laps = self.laps
        lap = int(tel["lap"]); d = float(tel["lap_distance_m"]); dnb = float(trk["dist_to_next_brake_m"])
        brk = float(tel["brake_pct"]); thr = float(tel["throttle_pct"])
        win = 10.0 <= dnb <= 85.0 and brk == 0
        fv = (C["fw"] * 12.8 if win else -4.0) / (laps * 700.0)
        acts = self.last[0] is not None
        sv, ls = (self.last[0][0], self.last[0][1]) if acts else (0.0, 0.0)
        if lap != self.lap:
            self._lap_start(lap)
        if d > self.lap_maxd:
            self.lap_maxd = d
        p, lam = self.p, self.lam
        fvv = fv * C["fw0"] if (lam < 0.5 and fv > 0) else fv
        val = (lam * sv + fvv - p * ls) if acts else fvv
        vp = self._vpred(tel, P) if (brk <= 1.0 and thr > 5.0) else None
        vp_raw = vp
        if vp_raw is not None and vp_raw < self.vmin_lap:
            self.vmin_lap = vp_raw
        vp_s = None                                   # shield-only prediction (sh_where "shield")
        if vp is not None and self.v_pw is not None:
            if C["sh_where"] == "shield":
                vp_s = min(vp, self.v_pw)
            else:
                vp = min(vp, self.v_pw)
        if vp is not None and (C["sh_lead"] or C["sh_add"]):
            kh = self.lead_rows()[0]
            if C["sh_q"] is not None and kh > 0.0 and len(self.don) >= int(C["lead_min"]):
                kh = min(C["lead_cap"] / 0.1, float(np.quantile(self.don[-int(C["lead_n"]):], float(C["sh_q"]))))
            if kh > 0.0:
                if self.vp_prev is not None:
                    vp = vp + C["sh_lead"] * kh * min(0.0, vp - self.vp_prev)
                vp = vp - C["sh_add"] * kh
                if C["sh_floor"]:
                    vp = max(vp, min(vp_raw, self.v75))   # the voltage cannot fall below its value at 75 kW
        self.vp_prev = vp_raw
        dng = C["plan_v"] is not None and vp is not None and vp < 392.0 + (C["shield"] if C["shield"] is not None else 4.0) + C["plan_v"]
        self.rows.append((d, sv, ls, fv, acts, dng, dnb > 90.0, vp_raw if vp_raw is not None else 1e9)); self.tr.append((thr, 1.0 if brk > 0 else 0.0))
        if vp_raw is not None and vp_raw < 392.0 + (C["shield"] if C["shield"] is not None else 4.0) + C["map_v"]:
            self.dz_cur.append(d)
        min_on, min_off, maxb = int(C["min_on"]), int(C["min_off"]), int(C["maxb"])
        slack, drop = C["slack"], C["drop"]
        # may a new block start on this row (block state machine on the final output)?
        if self.out_prev:
            can = True                                  # the light is on already: no new block
        else:
            can = self.run >= min_off and self.nbl < maxb
        src = ""
        if not self.mem:
            # lap 1: nothing remembered yet
            if C["lap1"] == "latch":
                if self.on1:
                    self.cum1 += val; self.peak1 = max(self.peak1, self.cum1)
                    if brk > 0.0 or self.cum1 < self.peak1 - C["drop1"]:
                        self.on1 = False
                elif can and acts and val > 0.0 and (not C["lap1_app"] or dnb > 90.0 or self.sw == 0):
                    self.on1 = True; self.cum1 = val; self.peak1 = val
                pc = self.on1
                if pc:
                    src = "lap1"
            else:
                pc = False
        else:
            mw = int(C["mwin"])
            for k, L in enumerate(self.mem):
                dm_, tm = L["dd"], L["tm"]
                j = min(len(dm_) - 1, int(np.searchsorted(dm_, d)))
                e = abs(thr - tm[j, 0]) / 100.0 + abs((1.0 if brk > 0 else 0.0) - tm[j, 1])
                if mw > 0:
                    self.errh[k].append(e)
                    if len(self.errh[k]) > mw:
                        self.err[k] -= self.errh[k].pop(0)
                self.err[k] += e
            kb = len(self.mem) - 1
            for k in range(len(self.mem) - 1, -1, -1):
                if self.err[k] < self.err[kb] - 1e-9:
                    kb = k
            if kb != self.k or self.bi == 0:
                self.k = kb; self.blocks = self.mbl[kb]; self.bi = 0
                while self.bi < len(self.blocks) and self.blocks[self.bi][0] < self.d_off:
                    self.bi += 1
            B = self.blocks
            just_off = False
            kon, koff = self.lead_rows()
            vrow = max(1.0, float(tel["speed_kmh"])) / 36.0          # metres per row at the current speed
            Lon, Loff = kon * vrow, koff * vrow
            if self.on:
                a, b = self.cur
                self.cum += val; self.peak = max(self.peak, self.cum); self.non += 1
                if self.non > min_on:
                    if Loff > 0.0:
                        if d > b - Loff or self.cum < self.peak - drop:
                            self.on = False; self.d_off = d; just_off = True
                    elif (d > b and val <= 0.0) or d > b + slack or self.cum < self.peak - drop:
                        self.on = False; self.d_off = d; just_off = True
            if not self.on and not just_off:
                while self.bi < len(B) and d > B[self.bi][1] - Loff:
                    self.bi += 1
                cap_ok = self.out_prev or self.nbl < maxb - (int(C["dres"]) if self.mem[self.k]["dng"].any() else 0)
                if can and cap_ok and self.bi < len(B):
                    a, b = B[self.bi]
                    if (Lon > 0.0 and d >= a - Lon) or (d >= a - slack and (val > 0.0 or d >= a + slack)):
                        self.on = True; self.cur = (a, b); self.bi += 1; self.cum = val; self.peak = val; self.non = 1
            pc = self.on
            if pc:
                src = "plan"
        # ---- neural decision layer: features of this row, teacher label, network proposal
        rs = o.get("cue_reason", "")
        vthr = 392.0 + (C["shield"] if C["shield"] is not None else 4.0)
        if self.decide is not None or self.rec is not None:
            kon_f, koff_f = self.lead_rows()
            vr = max(1.0, float(tel["speed_kmh"])) / 36.0
            Lon_f, Loff_f = kon_f * vr, koff_f * vr
            Bf = self.blocks if self.mem else []
            nxt = None; pend = None; inb = 0.0
            for (a_, b_) in Bf:
                if a_ - slack <= d <= b_:
                    inb = 1.0
                if b_ < d - 1e-9:
                    pend = b_
                elif nxt is None and b_ - Loff_f >= d - 1e-9:
                    nxt = (a_, b_)
            if nxt is not None:
                da_f = max(-80.0, min(80.0, nxt[0] - d)) / 30.0; db_f = max(-80.0, min(80.0, nxt[1] - d)) / 30.0
                bl_f = min(200.0, nxt[1] - nxt[0]) / 30.0
            else:
                da_f = db_f = 80.0 / 30.0; bl_f = 0.0
            dpe = (min(150.0, d - pend) / 30.0) if pend is not None else 5.0
            ocum = (self.x_cum + val) if self.out_prev else val
            opk = max(self.x_peak, ocum) if self.out_prev else val
            cap_f = self.out_prev or self.nbl < maxb
            prot0 = bool((o.get("lift_cue") and rs in self.follow)
                         or (C["shield"] is not None and vp is not None and (vp < vthr or self.dhold > 0)))
            endz = bool(lap >= laps and getattr(self, "lap_len", 0.0) > 0.0
                        and self.lap_len - d < C["end_rows"] * max(float(tel["speed_kmh"]), 1.0) / 36.0)
            G_f, T_f = self._booked()
            bud = max(25.0, 8.0 * laps)
            ang = 2.0 * math.pi * d / 993.85
            mism = 0.0
            if self.cue_hist:
                mism = float(self.app_prev != self.cue_hist[-1])
            feat = [
                val * 1e3, sv * 1e3, ls * 1e3, fvv * 1e3, 1.0 if acts else 0.0, math.log(max(0.05, p)), lam,
                0.0 if self.mem else 1.0, 1.0 if nxt is not None else 0.0, inb, da_f, db_f, bl_f, dpe,
                Lon_f / 30.0, Loff_f / 30.0, kon_f / 10.0, koff_f / 10.0, float(self.out_prev),
                math.log1p(min(self.run, 2000)) / 3.0, 1.0 if self.run >= min_on else 0.0, 1.0 if self.run >= min_off else 0.0,
                self.nbl / float(max(1, maxb)), 1.0 if can else 0.0, 1.0 if cap_f else 0.0, ocum * 1e3, (opk - ocum) * 1e3,
                min(300.0, dnb) / 100.0, 1.0 if win else 0.0, 1.0 if brk > 0.0 else 0.0, thr / 100.0, vr / 10.0,
                math.sin(ang), math.cos(ang), lap / float(laps), float(self.app_prev), self.sw / 4.0, 1.0 if dng else 0.0,
                (max(-20.0, min(100.0, vp - 392.0)) / 50.0) if vp is not None else 2.0, float(tel.get("soc_pct", 50.0)) / 100.0,
                G_f / 25.0, T_f / 10.0, min(2.0, self.ev / bud), 1.0 if dnb > 90.0 else 0.0, 1.0 if prot0 else 0.0,
                1.0 if endz else 0.0, min(len(self.don), 10) / 10.0, mism,
            ]
            feat.append(feat[10] - feat[14]); feat.append(feat[11] - feat[15])
            lab = 1 if pc else 0
            if self.rec is not None:
                # does the desired cue change the output on this row?  (weight for behaviour cloning)
                if prot0:
                    mat = False
                elif self.out_prev:
                    mat = self.run >= min_on and not (C["keep_v"] is not None and vp is not None and vp < vthr + C["keep_v"])
                else:
                    mat = self.run >= min_off and self.nbl < maxb and not (C["end_rows"] and endz)
                self.rec["x"].append(feat); self.rec["y"].append(lab); self.rec["w"].append(1 if mat else 0)
            if self.decide is not None:
                pc = bool(self.decide(feat))
                self.n_net += 1
                if int(pc) != lab:
                    self.n_diff += 1
                src = "net" if pc else ""
        # protection: cand_v10's own protective cues, and the shield on the cue we would play
        prot = False
        if C["map_sh"] and self.mem and thr > 5.0 and brk <= 1.0:
            # danger map: a row of the matched lap within (lift delay + map_sh) rows ahead came close to the derate
            kh = self.lead_rows()[0]
            if kh > 0.0:
                dz = self.mem[self.k]["dz"]
                look = (kh + C["map_sh"]) * max(1.0, float(tel["speed_kmh"])) / 36.0
                j = int(np.searchsorted(dz, d))
                hit = j < len(dz) and dz[j] <= d + look
                ll = getattr(self, "lap_len", 0.0)
                if not hit and ll > 0.0 and d + look > ll and ((len(dz) and dz[0] <= d + look - ll)
                                                               or (self.dz_cur and self.dz_cur[0] <= d + look - ll)):
                    hit = True                  # past the line: the start of the matched lap or of this lap
                if hit and not pc:
                    prot = True; src = "map"
        rs = o.get("cue_reason", "")
        if o.get("lift_cue") and rs in self.follow and not pc:
            prot = True; src = rs
        vthr = 392.0 + (C["shield"] if C["shield"] is not None else 4.0)
        if C["shield"] is not None:
            if vp is not None and not pc and not prot:
                if vp < vthr or (vp_s is not None and vp_s < vthr):
                    self.dhold = int(C["shield_hold"])
                if self.dhold > 0:
                    self.dhold -= 1; prot = True; src = "shield"
            else:
                self.dhold = 0
        desired = bool(pc) or prot
        # block state machine
        if self.out_prev:
            if not desired and self.run < min_on:
                out = 1; src = "ext"
            elif not desired and C["keep_v"] is not None and vp is not None and vp < vthr + C["keep_v"]:
                out = 1; src = "keep"                   # voltage still close to the derate level: do not open a short gap
            else:
                out = 1 if desired else 0
        else:
            if desired:
                if self.run < min_off or self.nbl >= maxb:
                    if prot:
                        out = 1
                        kind = "short_gap" if self.run < min_off else "maxb"
                        self.viol[kind] += 1
                        self.viol_log.append((lap, round(d, 1), kind, src, self.run, self.nbl, round(float(tel.get("soc_pct", 0.0)), 2),
                                              round(float(tel.get("bus_voltage_v", 0.0)), 1)))
                    else:
                        out = 0
                elif (not prot and C["end_rows"] and lap >= laps and getattr(self, "lap_len", 0.0) > 0.0
                      and self.lap_len - d < C["end_rows"] * max(float(tel["speed_kmh"]), 1.0) / 36.0):
                    out = 0; self.n["end_skip"] = self.n.get("end_skip", 0) + 1   # the line comes before min_on rows
                else:
                    out = 1
            else:
                out = 0
        danger = prot or (vp is not None and vp < vthr + (C["keep_v"] or 0.0))
        if self.recue_next:
            self.recue_next = False
            if danger and not out:
                out = 1; src = "recue"; self.viol["short_gap"] += 1
        elif (C["recue"] and out and self.out_prev and danger and C["obs"] != "cue" and self.h_on is not None
                and self.app_prev == 0 and self.lead_rows()[0] > 0.0
                and (self.tick - 1) - self.h_on > self.lead_rows()[0] + C["recue"]):
            out = 0; self.h_recue = True; self.recue_next = True            # driver missed it: re-cue next row
            self.n["recue_off"] = self.n.get("recue_off", 0) + 1
        if out and not self.out_prev:
            self.nbl += 1
        if out:
            if self.out_prev:
                self.x_cum += val; self.x_peak = max(self.x_peak, self.x_cum)
            else:
                self.x_cum = val; self.x_peak = val
        else:
            self.x_cum = 0.0; self.x_peak = 0.0
        if out == self.out_prev:
            self.run += 1
        else:
            self.run = 1
        self.out_prev = out
        if not out:
            self.on1 = False
        if out:
            self.n[src] = self.n.get(src, 0) + 1
        self.n["rows"] += 1; self.n["cue"] += out
        if dnb <= 90.0:
            if out != self.out_sc:
                self.sw += 1
        else:
            if self.sw > 2:
                self.ev += self.sw - 2
            self.sw = 0
        self.out_sc = out
        if C["writeback"]:
            P.prev_coast = bool(out) and thr > 5.0 and brk <= 1.0
            if int(C["writeback"]) > 1:
                P.prev_out = int(out)
        if C["obs"] != "cue":
            self._post(tel, out, cum, thr, brk)
        return {"lift_cue": int(out), "cue_reason": src if out else "", "price": self.p}


if NET is not None:
    _DECIDER = NetDecider(NET)
_POLICY = Policy()
_LAST_T = [None]


def step(telemetry, track):
    global _POLICY
    # a harness that imports this file once and replays several stints: the scorer's clock restarts at 0
    t = telemetry.get("time_s") if isinstance(telemetry, dict) else None
    try:
        t = float(t) if t is not None else None
    except (TypeError, ValueError):
        t = None
    if t is not None and _LAST_T[0] is not None and t < _LAST_T[0] - 1.0 and _POLICY.tick > 0:
        _POLICY = Policy()
    if t is not None:
        _LAST_T[0] = t
    return _POLICY.step(telemetry, track)
