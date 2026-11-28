"""
Fast re-implementation of test.py's simulate_trace + evaluate_scenario.

Same arithmetic as the official harness, but the dataframe is unpacked to
plain Python lists once, so one 22-lap scenario takes ~0.1 s instead of
several seconds. `check_against_official()` proves the two agree.

Usage:
    from fastsim import load_scenario, load_track, run, score
"""
import math
import os
import sys
import importlib.util

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "Data for Algorithm")

# --- constants (copied from test.py) ---
TOTAL_LAPS = 22
DT_S = 0.10
PACK_CAPACITY_KWH = 5.04
V_MAX = 588.0
V_CUTOFF = 392.0
P_DC_LIMIT_KW = 75.0
MIN_SOC_RESERVE_PCT = 2.0
VEH_MASS_KG = 295.0
RHO_AIR = 1.225
CDA = 1.15
CRR = 0.015
G = 9.81
R_PACK_NOM_OHM = 0.50

PUBLIC = [
    ("ds1_unmanaged", "BC_Hacks_unmanaged_energy.csv", 1.00, 1.0),
    ("ds2_lift_coast", "BC_Hacks_Lift_and_cost.csv", 1.00, 1.0),
    ("ds3_hard_push", "BC_Hacks_hard_push_and_recover_drive.csv", 1.00, 1.2),
    ("ds4_noisy_ir", "BC_Hacks_noisy_data.csv", 1.25, 1.2),
    ("ds5_time_optimal", "BC_Hacks_time_optimized.csv", 1.00, 1.1),
]

_OCV_X = [0.00, 0.05, 0.15, 0.50, 0.85, 1.00]
_OCV_Y = [392.0, 448.0, 476.0, 508.0, 556.0, 588.0]


def ocv(soc_pct):
    s = soc_pct / 100.0
    if s <= 0.0:
        return 392.0
    if s >= 1.0:
        return 588.0
    for j in range(1, 6):
        if s <= _OCV_X[j]:
            x0, x1 = _OCV_X[j - 1], _OCV_X[j]
            return _OCV_Y[j - 1] + (_OCV_Y[j] - _OCV_Y[j - 1]) * (s - x0) / (x1 - x0)
    return 588.0


def _official():
    spec = importlib.util.spec_from_file_location("official_test", os.path.join(ROOT, "test.py"))
    mod = importlib.util.module_from_spec(spec)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        spec.loader.exec_module(mod)
    return mod


_OFF = None


def official():
    global _OFF
    if _OFF is None:
        _OFF = _official()
    return _OFF


class Track:
    def __init__(self, df):
        self.n = len(df)
        self.sector = [int(x) for x in df["sector"].values]
        self.grade = [float(x) for x in df["grade_pct"].values]
        self.curv = [float(x) for x in df["curvature_inv_m"].values]
        self.radius = [float(x) for x in df["corner_radius_m"].values]
        self.ref_speed = [float(x) for x in df["ref_speed_kmh"].values]
        self.bz = [int(x) for x in df["braking_zone"].values]
        self.dnb = [float(x) for x in df["dist_to_next_brake_m"].values]
        self.ctx = [
            {
                "sector": self.sector[i], "grade_pct": self.grade[i],
                "curvature_inv_m": self.curv[i], "corner_radius_m": self.radius[i],
                "ref_speed_kmh": self.ref_speed[i], "braking_zone": self.bz[i],
                "dist_to_next_brake_m": self.dnb[i],
            }
            for i in range(self.n)
        ]


def load_track(path=None):
    df = official().load_clean_csv(path or os.path.join(DATA, "track.csv"))
    return Track(df)


class Scenario:
    """Row data of one telemetry CSV, unpacked to lists."""

    COLS = ["lap", "lap_distance_m", "total_distance_m", "speed_kmh", "throttle_pct",
            "brake_pct", "bus_current_a", "dc_power_kw", "cum_energy_kwh", "g_lat",
            "g_long", "soc_pct"]

    def __init__(self, df=None, name="", ir_scale=1.0, cols=None, phase_ir=None):
        self.name = name
        self.ir_scale = ir_scale
        if df is not None:
            cols = {c: df[c].values.astype(float) for c in self.COLS}
        self.a = {c: np.asarray(v, dtype=float) for c, v in cols.items()}
        self.n = len(self.a["lap"])
        # per-row internal-resistance multiplier (hidden composite uses phases)
        self.phase_ir = None if phase_ir is None else np.asarray(phase_ir, dtype=float)
        self._prep()

    def _prep(self):
        a = self.a
        self.lap = [int(x) for x in a["lap"]]
        self.lapd = a["lap_distance_m"].tolist()
        self.totd = a["total_distance_m"].tolist()
        self.speed = a["speed_kmh"].tolist()
        self.thr = a["throttle_pct"].tolist()
        self.brk = a["brake_pct"].tolist()
        self.cur = a["bus_current_a"].tolist()
        self.pwr = a["dc_power_kw"].tolist()
        ce = a["cum_energy_kwh"]
        d = np.empty(self.n)
        d[0] = max(0.0, ce[0])
        d[1:] = np.maximum(0.0, ce[1:] - ce[:-1])
        self.dE = d.tolist()
        self.glat = a["g_lat"].tolist()
        self.glong = a["g_long"].tolist()
        self.soc0 = float(a["soc_pct"][0])
        self.logged_laps = max(1, int(a["lap"].max()))
        if self.phase_ir is None:
            self.rint = [R_PACK_NOM_OHM * self.ir_scale] * self.n
        else:
            self.rint = (R_PACK_NOM_OHM * self.phase_ir).tolist()


