"""human_sim.py - "human-in-the-loop" version of the official scorer (test.py simulate_trace + evaluate_scenario).

NOT the official score.  The official scorer assumes the driver follows the dashboard lift light instantly and
perfectly.  Here a simulated human driver sits between the light and the car.

Two cue streams per row:
  displayed cue  = what the strategy outputs (lift_cue).  Scored for chatter events and lift-window F1, exactly as
                   test.py does (the judges see the light).
  applied action = what the driver does.  Drives the physics: the car coasts on a row only if applied == 1,
                   logged throttle > 5 % and not braking (brake > 1 %), as in test.py.  So pace, energy, bus voltage,
                   SoC and the three gates follow the applied action.

Human model (parameters in LEVELS / SWEEPS below; replaceable from a JSON file, see load_levels):
  m_on, s_on    reaction delay on lift (s): per displayed block d_on ~ Normal(m_on, s_on), clipped at >= 0.1 s.
  m_off, s_off  reaction delay on release (s): per block d_off ~ Normal(m_off, s_off), clipped at >= 0.1 s.
                If a mean and its sd are both 0 the delay is exactly 0 (no clip).
                Delays are rounded to rows of the 0.1 s logged clock: k = round(d / 0.1).
  q             probability that a whole displayed block is ignored (driver keeps the throttle).
  t_min         shortest lift a human does (s), n_min = round(t_min / 0.1) rows.
  Rule: a displayed block on rows [s, e] (e = last row with the light on) that is not missed gives the driver lift
        on rows [s + k_on, max(e + k_off, s + k_on + n_min - 1)]  (inclusive).  So a block that ends before the
        driver has reacted (e < s + k_on) still produces a lift of at least n_min rows (and at least until e + k_off).
        Overlapping lifts of consecutive blocks are merged (union).  Lift rows past the end of the stint are dropped.
  Random draws: one generator per (stint, human seed): numpy default_rng([kind, stint_id, seed]).  At every displayed
        0 -> 1 switch, three draws in fixed order: u (miss if u < q), z_on, z_off (standard normals); always all three,
        so the stream stays aligned and the same seed gives the same draws at every error level (common random numbers).

Pedal feedback (pedal=True only; default False): the telemetry packet gets one extra key "driver_lift" = the applied
  action on the current row.  With delays >= 1 row it depends only on earlier cues, so it is known before step() is
  called; run() checks that every row (stats "pre_mismatch" must be 0).  With a zero delay (perfect driver, or the
  misses-only sweep) the action on row i can depend on cue[i]; then the key carries the action the driver would take
  if the light did not change on this row (= the previous row's action), and pre_mismatch counts the rows where that
  differed.  With pedal=False the packet has exactly test.py's keys and values.  All other keys are computed as in
  test.py from the simulated car (speed, SoC, voltage, energy), which follow the applied action.

Two engines, same loop:
  public stints     ocv = exact copy of test.py open_circuit_voltage (np.interp); parity vs test.py: human_parity.py
  generated stints  ocv = fastsim.ocv (gen.random_scenario stints); parity vs fastsim.run / fastsim.score.

Usage (from solution/):
  ../.venv/Scripts/python.exe -W ignore human_sim.py pub <sub|v2|v2live|dme> <level> [seed] [--pedal]
"""
import os
import sys
import json
import math
import importlib.util

import numpy as np

import fastsim as fs

HERE = os.path.dirname(os.path.abspath(__file__))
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
PUB_WEIGHTS = {"ds1_unmanaged": 1.0, "ds2_lift_coast": 1.0, "ds3_hard_push": 1.2, "ds4_noisy_ir": 1.2, "ds5_time_optimal": 1.1}

