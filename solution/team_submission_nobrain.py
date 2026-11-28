"""
BC Hacks FSAE EV — lift-and-coast strategy (standalone submission).

    step(telemetry, track) -> {"lift_cue": 0 | 1}

How it works
------------
1. PRICE RULE (when to lift).  On the approach to a chosen braking zone the cue
   switches on when the time left until the driver's brake point drops below

        T* = KAPPA * m * v^2 / (ETA * price * E_POINT)

   i.e. kinetic energy divided by a "price of energy" (seconds of lap time we
   are willing to pay per % of battery).  A low price gives long coasts, a
   high price short ones.  This is the co-state threshold rule of the racing
   optimal-control literature, written for this simulator.

2. BRAIN (what the price should be).  Once per lap a small neural network
   (weights embedded below, plain-Python forward pass) reads the state of the
   stint and outputs the price.  A deterministic guard overrides it when the
   projected finish would breach the 2 % SoC / 392 V gates.

3. SHIELD (what may never happen).  One cue pulse per zone pass (latched, so
   sensor noise cannot make it chatter), never while braking, never in a
   corner tighter than 40 m, and an emergency "derate" cue if the pack
   voltage is about to cross the cutoff.

No third-party imports: the file runs on a bare Python 3.9+.
"""
import math

# ----------------------------------------------------------------------------
# Constants (vehicle + track)
# ----------------------------------------------------------------------------
DT = 0.10
MASS = 295.0
RHO, CDA, CRR, GRAV = 1.225, 1.15, 0.015, 9.81
PACK_KWH = 5.04
E_POINT_J = PACK_KWH * 3.6e6 / 100.0      # joules per 1 % SoC
ETA = 0.92                                # battery -> wheel efficiency seen in the logs
V_CUTOFF = 392.0
LAP_LEN = 993.85
TOTAL_LAPS_NOMINAL = 22

# Braking-zone start positions of track.csv (metres into the lap)
ZONE_STARTS = [28, 96, 132, 235, 270, 348, 425, 484, 559, 677, 698, 772, 849, 858, 925]
# One zone per chatter segment (three per lap), each with a straight, >40 m radius approach
PRIMARY = (1, 3, 12)                      # 96 m, 235 m, 849 m
# Extra zones, switched on in this order only when the energy need is large
ESCALATION = (6, 8, 0, 14, 9, 11, 4)      # 425, 559, 28, 925, 677, 772, 270
# Metres of straight (corner radius >= 40 m) immediately before each zone start.
# A cue only starts inside this stretch, so a corner can never cut a pulse short.
CLEAN_M = [22, 35, 0, 39, 11, 0, 58, 3, 36, 17, 0, 13, 33, 0, 20]
SOC_TARGET = 2.8                          # finish-SoC the guard protects (gate is 2.0)
B_FLOOR = -7.0                           # lowest physically possible no-cue finish SoC (from 100 %)
PRICE_MIN = 0.30                          # below this the primary pulses are already as long as the straights allow

CONFIG = {
    "price": 1.5,            # used when no brain weights are loaded / override
    "price_override": None,  # set to a number to bypass the brain (experiments)
    "n_extra": 0,            # extra zones beyond PRIMARY (experiments / guard)
    "kappa": 0.67,
    "t_max": 2.6,            # longest paid coast, seconds
    "free_t_max": 3.0,       # start a free cue (driver already off throttle) this early at most
    "radius_min": 40.0,
    "v_guard_margin": 4.0,   # volts above cutoff at which the derate cue fires
    "use_brain": True,
    "guard": True,           # deterministic SoC gate guard
    "log_features": False,
}

_OCV_X = (0.00, 0.05, 0.15, 0.50, 0.85, 1.00)
_OCV_Y = (392.0, 448.0, 476.0, 508.0, 556.0, 588.0)


def ocv(soc_pct):
    s = soc_pct / 100.0
    if s <= 0.0:
        return 392.0
    if s >= 1.0:
        return 588.0
    for j in range(1, 6):
        if s <= _OCV_X[j]:
            return _OCV_Y[j - 1] + (_OCV_Y[j] - _OCV_Y[j - 1]) * (s - _OCV_X[j - 1]) / (_OCV_X[j] - _OCV_X[j - 1])
    return 588.0