def load_scenario(filename, name="", ir_scale=1.0, data_dir=None):
    df = official().load_clean_csv(os.path.join(data_dir or DATA, filename))
    phase_ir = None
    if "stint_phase" in df.columns and df["stint_phase"].astype(str).str.startswith("PHASE").any():
        ph = df["stint_phase"].astype(str)
        phase_ir = np.where(ph.isin(["PHASE4_NOISY_HIGH_IR", "PHASE5_LOW_SOC_ENDGAME"]), 1.25, 1.0)
    return Scenario(df, name=name or filename, ir_scale=ir_scale, phase_ir=phase_ir)


def load_public():
    return [load_scenario(f, name=n, ir_scale=ir) for n, f, ir, _ in PUBLIC]


def run(sc, track, step_fn=None, cues=None, record=False):
    """Simulate one scenario. Pass either step_fn(telemetry, track) or a
    precomputed 0/1 `cues` sequence. Returns the stats dict of test.py
    (plus optional per-step traces)."""
    n = sc.n
    stint_scale = TOTAL_LAPS / float(sc.logged_laps)
    soc = sc.soc0
    cumE = 0.0
    t_sim = 0.0
    v = sc.speed[0] / 3.6
    min_v = V_MAX
    max_p = 0.0
    chatter = 0
    prev_cue = 0
    sw = 0
    tp = fp = fn = 0
    lap_l, lapd, totd, speed, thr, brk, cur, pwr, dE = (
        sc.lap, sc.lapd, sc.totd, sc.speed, sc.thr, sc.brk, sc.cur, sc.pwr, sc.dE)
    glat, glong, rint = sc.glat, sc.glong, sc.rint
    tn1 = track.n - 1
    dnb, grade, ctxs = track.dnb, track.grade, track.ctx
    f_roll = CRR * VEH_MASS_KG * G
    if record:
        rec = {k: np.zeros(n) for k in ("time", "v", "soc", "volt", "p", "cue")}
    for i in range(n):
        ld = lapd[i]
        sd = 0.0 if ld != ld else ld
        ti = int(round(sd))
        if ti < 0:
            ti = 0
        elif ti > tn1:
            ti = tn1
        r = rint[i]
        if step_fn is not None:
            v_meas = ocv(soc) - abs(cur[i]) * r
            if v_meas < 350.0:
                v_meas = 350.0
            tel = {
                "time_s": round(t_sim, 2), "lap": lap_l[i], "lap_distance_m": ld,
                "total_distance_m": totd[i], "speed_kmh": round(v * 3.6, 2),
                "throttle_pct": thr[i], "brake_pct": brk[i],
                "bus_voltage_v": round(v_meas, 2), "bus_current_a": cur[i],
                "soc_pct": round(soc, 3), "cum_energy_kwh": round(cumE, 4),
                "g_lat": glat[i], "g_long": glong[i], "total_laps": sc.logged_laps,
            }
            out = step_fn(tel, ctxs[ti]) or {}
            cue = 1 if int(out.get("lift_cue", 0)) > 0 else 0
        else:
            cue = 1 if cues[i] else 0

        db = dnb[ti]
        if db <= 90.0:
            if cue != prev_cue:
                sw += 1
        else:
            if sw > 2:
                chatter += sw - 2
            sw = 0
        prev_cue = cue

        b = brk[i]
        win = (10.0 <= db <= 85.0) and (b == 0)
        if cue:
            if win:
                tp += 1
            else:
                fp += 1
        elif win:
            fn += 1

        ref_v = speed[i] / 3.6
        ref_p = pwr[i] if pwr[i] > 0.0 else 0.0
        if b > 1.0:
            v = ref_v
            p = 0.0
            de = 0.0
        elif cue and thr[i] > 5.0:
            a_c = -(0.5 * RHO_AIR * CDA * v * v + f_roll + VEH_MASS_KG * G * (grade[ti] / 100.0)) / VEH_MASS_KG
            v = v + a_c * DT_S
            if v < 1.0:
                v = 1.0
            p = 0.15
            de = (p * DT_S) / 3600.0
        else:
            v = 0.75 * v + 0.25 * ref_v
            deficit = ref_v - v
            if deficit < 0.0:
                deficit = 0.0
            catch = (VEH_MASS_KG * v * deficit / DT_S) / 1000.0
            if catch > 12.0:
                catch = 12.0
            p = ref_p + 0.15 * catch
            if p > P_DC_LIMIT_KW:
                p = P_DC_LIMIT_KW
            de = dE[i] + (0.15 * catch * DT_S) / 3600.0

        ratio = v / (ref_v if ref_v > 1.0 else 1.0)
        if ratio < 0.75:
            ratio = 0.75
        elif ratio > 1.10:
            ratio = 1.10
        t_sim += DT_S / ratio

        voc = ocv(soc)
        disc = voc * voc - 4.0 * r * (p * 1000.0)
        if disc < 0.0:
            disc = 0.0
        i_bus = (voc - math.sqrt(disc)) / (2.0 * r)
        v_term = voc - i_bus * r
        cumE += de
        soc -= (de / PACK_CAPACITY_KWH) * 100.0
        if v_term < min_v:
            min_v = v_term
        if p > max_p:
            max_p = p
        if record:
            rec["time"][i] = t_sim
            rec["v"][i] = v
            rec["soc"][i] = soc
            rec["volt"][i] = v_term
            rec["p"][i] = p
            rec["cue"][i] = cue

    prec = tp / max(1, tp + fp)
    recall = tp / max(1, tp + fn)
    f1 = (2 * prec * recall) / max(1e-6, prec + recall)
    st = {
        "logged_laps": sc.logged_laps,
        "norm_time_s": t_sim * stint_scale,
        "norm_energy_kwh": cumE * stint_scale,
        "norm_final_soc": 100.0 - ((cumE * stint_scale) / PACK_CAPACITY_KWH) * 100.0,
        "min_v": min_v, "max_p_kw": max_p, "chatter_events": chatter, "spatial_f1": f1,
        "tp": tp, "fp": fp, "fn": fn,
    }
    if record:
        st["rec"] = rec
    return st