# ------------------------------------------------------------------ human error levels (ONE place; see load_levels)
LEVELS = {
    "perfect": dict(m_on=0.0, s_on=0.0, m_off=0.0, s_off=0.0, q=0.00, t_min=0.0),
    # researched values (runs_local/agent_research_human.md, section 1), set 2026-11-29
    "good":    dict(m_on=0.30, s_on=0.06, m_off=0.35, s_off=0.08, q=0.01, t_min=0.25),
    "typical": dict(m_on=0.45, s_on=0.10, m_off=0.50, s_off=0.12, q=0.03, t_min=0.35),
    "tired":   dict(m_on=0.60, s_on=0.18, m_off=0.70, s_off=0.22, q=0.07, t_min=0.50),
    # first-pass guesses from the task brief (used by runs_local/human_pub.json, where they are named good/typical/tired)
    "good_old":    dict(m_on=0.30, s_on=0.10, m_off=0.25, s_off=0.10, q=0.05, t_min=0.3),
    "typical_old": dict(m_on=0.45, s_on=0.15, m_off=0.35, s_off=0.10, q=0.10, t_min=0.3),
    "tired_old":   dict(m_on=0.70, s_on=0.20, m_off=0.50, s_off=0.15, q=0.20, t_min=0.3),
}
# one-at-a-time sweeps: delay only (same mean on lift and release, sd 0.1 s, t_min 0.3 s, no misses);
# misses only (zero delay, t_min 0)
SWEEPS = {}
for _d in (0.2, 0.4, 0.6, 0.8):
    SWEEPS["delay%.1f" % _d] = dict(m_on=_d, s_on=0.1, m_off=_d, s_off=0.1, q=0.0, t_min=0.3)
for _q in (0.05, 0.10, 0.20, 0.30):
    SWEEPS["miss%02d" % round(_q * 100)] = dict(m_on=0.0, s_on=0.0, m_off=0.0, s_off=0.0, q=_q, t_min=0.0)
PROTECTIVE = ("derate", "limp", "shield", "keep")


def load_levels(path=None):
    """All levels and sweeps.  A JSON file {name: {m_on, s_on, m_off, s_off, q, t_min}} (path, or env var
    HUMAN_LEVELS) replaces / adds levels without code changes; missing keys default to 0."""
    L = dict(LEVELS); L.update(SWEEPS)
    path = path or os.environ.get("HUMAN_LEVELS")
    if path:
        for k, v in json.load(open(path)).items():
            L[k] = dict(dict(m_on=0.0, s_on=0.0, m_off=0.0, s_off=0.0, q=0.0, t_min=0.0), **v)
    return L


def is_perfect(h):
    return all(float(h.get(k, 0.0)) == 0.0 for k in ("m_on", "s_on", "m_off", "s_off", "q", "t_min"))


def _rows(sec):
    return int(round(sec / DT_S))


class Driver:
    """Online human driver.  pre(i) = action on row i before cue[i] is known; post(i, cue) = after."""

    def __init__(self, h, rng):
        self.h = h
        self.rng = rng
        self.prev = 0
        self.iv = []           # [start, end_exclusive or None, k_off, block id]
        self.open = None
        self.blocks = []       # per displayed block: s, e, missed, k_on, k_off, app, coast
        self.n_min = _rows(float(h.get("t_min", 0.0)))

    def _delay(self, m, s, z):
        if m == 0.0 and s == 0.0:
            return 0
        return _rows(max(0.1, m + s * z))

    def cover(self, i):
        return [iv[3] for iv in self.iv if iv[0] <= i and (iv[1] is None or i < iv[1])]

    def pre(self, i):
        return 1 if self.cover(i) else 0

    def post(self, i, cue):
        h = self.h
        if cue and not self.prev:
            u = float(self.rng.random()); z = self.rng.standard_normal(2)
            missed = u < float(h["q"])
            k_on = self._delay(float(h["m_on"]), float(h["s_on"]), float(z[0]))
            k_off = self._delay(float(h["m_off"]), float(h["s_off"]), float(z[1]))
            bid = len(self.blocks)
            self.blocks.append(dict(s=i, e=None, missed=bool(missed), k_on=k_on, k_off=k_off, app=0, coast=0))
            if missed:
                self.open = None
            else:
                iv = [i + k_on, None, k_off, bid]
                self.iv.append(iv); self.open = iv
        elif not cue and self.prev:
            self.blocks[-1]["e"] = i - 1
            if self.open is not None:
                iv = self.open
                iv[1] = max(i + iv[2], iv[0] + self.n_min)
                self.open = None
        self.prev = cue
        self.iv = [iv for iv in self.iv if iv[1] is None or iv[1] > i]
        return self.cover(i)


# ------------------------------------------------------------------ OCV: exact copy of test.py open_circuit_voltage
_XP = [0.00, 0.05, 0.15, 0.50, 0.85, 1.00]
_FP = [392.0, 448.0, 476.0, 508.0, 556.0, 588.0]


def ocv_test(soc_pct):
    s = np.clip(soc_pct / 100.0, 0.0, 1.0)
    return float(np.interp(s, _XP, _FP))