def soc_for_ocv(v):
    """Inverse of ocv()."""
    if v <= 392.0:
        return 0.0
    if v >= 588.0:
        return 100.0
    for j in range(1, 6):
        if v <= _OCV_Y[j]:
            return 100.0 * (_OCV_X[j - 1] + (_OCV_X[j] - _OCV_X[j - 1]) * (v - _OCV_Y[j - 1]) / (_OCV_Y[j] - _OCV_Y[j - 1]))
    return 100.0


def nearest_zone(pos):
    """Index of the braking zone whose start is nearest to lap position `pos`."""
    pos %= LAP_LEN
    best, bd = -1, 1e9
    for k, s in enumerate(ZONE_STARTS):
        d = abs(pos - s)
        if d > LAP_LEN / 2:
            d = LAP_LEN - d
        if d < bd:
            best, bd = k, d
    return best, bd


# ----------------------------------------------------------------------------
# Brain weights (filled in by train_brain.py; None -> fixed CONFIG["price"])
# ----------------------------------------------------------------------------
BRAIN = None
# <<BRAIN_WEIGHTS>>


def _mlp(x, net):
    h = x
    nl = len(net["W"])
    for li in range(nl):
        W, b = net["W"][li], net["b"][li]
        o = []
        for r in range(len(b)):
            s = b[r]
            row = W[r]
            for c in range(len(h)):
                s += row[c] * h[c]
            if li < nl - 1 and s < 0.0:
                s = 0.0
            o.append(s)
        h = o
    return h


