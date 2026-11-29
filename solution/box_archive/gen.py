"""Scenario generator: composite 22-lap stints built from laps of the public datasets.

Styles (pools of source laps):
  attack   ds1 laps 1-15      (unmanaged full attack; later laps are a dead car and are excluded)
  liftco   ds2 laps 1-22      (balanced lift-and-coast)
  push     ds3 laps 1-7       (aggressive push)
  recover  ds3 laps 8-22      (deep recovery)
  noisy    ds4 laps 1-22      (lift-and-coast, noisy sensors)
  topt     ds5 laps 1-22      (time-optimal)
"""
import numpy as np
import fastsim as fs

STYLES = {"attack": (0, 1, 15), "liftco": (1, 1, 22), "push": (2, 1, 7), "recover": (2, 8, 22),
          "noisy": (3, 1, 22), "topt": (4, 1, 22)}
COLS = fs.Scenario.COLS
_SRC = None

def sources():
    global _SRC
    if _SRC is None:
        _SRC = []
        for sc in fs.load_public():
            a = sc.a; lap = a["lap"].astype(int)
            dE = np.array(sc.dE)
            laps = {}
            for L in range(1, 23):
                idx = np.where(lap == L)[0]
                laps[L] = {c: a[c][idx].copy() for c in COLS}
                laps[L]["dE"] = dE[idx].copy()
            _SRC.append(laps)
    return _SRC

ENDGAME_RANGE = (5.05, 5.30)   # kWh of positive logged energy for "endgame" stints

def build(plan, name="gen", power_scale=1.0, soc0=100.0):
    """plan: list of 22 tuples (style, ir_mult). Returns a fastsim.Scenario."""
    src = sources(); rng = build.rng
    cols = {c: [] for c in COLS}; dEs = []; irs = []
    totd0 = 0.0
    for L, (style, irm) in enumerate(plan, start=1):
        ds, lo, hi = STYLES[style]
        sl = L if lo <= L <= hi else int(rng.integers(max(lo, 2), hi + 1))
        if L == 1 and lo == 1: sl = 1
        row = src[ds][sl]
        n = len(row["lap"])
        for c in COLS:
            v = row[c].copy()
            if c == "lap": v[:] = L
            elif c == "total_distance_m": v = v - v[0] + totd0 + (row["lap_distance_m"][0])
            elif c in ("bus_current_a", "dc_power_kw", "throttle_pct") and power_scale != 1.0:
                v = v * power_scale
                if c == "throttle_pct": v = np.minimum(100.0, v)
            cols[c].append(v)
        totd0 = cols["total_distance_m"][-1][-1]
        dEs.append(row["dE"] * power_scale); irs.append(np.full(n, irm))
    cols = {c: np.concatenate(v) for c, v in cols.items()}
    dE = np.concatenate(dEs)
    cols["cum_energy_kwh"] = np.cumsum(dE)
    cols["soc_pct"] = np.full(len(dE), soc0)
    sc = fs.Scenario(cols=cols, name=name, phase_ir=np.concatenate(irs))
    sc.dE = dE.tolist()
    sc.plan = plan; sc.power_scale = power_scale
    return sc
build.rng = np.random.default_rng(0)

def random_plan(rng, kind=None):
    """kind: 'single' (public-like), 'composite', 'endgame' (hidden-like: ends near empty)."""
    kind = kind or rng.choice(["single", "composite", "endgame"], p=[0.25, 0.35, 0.40])
    names = list(STYLES)
    if kind == "single":
        st = rng.choice(["attack", "liftco", "noisy", "topt", "push"])
        if st == "push":
            k = int(rng.integers(4, 11)); plan = [("push", 1.0)] * k + [("recover", 1.0)] * (22 - k)
        else:
            irm = 1.25 if st == "noisy" else float(rng.choice([1.0, 1.0, 1.25]))
            plan = [(st, irm)] * 22
        return kind, plan
    nph = int(rng.integers(2, 6))
    cuts = sorted(rng.choice(np.arange(2, 22), size=nph - 1, replace=False).tolist())
    bounds = [0] + cuts + [22]
    plan = []
    for k in range(nph):
        st = rng.choice(names)
        irm = 1.25 if (st == "noisy" or rng.random() < 0.25) else 1.0
        if kind == "endgame" and k >= nph - 2: irm = 1.25
        if kind == "endgame" and k == nph - 1: st = rng.choice(["topt", "attack", "liftco", "noisy"])
        plan += [(st, irm)] * (bounds[k + 1] - bounds[k])
    return kind, plan

def random_scenario(rng, track, kind=None, idx=0):
    """Positive logged energy (sum of dE) of the public stints: 3.4-5.2 kWh; the logged
    car can never exceed its pack, so anything above 5.3 kWh is rescaled."""
    for _ in range(50):
        kind_, plan = random_plan(rng, kind)
        build.rng = rng
        scale = float(rng.uniform(0.93, 1.07))
        sc = build(plan, name=f"{kind_}_{idx}", power_scale=scale)
        logged = float(np.sum(sc.dE))
        if kind_ == "endgame" or logged > 5.30:
            # the logged car finishes nearly empty, like the hidden stress test
            f = float(rng.uniform(*ENDGAME_RANGE)) / max(1e-6, logged)
            if not (0.72 <= scale * f <= 1.35):
                continue
            sc = build(plan, name=f"{kind_}_{idx}", power_scale=scale * f)
            if kind_ != "endgame": kind_ = "endgame"
        sc.kind = kind_
        return sc
    raise RuntimeError("no feasible plan")

if __name__ == "__main__":
    track = fs.load_track(); rng = np.random.default_rng(1)
    # sanity: rebuilding each public dataset lap-by-lap reproduces its baseline
    for n, (style) in (("ds2", "liftco"), ("ds5", "topt")):
        sc = build([(style, 1.0)] * 22, name=n); b = fs.baseline(sc, track)
        print(n, "rebuilt baseline soc %.2f time %.1f" % (b["norm_final_soc"], b["norm_time_s"]))
    Bs = []
    for i in range(60):
        sc = random_scenario(rng, track, idx=i); b = fs.baseline(sc, track)
        Bs.append((sc.kind, b["norm_final_soc"], b["min_v"]))
    for k in ("single", "composite", "endgame"):
        v = np.array([x[1] for x in Bs if x[0] == k]); mv = np.array([x[2] for x in Bs if x[0] == k])
        print(k, len(v), "baseline SoC: min %.1f med %.1f max %.1f | share >=25: %.2f | baseline minV med %.0f" % (v.min(), np.median(v), v.max(), (v >= 25).mean(), np.median(mv)))