def run(sc, track, step_fn=None, human=None, rng=None, pedal=False, ocv=ocv_test, cues=None, record=False):
    """One stint.  step_fn(telemetry, track) -> {"lift_cue": 0/1, ...}, or a fixed `cues` sequence (baseline).
    human: dict of the model parameters (None = perfect).  Returns test.py's stats dict plus human diagnostics."""
    human = dict(LEVELS["perfect"]) if human is None else human
    rng = rng if rng is not None else np.random.default_rng(0)
    drv = Driver(human, rng)
    n = sc.n
    stint_scale = TOTAL_LAPS / float(sc.logged_laps)
    soc = sc.soc0
    cumE = 0.0
    t_sim = 0.0
    v = sc.speed[0] / 3.6
    min_v = V_MAX; min_v_row = -1
    max_p = 0.0
    chatter = 0; prev_cue = 0; sw = 0
    tp = fp = fn = 0
    lap_l, lapd, totd, speed, thr, brk, cur, pwr, dE = (sc.lap, sc.lapd, sc.totd, sc.speed, sc.thr, sc.brk, sc.cur, sc.pwr, sc.dE)
    glat, glong, rint = sc.glat, sc.glong, sc.rint
    tn1 = track.n - 1
    dnb, grade, ctxs = track.dnb, track.grade, track.ctx
    f_roll = CRR * VEH_MASS_KG * G
    rec_cue = np.zeros(n, dtype=np.int8); rec_app = np.zeros(n, dtype=np.int8); rec_coast = np.zeros(n, dtype=np.int8)
    rec_volt = np.zeros(n); reasons = [""] * n
    pre_mismatch = 0
    for i in range(n):
        ld = lapd[i]
        sd = 0.0 if ld != ld else ld
        ti = int(round(sd))
        if ti < 0:
            ti = 0
        elif ti > tn1:
            ti = tn1
        r = rint[i]
        voc = ocv(soc)
        pre = drv.pre(i)
        if step_fn is not None:
            v_meas = max(350.0, voc - abs(cur[i]) * r)
            tel = {
                "time_s": round(t_sim, 2), "lap": lap_l[i], "lap_distance_m": ld,
                "total_distance_m": totd[i], "speed_kmh": round(v * 3.6, 2),
                "throttle_pct": thr[i], "brake_pct": brk[i],
                "bus_voltage_v": round(v_meas, 2), "bus_current_a": cur[i],
                "soc_pct": round(soc, 3), "cum_energy_kwh": round(cumE, 4),
                "g_lat": glat[i], "g_long": glong[i], "total_laps": sc.logged_laps,
            }
            if pedal:
                tel["driver_lift"] = pre
            out = step_fn(tel, dict(ctxs[ti])) or {}
            cue = 1 if int(out.get("lift_cue", 0)) > 0 else 0
            if cue:
                reasons[i] = str(out.get("cue_reason", "") or "")
        else:
            cue = 1 if cues[i] else 0

        # ---- displayed cue: chatter + lift-window F1 (test.py lines 237-254)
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

        # ---- applied action (the driver)
        cov = drv.post(i, cue)
        a = 1 if cov else 0
        if a != pre:
            pre_mismatch += 1
        for bid in cov:
            drv.blocks[bid]["app"] += 1

        # ---- physics on the applied action (test.py lines 256-297)
        ref_v = speed[i] / 3.6
        ref_p = pwr[i] if pwr[i] > 0.0 else 0.0
        if b > 1.0:
            v = ref_v
            p = 0.0
            de = 0.0
        elif a and thr[i] > 5.0:
            a_c = -(0.5 * RHO_AIR * CDA * (v ** 2) + f_roll + VEH_MASS_KG * G * (grade[ti] / 100.0)) / VEH_MASS_KG
            v = max(1.0, v + a_c * DT_S)
            p = 0.15
            de = (p * DT_S) / 3600.0
            rec_coast[i] = 1
            for bid in cov:
                drv.blocks[bid]["coast"] += 1
        else:
            v = 0.75 * v + 0.25 * ref_v
            deficit = max(0.0, ref_v - v)
            catch = min(12.0, (VEH_MASS_KG * v * deficit / DT_S) / 1000.0)
            p = min(P_DC_LIMIT_KW, ref_p + 0.15 * catch)
            de = dE[i] + (0.15 * catch * DT_S) / 3600.0

        ratio = max(0.75, min(1.10, v / max(1.0, ref_v)))
        t_sim += DT_S / ratio
        disc = max(0.0, voc ** 2 - 4.0 * r * (p * 1000.0))
        i_bus = (voc - math.sqrt(disc)) / (2.0 * r)
        v_term = voc - i_bus * r
        cumE += de
        soc -= (de / PACK_CAPACITY_KWH) * 100.0
        if v_term < min_v:
            min_v = v_term; min_v_row = i
        max_p = max(max_p, p)
        rec_cue[i] = cue; rec_app[i] = a; rec_volt[i] = v_term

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
    if step_fn is None:
        return st
    # ---- human diagnostics
    thr_a = np.asarray(thr); brk_a = np.asarray(brk)
    elig = (thr_a > 5.0) & (brk_a <= 1.0)
    B = drv.blocks
    prot = np.array([x in PROTECTIVE for x in reasons]) & (rec_cue == 1)
    prot_blocks = [k for k, bk in enumerate(B) if prot[bk["s"]:(bk["e"] if bk["e"] is not None else n - 1) + 1].any()]
    j = min_v_row
    st["human"] = dict(
        blocks=len(B), missed=sum(1 for bk in B if bk["missed"]),
        followed=sum(1 for bk in B if not bk["missed"] and bk["app"] > 0),
        effective=sum(1 for bk in B if not bk["missed"] and bk["coast"] > 0),
        disp_rows=int(rec_cue.sum()), app_rows=int(rec_app.sum()), both_rows=int((rec_cue & rec_app).sum()),
        disp_elig=int((rec_cue.astype(bool) & elig).sum()), coast_rows=int(rec_coast.sum()),
        disp_elig_applied=int((rec_cue.astype(bool) & elig & rec_app.astype(bool)).sum()),
        prot_rows=int((prot & elig).sum()), prot_rows_unapplied=int((prot & elig & (rec_app == 0)).sum()),
        prot_blocks=len(prot_blocks), prot_blocks_missed=sum(1 for k in prot_blocks if B[k]["missed"]),
        pre_mismatch=pre_mismatch,
        min_v_row=int(j), min_v_lap=int(lap_l[j]) if j >= 0 else -1,
        min_v_cue=int(rec_cue[j]) if j >= 0 else -1, min_v_app=int(rec_app[j]) if j >= 0 else -1,
        min_v_reason=reasons[j] if j >= 0 else "",
        reasons={k: int(sum(1 for x in reasons if x == k)) for k in sorted(set(reasons)) if k},
    )
    if record:
        st["rec"] = dict(cue=rec_cue, app=rec_app, coast=rec_coast, volt=rec_volt, reasons=reasons, blocks=B)
    return st