class Policy:
    def __init__(self):
        self.tick = 0
        self.cue = 0
        self.target = -1          # zone we are approaching
        self.fired = False        # pulse already used on this pass
        self.guard_on = False
        self.price = CONFIG["price"]
        self.n_extra = CONFIG["n_extra"]
        self.active = set(PRIMARY)
        self.b_off = {}           # learned: metres before zone start where the driver brakes
        self.lap = None
        self.lap_idx = 0          # laps started (1-based)
        self.r_est = 0.5
        self.r_n = 0
        # bookkeeping of the "what if we never cued" run
        self.saved_kwh = 0.0      # energy our coasting has saved so far
        self.saved_at_lap = 0.0
        self.gain_a = 0.5         # learned: % SoC saved per lap ~= gain_a / price (primary zones)
        self.e_logged = 0.0       # energy the logged car used so far (kWh, estimated)
        self.cal_num = 0.0        # online calibration of the power sensor:
        self.cal_den = 0.0        #   observed energy / predicted energy over the last ~10 s
        self.k_pow = 1.0
        self.calf_num = 0.0       # fast copy of the same calibration (~0.6 s window)
        self.calf_den = 0.0
        self.k_fast = 1.0
        self.ticks_in_lap = 0
        self.prev_p_raw = 0.0
        self.prev_cum = None
        self.prev_cur = 0.0
        self.r_now = 0.5
        self.n_derate = 0         # steps where the voltage shield forced a lift
        self.b_floor = -8.0       # lowest no-cue finish SoC that is physically possible
        self.guard_active = False
        self.dt_lost = 0.0        # time our coasting has cost so far
        self.vb = None            # shadow speed of the no-cue run
        self.prev_v = None
        self.prev_totd = None
        self.prev_coast = False
        self.prev_brk = 0.0
        self.prev_ref = None
        self.lap_E0 = 0.0         # baseline-equivalent energy at start of current lap
        self.lap_hist = []        # per finished lap: dict of features
        self.cur = self._new_lap_acc()
        self.e_base = 0.0
        self.soc0 = None
        self.p_peak = 0.0         # recent peak power demand
        self.total_laps = TOTAL_LAPS_NOMINAL
        self.log = []             # (lap, price, n_extra) decisions, for debugging / HMI
        self.feat_log = []        # brain inputs at each lap start (used to build training data)

    @staticmethod
    def _new_lap_acc():
        return {"n": 0, "thr_on": 0, "win": 0, "win_free": 0, "p_sum": 0.0, "p_max": 0.0,
                "coast": 0, "thr_sum": 0.0}

    # ------------------------------------------------------------------ brain
    def _features(self, tel):
        """State of the stint at a lap boundary (inputs of the brain)."""
        h = self.lap_hist
        n = len(h)
        laps_left = max(0.0, self.total_laps - ((self.lap or 1) - 1))
        last = h[-1] if n else None
        e_last = last["e"] if last else 0.0
        e_mean = sum(x["e"] for x in h) / n if n else 0.0
        e_max = max((x["e"] for x in h), default=0.0)
        e_min = min((x["e"] for x in h), default=0.0)
        e3 = sum(x["e"] for x in h[-3:]) / min(3, n) if n else 0.0
        base_soc_now = (self.soc0 if self.soc0 is not None else 100.0) - self.e_base / PACK_KWH * 100.0
        return [
            ((self.lap or 1) - 1) / 22.0,
            laps_left / 22.0,
            tel["soc_pct"] / 100.0,
            base_soc_now / 100.0,
            e_last / 0.3, e3 / 0.3, e_mean / 0.3, e_max / 0.3, e_min / 0.3,
            (last["free_frac"] if last else 0.0),
            (last["thr_frac"] if last else 0.0),
            (last["p_max"] / 60.0 if last else 0.0),
            self.r_est / 0.5 - 1.0,
            self.saved_kwh / PACK_KWH * 100.0 / 25.0,
            self.dt_lost / 3.0,
            # naive projections of the no-cue finish
            (base_soc_now - laps_left * e_last / PACK_KWH * 100.0) / 100.0,
            (base_soc_now - laps_left * e_mean / PACK_KWH * 100.0) / 100.0,
            (base_soc_now - laps_left * e_max / PACK_KWH * 100.0) / 100.0,
        ]

    def _plan(self, tel):
        """Called at each lap start: choose price and number of active zones."""
        ov = CONFIG["price_override"]
        cfg_guard = CONFIG["guard"]
        if CONFIG["log_features"]:
            self.feat_log.append(self._features(tel))
        n_extra = CONFIG["n_extra"]
        price = CONFIG["price"]
        if ov is not None:
            price = ov
        elif BRAIN is not None and CONFIG["use_brain"]:
            x = self._features(tel)
            mu, sd = BRAIN["mu"], BRAIN["sd"]
            xs = [(x[k] - mu[k]) / sd[k] for k in range(len(x))]
            out = _mlp(xs, BRAIN)
            price = math.exp(max(-3.0, min(3.0, out[0])))
        if cfg_guard:
            price, n_extra = self._guard(tel, price, n_extra)
        self.price = max(0.05, price)
        self.n_extra = int(n_extra)
        self.active = set(PRIMARY) | set(ESCALATION[: self.n_extra])
        self.log.append((self.lap_idx, round(self.price, 3), self.n_extra))

    def _guard(self, tel, price, n_extra):
        """Deterministic gate guard: if a pessimistic projection of the finish
        (driver keeps consuming like the worst recent lap, we stop saving)
        ends below SOC_TARGET, force the price low enough to close the gap."""
        h = self.lap_hist
        self.guard_active = False
        if not h:
            return price, n_extra
        last = h[-1]
        # learn how much one unit of 1/price saves per lap with the zones in use
        if last["saved_pct"] > 0.02:
            a_obs = last["saved_pct"] * last["price"] * 3.0 / (3.0 + last["n_extra"])
            self.gain_a += 0.5 * (a_obs - self.gain_a)
        laps_left = self.total_laps - (self.lap - 1)
        if laps_left <= 0:
            return price, n_extra
        e_pess = max(last["e"], sum(x["e"] for x in h[-3:]) / len(h[-3:]))
        saved_pct = self.saved_kwh / PACK_KWH * 100.0
        base_now = self.soc0 - self.e_base / PACK_KWH * 100.0
        # The logged car cannot have used more than its own pack, so the no-cue
        # finish is bounded below (public data: logged pack ~4.7-4.8 kWh plus the
        # simulator's ~0.6 kWh catch-up overhead -> about -7 % SoC at worst).
        self.b_floor = B_FLOOR + (self.soc0 - 100.0)
        b_pess = max(self.b_floor, base_now - laps_left * e_pess / PACK_KWH * 100.0)
        self.b_pess = b_pess
        need = SOC_TARGET - (b_pess + saved_pct)
        if need <= 0:
            return price, n_extra
        need_lap = need / laps_left
        a = max(0.15, self.gain_a)
        p_need = a * (3.0 + n_extra) / 3.0 / need_lap
        if p_need < price:
            self.guard_active = True
            price = p_need
            while price < PRICE_MIN and n_extra < len(ESCALATION):
                n_extra += 1
                price = a * (3.0 + n_extra) / 3.0 / need_lap
            price = max(PRICE_MIN * 0.5, price)
        return price, n_extra

    # ------------------------------------------------------------------- step
    def step(self, tel, trk):
        cfg = CONFIG
        self.tick += 1
        lap = tel.get("lap", 1)
        lapd = tel.get("lap_distance_m", 0.0) or 0.0
        v = max(1.0, (tel.get("speed_kmh", 0.0) or 0.0) / 3.6)
        thr = tel.get("throttle_pct", 0.0) or 0.0
        brk = tel.get("brake_pct", 0.0) or 0.0
        soc = tel.get("soc_pct", 50.0)
        cur = tel.get("bus_current_a", 0.0) or 0.0
        vbus = tel.get("bus_voltage_v", 500.0) or 500.0
        totd = tel.get("total_distance_m", 0.0) or 0.0
        dnb = trk.get("dist_to_next_brake_m", 999.0)
        radius = trk.get("corner_radius_m", 9999.0)
        in_bz = trk.get("braking_zone", 0)
        grade = trk.get("grade_pct", 0.0) or 0.0
        if self.soc0 is None:
            self.soc0 = soc
            self.total_laps = tel.get("total_laps", TOTAL_LAPS_NOMINAL) or TOTAL_LAPS_NOMINAL
            self.e_base = tel.get("cum_energy_kwh", 0.0) or 0.0

        # ---- sensors derived from telemetry
        acur = abs(cur)
        voc = ocv(soc)
        if acur > 40.0 and vbus > 351.0:
            r_now = (voc - vbus) / acur
            if 0.2 < r_now < 1.5:
                self.r_n += 1
                a = 0.05 if self.r_n > 20 else 1.0 / self.r_n
                self.r_est += a * (r_now - self.r_est)
        if acur > 40.0 and vbus > 351.0:
            rn = (voc - vbus) / acur
            if 0.2 < rn < 1.5:
                self.r_now = rn
        # Power the driver is asking for: logged current x an estimate of the
        # logged voltage, rescaled by k_pow, which is learned online from the
        # energy the simulator actually booked on recent steps.
        p_raw = max(0.0, cur) * max(350.0, voc - 0.42 * acur) / 1000.0
        cum = tel.get("cum_energy_kwh", 0.0) or 0.0
        if (self.prev_cum is not None and not self.prev_coast and self.prev_brk <= 1.0
                and self.prev_cur > 20.0 and self.prev_v is not None):
            ref_p = (v - 0.75 * self.prev_v) / 0.25
            catch = MASS * v * max(0.0, ref_p - v) / DT / 1000.0
            if catch > 12.0:
                catch = 12.0
            obs = (cum - self.prev_cum) - 0.15 * catch * DT / 3600.0
            self.cal_num = 0.99 * self.cal_num + obs
            self.cal_den = 0.99 * self.cal_den + self.prev_p_raw * DT / 3600.0
            if self.cal_den > 0.01:
                self.k_pow = min(1.35, max(0.65, self.cal_num / self.cal_den))
            self.calf_num = 0.85 * self.calf_num + obs
            self.calf_den = 0.85 * self.calf_den + self.prev_p_raw * DT / 3600.0
            if self.calf_den > 0.002:
                self.k_fast = min(1.5, max(0.65, self.calf_num / self.calf_den))
        self.prev_cum = cum
        self.prev_p_raw = p_raw
        self.prev_cur = cur
        p_ref = min(75.0, p_raw * self.k_pow)
        self.e_logged += p_ref * DT / 3600.0

        # ---- bookkeeping of the previous step (what did our cue change?)
        ref_prev = None
        if self.prev_v is not None:
            if self.prev_brk > 1.0:
                ref_prev = v
                self.vb = v
            elif self.prev_coast:
                ref_prev = (totd - self.prev_totd) / DT if self.prev_totd is not None else v
                if ref_prev < 1.0:
                    ref_prev = self.prev_ref or v
            else:
                ref_prev = (v - 0.75 * self.prev_v) / 0.25
            if self.vb is not None and self.prev_brk <= 1.0:
                vb_new = 0.75 * self.vb + 0.25 * ref_prev
                rv = max(1.0, ref_prev)
                ra = min(1.10, max(0.75, v / rv))
                rb = min(1.10, max(0.75, vb_new / rv))
                self.dt_lost += DT / ra - DT / rb
                self.vb = vb_new
                if abs(self.vb - v) < 0.01 and not self.prev_coast:
                    self.vb = v
            elif self.vb is None:
                self.vb = v
            self.prev_ref = ref_prev
        else:
            self.vb = v

        # ---- lap bookkeeping + planning
        if self.lap is None or lap != self.lap:
            e_now = (tel.get("cum_energy_kwh", 0.0) or 0.0) + self.saved_kwh
            if self.lap is not None:
                c = self.cur
                n = max(1, c["n"])
                self.lap_hist.append({
                    "e": e_now - self.lap_E0,
                    "saved_pct": (self.saved_kwh - self.saved_at_lap) / PACK_KWH * 100.0,
                    "price": self.price, "n_extra": self.n_extra,
                    "free_frac": c["win_free"] / max(1, c["win"]),
                    "thr_frac": c["thr_on"] / n,
                    "p_max": c["p_max"],
                    "p_mean": c["p_sum"] / n,
                })
            self.lap_E0 = e_now
            self.saved_at_lap = self.saved_kwh
            self.e_base = e_now
            self.cur = self._new_lap_acc()
            self.lap = lap
            self.lap_idx += 1
            self.ticks_in_lap = 0
            self._plan(tel)
        self.e_base = (tel.get("cum_energy_kwh", 0.0) or 0.0) + self.saved_kwh
        self.ticks_in_lap += 1
        c = self.cur
        c["n"] += 1
        if thr > 5.0:
            c["thr_on"] += 1
        if 10.0 <= dnb <= 85.0 and brk == 0:
            c["win"] += 1
            if thr <= 5.0:
                c["win_free"] += 1
        c["p_sum"] += p_ref
        if p_ref > c["p_max"]:
            c["p_max"] = p_ref

        # ---- which zone are we approaching?
        tgt, miss = nearest_zone(lapd + dnb)
        if miss > 6.0:
            tgt = -1
        if tgt != self.target:
            self.target = tgt
            self.fired = False
            if self.cue:
                self.cue = 0
        # learn where the driver actually brakes for this zone
        if brk > 0 and self.prev_brk <= 0 and tgt >= 0 and dnb < 30.0 and not in_bz:
            old = self.b_off.get(tgt)
            self.b_off[tgt] = dnb if old is None else 0.7 * old + 0.3 * dnb

        # ---- price rule with latch
        if self.cue:
            if brk > 0 or radius < cfg["radius_min"] or in_bz:
                self.cue = 0
                self.fired = True
        elif (tgt in self.active and not self.fired and brk <= 0 and not in_bz
              and radius >= cfg["radius_min"] and 0.0 < dnb <= CLEAN_M[tgt]):
            t_brake = max(0.0, dnb - self.b_off.get(tgt, 1.0)) / v
            t_star = cfg["kappa"] * MASS * v * v / (ETA * self.price * E_POINT_J)
            if t_star > cfg["t_max"]:
                t_star = cfg["t_max"]
            if t_brake <= t_star + 0.5 * DT and (thr > 5.0 or t_brake <= cfg["free_t_max"]):
                self.cue = 1
            elif thr <= 5.0 and t_brake <= cfg["free_t_max"] and dnb <= 85.0:
                self.cue = 1          # driver already lifted: the cue costs nothing

        out = self.cue

        # ---- shield: voltage derate (overrides everything except braking)
        self.guard_on = False
        if brk <= 1.0 and thr > 5.0 and not out:
            r = max(self.r_est, self.r_now) * 1.02
            # Hard upper bound on the logged power: logged voltage cannot exceed
            # a full pack minus its own sag.
            p_ub = max(0.0, cur) * (588.0 - 0.42 * acur) / 1000.0
            k = max(self.k_pow, self.k_fast)
            # Right after a lap change, or when the fast and slow calibrations
            # disagree, the logged voltage may have jumped (stitched phases):
            # allow for 10 % more power than calibrated.
            risky = self.ticks_in_lap < 25 or abs(self.k_fast - self.k_pow) > 0.03 * self.k_pow
            p_s = p_raw * k * (1.10 if risky else 1.04)
            if p_s > p_ub:
                p_s = p_ub
            p_w = min(75.0, p_s + 1.8) * 1000.0
            disc = voc * voc - 4.0 * r * p_w
            v_pred = voc - (voc - math.sqrt(disc)) / 2.0 if disc > 0 else 0.0
            if v_pred < V_CUTOFF + cfg["v_guard_margin"]:
                out = 1
                self.guard_on = True
                self.n_derate += 1

        # ---- account for what this step's cue does
        coasting = bool(out) and thr > 5.0 and brk <= 1.0
        if coasting:
            self.saved_kwh += max(0.0, p_ref - 0.15) * DT / 3600.0
            c["coast"] += 1
        self.prev_coast = coasting
        self.prev_v = v
        self.prev_totd = totd
        self.prev_brk = brk
        return {"lift_cue": int(out)}


_POLICY = Policy()


def step(telemetry, track):
    return _POLICY.step(telemetry, track)