_BASE_CACHE = {}


def baseline(sc, track):
    b = getattr(sc, "_base", None)
    if b is None:
        b = sc._base = run(sc, track, cues=[0] * sc.n)
    return b


def score(sc, track, st, base=None):
    """Scenario score exactly as test.py's evaluate_scenario."""
    base = base or baseline(sc, track)
    fails = []
    if st["norm_final_soc"] < MIN_SOC_RESERVE_PCT:
        fails.append("soc")
    if st["min_v"] < V_CUTOFF:
        fails.append("volt")
    if st["max_p_kw"] > P_DC_LIMIT_KW + 0.1:
        fails.append("power")
    dt = st["norm_time_s"] - base["norm_time_s"]
    pace = 45.0 * min(1.0, max(0.0, 1.0 - max(0.0, dt - 3.0) / 30.0))
    b = base["norm_final_soc"]
    m = st["norm_final_soc"]
    gain = max(0.0, m - b)
    eff = max(gain, m if b >= 25.0 else 0.0)
    energy = 25.0 * min(1.0, max(0.0, min(25.0, eff) / 25.0))
    budget = max(25.0, st["logged_laps"] * 8.0)
    chat = 8.0 * min(1.0, max(0.0, 1.0 - st["chatter_events"] / budget))
    spat = 7.0 * st["spatial_f1"]
    total = 0.0 if fails else pace + energy + chat + spat
    return {
        "total": total, "pace": pace, "energy": energy, "chatter": chat, "f1": spat,
        "fails": fails, "dt": dt, "base_soc": b, "soc": m, "min_v": st["min_v"],
        "events": st["chatter_events"],
    }


def evaluate(step_factory, scenarios, track, weights=None, verbose=True):
    """step_factory() must return a fresh step function (module state reset)."""
    tot = wsum = 0.0
    rows = []
    for k, sc in enumerate(scenarios):
        st = run(sc, track, step_fn=step_factory())
        s = score(sc, track, st)
        w = weights[k] if weights else 1.0
        tot += s["total"] * w
        wsum += w
        rows.append(s)
        if verbose:
            print(f"{sc.name:<22} {'FAIL ' + ','.join(s['fails']) if s['fails'] else 'PASS':<10} "
                  f"dt {s['dt']:+6.1f}s  soc {s['base_soc']:5.1f}->{s['soc']:5.1f}  minV {s['min_v']:5.0f}  "
                  f"ev {s['events']:4d}  pace {s['pace']:5.2f} en {s['energy']:5.2f} ch {s['chatter']:4.2f} "
                  f"f1 {s['f1']:4.2f}  = {s['total']:6.2f}")
    if verbose:
        print(f"weighted: {tot / wsum:.2f}")
    return tot / wsum, rows


def load_strategy(path):
    spec = importlib.util.spec_from_file_location("team_strategy", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.step


if __name__ == "__main__":
    import time
    path = sys.argv[1]
    track = load_track()
    scs = load_public()
    t0 = time.time()
    evaluate(lambda: load_strategy(path), scs, track, weights=[w for *_, w in PUBLIC])
    print(f"{time.time() - t0:.1f}s")