def baseline(sc, track, ocv=ocv_test):
    key = "_hbase_" + ocv.__name__
    b = getattr(sc, key, None)
    if b is None:
        b = run(sc, track, cues=[0] * sc.n, ocv=ocv)
        setattr(sc, key, b)
    return b


def score(st, base):
    """test.py evaluate_scenario lines 588-660, same rounding."""
    fails = []
    if st["norm_final_soc"] < MIN_SOC_RESERVE_PCT:
        fails.append("soc")
    if st["min_v"] < V_CUTOFF:
        fails.append("volt")
    if st["max_p_kw"] > P_DC_LIMIT_KW + 0.1:
        fails.append("power")
    dt = st["norm_time_s"] - base["norm_time_s"]
    if fails:
        pace = energy = chat = spat = 0.0
        bd = {"pace_45": 0.0, "energy_25": 0.0, "ergonomics_15": 0.0, "auto_subtotal_85": 0.0}
        total = 0.0
    else:
        pace = 45.0 * float(np.clip(1.0 - max(0.0, dt - 3.0) / 30.0, 0.0, 1.0))
        b = base["norm_final_soc"]; m = st["norm_final_soc"]
        eff = max(max(0.0, m - b), m if b >= 25.0 else 0.0)
        energy = 25.0 * float(np.clip(min(25.0, eff) / 25.0, 0.0, 1.0))
        chat = 8.0 * float(np.clip(1.0 - st["chatter_events"] / max(25.0, st["logged_laps"] * 8.0), 0.0, 1.0))
        spat = 7.0 * st["spatial_f1"]
        bd = {"pace_45": round(pace, 2), "energy_25": round(energy, 2), "ergonomics_15": round(chat + spat, 2),
              "auto_subtotal_85": round(pace + energy + chat + spat, 2)}
        total = bd["auto_subtotal_85"]
    official = dict(  # the rounded fields of test.py's ScenarioResult
        passed_gate=not fails, orig_time_s=round(base["norm_time_s"], 2), sim_time_s=round(st["norm_time_s"], 2),
        orig_final_soc_pct=round(base["norm_final_soc"], 2), final_soc_pct=round(st["norm_final_soc"], 2),
        orig_min_voltage_v=round(base["min_v"], 2), min_voltage_v=round(st["min_v"], 2), max_power_kw=round(st["max_p_kw"], 2),
        orig_energy_kwh=round(base["norm_energy_kwh"], 3), total_energy_kwh=round(st["norm_energy_kwh"], 3),
        chatter_events=st["chatter_events"], spatial_f1=round(st["spatial_f1"], 3), score_total=round(total, 2),
        score_breakdown=bd)
    total_raw = 0.0 if fails else pace + energy + chat + spat     # unrounded (as fastsim.score "total")
    return dict(total=total, total_raw=total_raw, pace=pace, energy=energy, chatter=chat, f1pts=spat, f1=st["spatial_f1"], events=st["chatter_events"],
                dt=dt, saved=st["norm_final_soc"] - base["norm_final_soc"], base_soc=base["norm_final_soc"],
                soc=st["norm_final_soc"], min_v=st["min_v"], max_p=st["max_p_kw"], fails=fails, official=official)


# ------------------------------------------------------------------ strategies
_NM = [0]


def _fresh_module(path):
    _NM[0] += 1
    sp = importlib.util.spec_from_file_location("hs_strat_%d_%d" % (os.getpid(), _NM[0]), path)
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


STRATS = {"sub": "team_submission.py", "v2": "human_dmv2_snapshot.py", "v2live": "driver_mode_v2.py"}


def make_strategy(name, sc):
    """Fresh strategy step function for one stint (test.py also loads the file fresh per stint)."""
    if name == "dme":
        import human_dm_edges as hde
        if sc.name not in hde.DME_P:
            raise KeyError("dm_edges has a tuned price only for %s" % list(hde.DME_P))
        return hde.make_step(dict(hde.DME_CFG, p=hde.DME_P[sc.name]), sc.logged_laps)[0]
    return _fresh_module(os.path.join(HERE, STRATS[name])).step


_PUB = {}
_TRACK = [None]


def track():
    if _TRACK[0] is None:
        _TRACK[0] = fs.load_track()
    return _TRACK[0]


def public():
    if not _PUB:
        for k, sc in enumerate(fs.load_public()):
            sc.sid = k
            _PUB[sc.name] = sc
    return _PUB


def generated(seed):
    import gen
    sc = gen.random_scenario(np.random.default_rng(seed), track(), kind=None, idx=seed)
    sc.sid = seed
    return sc


def evaluate(sc, strat, level, seed, pedal=False, gen_stint=False, levels=None, record=False):
    """Score one strategy on one stint under one human level and seed."""
    L = levels or load_levels()
    h = L[level] if isinstance(level, str) else level
    ocv = fs.ocv if gen_stint else ocv_test
    rng = np.random.default_rng([1 if gen_stint else 0, int(sc.sid), int(seed)])
    st = run(sc, track(), step_fn=make_strategy(strat, sc), human=h, rng=rng, pedal=pedal, ocv=ocv, record=record)
    r = score(st, baseline(sc, track(), ocv=ocv))
    r["human"] = st["human"]
    if record:
        r["rec"] = st["rec"]
    return r


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    pedal = "--pedal" in sys.argv
    if args and args[0] == "pub":
        strat, level = args[1], args[2]
        seed = int(args[3]) if len(args) > 3 else 0
        for name, sc in public().items():
            if strat == "dme" and name not in ("ds1_unmanaged", "ds5_time_optimal"):
                continue
            r = evaluate(sc, strat, level, seed, pedal=pedal)
            hm = r["human"]
            print("%-17s %-8s seed %d | %6.2f | pace %5.2f en %5.2f ch %4.2f f1 %4.2f | ev %4d | dt %+6.2f saved %5.2f | minV %6.2f | "
                  "blocks %d missed %d followed %d | %s" % (
                      name, level, seed, r["total"], r["pace"], r["energy"], r["chatter"], r["f1pts"], r["events"], r["dt"], r["saved"],
                      r["min_v"], hm["blocks"], hm["missed"], hm["followed"], ",".join(r["fails"]) or "PASS"))
    else:
        print(__doc__)
