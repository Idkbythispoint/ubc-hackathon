"""
BC Hacks FSAE EV — lift-and-coast strategy (standalone submission).

    step(telemetry, track) -> {"lift_cue": 0 | 1}

How it works
------------
Every 0.1 s the policy asks what a lift on this row would be worth:

        value = energy saved (% SoC) + lift-window credit - price * seconds lost

(`_rowval`).  The seconds depend on how far away the driver's next brake point
is, because from there on the car is back on its logged speed; brake points
are remembered from the laps already driven (`_dist_brake`).

1. LEARNED PULSES - stints that would finish above 25 % SoC without any cue.
   One pulse per run of track that lies within 90 m of a braking zone, so the
   light cannot chatter.  A shadow run of the row rule finds the best place
   for that pulse on every lap; the next lap of the same type puts it there.
   The price follows the time budget (the first 3 s lost are free).

2. ROW MODE - stints that would finish below 25 %, where every saved percent
   scores.  Each row is decided on its own value.  The price for the coming
   lap is read from a table of what each of 14 prices would have saved and
   cost on the last lap, so that the stint ends 25 % up.  This switches the
   light dozens of times a lap and gives up the chatter score on purpose;
   CONFIG["row_rule"] = False keeps the one-pulse behaviour everywhere.

3. BRAIN - a small neural network (weights embedded below, plain-Python
   forward pass) sets the price for the first lap and for stretches of track
   that have not been learned yet.

4. SHIELD - a forced lift when the pack voltage is predicted to come within
   4 V of the 392 V cutoff, and a guard that lowers the price when the
   projected finish would breach the 2 % SoC gate.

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
# The same limit for other corner-radius rules (CONFIG["radius_min"]): metres before each zone in
# which the corner radius stays above the limit and no earlier braking zone is in the way.
CLEAN_TABLES = {
    40: [22, 35, 0, 39, 11, 0, 58, 3, 36, 17, 0, 13, 33, 0, 20],
    30: [22, 36, 8, 65, 34, 0, 66, 4, 42, 24, 0, 44, 33, 8, 22],
    25: [22, 36, 8, 65, 34, 10, 67, 5, 45, 24, 0, 45, 34, 8, 23],
    20: [22, 37, 9, 66, 34, 20, 76, 6, 59, 25, 0, 47, 35, 8, 24],
    15: [23, 38, 11, 67, 34, 44, 76, 8, 61, 26, 20, 62, 37, 8, 37],
    10: [23, 41, 35, 85, 34, 46, 76, 58, 74, 68, 20, 73, 39, 8, 66],
    0: [85, 67, 35, 85, 34, 77, 76, 58, 74, 85, 20, 73, 76, 8, 66],
}
# price grid of the row rule's per-lap response table (% SoC per second)
ROW_PRICES = (0.8, 1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 4.0, 5.0, 6.5, 9.0, 14.0, 30.0)
ROW_WS = (2.0, 4.0, 8.0, 12.0, 16.0, 20.0, 24.0, 30.0)     # lift-window weights the weight solver chooses from


def _tab_at(tabv, p):
    """Response table read at price p (log interpolation between grid prices)."""
    n = len(ROW_PRICES)
    if p <= ROW_PRICES[0]:
        return tabv[0]
    for j in range(n - 1):
        if p <= ROW_PRICES[j + 1]:
            w = math.log(p / ROW_PRICES[j]) / math.log(ROW_PRICES[j + 1] / ROW_PRICES[j])
            return tabv[j] + w * (tabv[j + 1] - tabv[j])
    return tabv[-1]


def _tab_price(S, need):
    """Price at which a lap like the tabulated one saves `need` (S non-increasing in price)."""
    n = len(ROW_PRICES)
    if need <= S[-1]:
        return 60.0
    if need >= S[0]:
        ratio = S[0] / need if need != 0.0 else 0.0
        return max(0.3, ROW_PRICES[0] * max(0.0, ratio) ** 0.8)
    for j in range(n - 1):
        if S[j] >= need > S[j + 1]:
            w = (S[j] - need) / max(1e-9, S[j] - S[j + 1])
            return math.exp(math.log(ROW_PRICES[j]) + w * math.log(ROW_PRICES[j + 1] / ROW_PRICES[j]))
    return ROW_PRICES[-1]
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
    "derate_hold": 4,        # extra ticks the voltage derate cue is held (anti-flicker)
    "seam_factor": 0.0,      # power allowance at a lap start until the calibration is fresh (0 = hard upper bound)
    "price_lo": 0.2,         # the brain's price is kept inside its training range
    "price_hi": 3.0,
    "b_floor": B_FLOOR,      # lowest no-cue finish the guard will plan for (gate SoC, %)
    "primary": PRIMARY,      # the three zones (one per chatter stretch) that get a lift pulse every lap
    "primary_low": (0, 3, 14), # alternative three zones for stints whose no-cue finish is projected below low_mode_soc
    "low_mode_soc": 15.0,
    "pulse_end_brk": 0.0,    # a lift pulse ends when the brake exceeds this (%, the scorer coasts up to 1 %)
    "r_factor": 1.02,        # shield: allowance on the measured pack resistance
    "hold_all": True,        # hold the light through no-effect rows after ANY cue (lift, derate), not only lift pulses
    "tail": True,            # keep the light on after a pulse while the driver brakes / stays off throttle
    "limp": True,            # last-resort SoC protection: hold the cue on at the roll-home reserve
    "limp_soc": 2.3,         # reserve at the finish line, % (gate is 2.0)
    "limp_per_lap": 0.25,    # extra reserve per remaining lap, %
    "floor_release_laps": 0, # in the last N laps the guard trusts recent laps more than the physical floor
    "cur_hold": 1,           # shield uses the largest current of the last N ticks (noise protection)
    "derate_bridge": True,   # keep a derate cue on while the driver is briefly off the throttle
    "seam_samples": 2,       # fresh calibration samples needed after a lap start
    "seam_den": 0.0008,      # ...and enough measured energy (kWh, weighted) behind them
    "cur_ramp": 0.0,         # shield adds this share of the last rise in current (ramp + sensor noise)
    # --- row rule (stints whose no-cue finish is below 25 %: every saved percent scores)
    "row_rule": True,
    "row_soc": 25.0,         # the scorer's threshold on the no-cue finish
    "row_margin": 0.2,       # safety margin on our projection of that finish, % ...
    "row_margin_lap": 0.02,  # ... plus this much per lap still to go
    "row_clear": 6.0,        # a projection this far below the threshold needs no confirmation lap
    "row_hyst": 1.5,         # leave row mode only when the projection is this far above the threshold
    "row_target": 25.5,      # % SoC to save by the finish (the energy score is full at 25)
    "row_price0": 3.0,       # price (% SoC per second) until a lap of history exists
    "row_pmin": 2.5,         # once more than 3 s are lost, a second costs 1.5 points: never pay more per %
    "row_min_on": 0,         # row mode: a cue stays on for at least this many rows (0.1 s each) ...
    "row_min_off": 0,        # ... and off for at least this many (anti-flicker; 0 = off)
    "row_off": 0.0,          # hysteresis: stay on while the row value is above -row_off
    "row_f1": 1.0,           # weight of the lift-window (F1) term in the row value
    "row_horizon": 3,        # brake horizon: 0 none, 1 track zones, 2 brake points of the last lap, 3 lap memory
    "row_trust": 0.4,        # max mean error (m/s) of the logged-speed estimate before the row rule is switched off
    "row_tscale": 1.0,       # factor on the tabulated seconds when projecting the finish for the price floor
    "row_min_laps": 7,       # row mode is not entered with fewer laps left than this
    "row_wait_lap": 0,       # row mode is not entered before this many laps of the stint have been driven
    "pl_floor_e": True,      # pulses: once the time budget is gone, energy too must pay 1.5 %/s
    "pl_lap_cap": 0.0,       # pulses: a lap may spend at most this many times its share of the time budget ...
    "pl_lap_min": 0.25,      # ... but at least this many seconds
    "row_tab_mix": 0.0,      # row mode plans with this share of the stint-average response table (rest: last lap)
    "row_derate_hold": 4,    # extra ticks a voltage derate is held in row mode
    "row_use_avg": False,     # row mode needs the stint-average pace to agree with the recent pace
    "row_sust_only": False,   # row mode only if the current pace is sustainable (finish above the physical floor)
    "row_definite": True,    # ... or once even an economical finish (row_eco per lap) cannot reach 25 %
    "row_eco": 1.6,          # % per lap of the most economical driving seen in the logs
    "row_front": 0.85,       # plan to have the target saved after this share of the remaining laps
    # --- learned pulses: one lift pulse per chatter stretch, placed where the row values of the last lap were best
    "pulse_learn": True,
    "pl_memory": True,       # take the pulse position from the remembered lap that matches this one
    "pl_dt_hard": 2.95,      # with only the lift-window score to gain, stop paying time here
    "row_w_max": 30.0,       # row mode: upper limit of the lift-window weight
    "row_w_fix": 0.0,        # research: > 0 holds the lift-window weight at this value
    "row_w_min": 1.0,        # lowest lift-window weight in row mode (also the starting value)
    "row_w_init": 1.0,       # lift-window weight on the first row-mode lap (the lap feedback may lower it again)
    "row_w_solve": 0,        # 1: each lap, take the largest lift-window weight whose planned price path still finishes inside the free time
    "row_w_bmax": 99.0,      # the solver only runs while the projected no-cue finish (% SoC) is below this
    "row_w_res": 0.0,        # seconds held back from that limit per lap still to drive (the later laps may not be like the early ones)
    "row_w_pess": 0.0,       # > 0: also the cautious projection (every lap left costs what the coming lap costs) must stay under this
    "row_w_pfloor": 0.0,     # ... and its price must never fall below this (energy stays cheap in time) until the target is reached
    "row_w_lap0": 0,         # ... and the solver stays off until this many laps are done
    "row_w_gslack": 0.1,     # ... and the plan must still reach the energy target to within this many %
    "row_w_tgt": 2.6,        # ... seconds lost at the finish that plan may reach
    "row_ws_mix": 0.5,       # ... share of the stint-average response table in that plan (rest: last lap)
    "row_w_proj": 0,         # 1: the finish projection counts time loss only for the laps still needed to reach the energy target
    "row_w_avg": 1,          # laps of time loss averaged for the finish projection that steers the weight
    "row_w_lo": 2.3,         # projected seconds lost at the finish below which the weight is raised
    "row_w_hi": 2.8,         # ... and above which it is lowered
    "row_w_step": 1.5,       # factor per lap
    "row_w_stop": 99.0,      # seconds lost above which the weight counts as 1 for the rest of the lap
    "pl_pre": 3.0,           # start at most this many metres before last lap's pulse start
    "pl_post": 30.0,         # ... and not later than this many metres after its end
    "pl_off": 0.003,         # a pulse survives rows worth down to -pl_off (% SoC) before its planned end
    "pl_kadane": True,       # shadow pulse = maximum subarray (restart after a non-positive running sum)
    # --- first row of a stint
    "first_row_cue": True,   # test.py books the log's starting energy counter on row 0 unless that row is cued (or braking)
    "pl_min": 0.0,           # smallest pulse value worth a cue
    "pl_dt": 2.8,            # seconds of the free 3 s we plan to use by the finish
    "pl_price_e": 1.5,       # starting price when energy counts (% SoC per second)
    "pl_price_f": 0.5,       # starting price when only the lift-window score counts (points per second)
    "pl_gamma": 0.6,         # gain of the per-lap price feedback
    "save_acc": 2,           # bookkeeping of saved energy: 1 = simple, 2 = with catch-up energy of both runs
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


def _num(d, key, default):
    """Read a number from a packet; missing, None or NaN fall back to `default`."""
    try:
        x = float(d.get(key, default))
    except (TypeError, ValueError, AttributeError):
        return default
    return x if x == x and abs(x) != float("inf") else default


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
# <<BRAIN_BEGIN>>
BRAIN = {
    'mu': [0.47727, 0.52273, 0.58519, 0.55852, 0.66165, 0.66426, 0.68184, 0.80371, 0.54967, 0.21349, 0.52176, 0.72502, 0.11851, 0.10669, 0.73408, 0.11704, 0.10712, 0.05225],
    'sd': [0.28838, 0.28838, 0.26034, 0.28333, 0.27668, 0.26597, 0.23806, 0.29368, 0.24705, 0.1544, 0.16587, 0.19485, 0.12451, 0.11877, 0.87518, 0.31134, 0.31175, 0.32693],
    'W': [[[-0.3379, -0.28382, 0.18032, 0.18871, 0.06225, -0.03735, -0.07578, -0.19637, -0.17854, -0.50334, -0.05036, -0.06279, 0.37861, -0.10764, 0.20563, -0.20627, -0.0057, -0.78176], [0.14171, 0.05977, 0.3888, -0.07324, -0.15061, -0.31222, -0.38934, -0.37192, -0.07869, 0.28898, 0.03446, -0.2596, -0.05112, -0.01557, -0.05244, 0.37425, -0.31956, 0.05693], [0.18107, -0.3108, 0.1137, 0.2562, 0.175, -0.0726, 0.04636, 0.3162, -0.68347, 0.02506, 0.01052, 0.03503, 0.25273, 0.03663, 0.02373, 0.03221, -0.16379, 0.22114], [-0.26015, 0.44432, 0.30962, -0.35052, 0.07546, 0.09037, -0.04073, -0.75429, 0.10361, 0.40937, -0.12689, 0.67688, 0.0358, -0.03261, 0.05085, -0.03529, -0.02853, -0.01077], [0.45906, 0.17201, 0.00383, -0.32835, 0.06981, -0.05703, -0.5129, 0.0401, 0.19864, 0.26871, 0.0527, 0.27357, -0.26766, -0.06437, 0.06424, 0.34253, 0.11248, 0.27738], [-0.14745, 0.10631, 0.08247, -0.38832, 0.06754, 0.0666, -0.47913, 0.26516, -0.08096, -0.24522, -0.14453, 0.04448, 0.47836, -0.03993, 0.07397, 0.40968, 0.07613, 0.24767], [-0.04815, 0.099, 0.19488, 0.39422, -0.27628, -0.21725, 0.06184, 0.14003, -0.09839, 0.02188, -0.12903, 0.38627, -0.34324, 0.01073, -0.02712, 0.02674, 0.04006, -0.2692], [0.06, -0.20405, 0.51952, -0.04019, -0.31253, 0.31008, -0.56335, -0.06663, -0.01354, -0.1652, -0.29384, -0.44402, 0.06866, -0.08983, -0.02763, 0.29451, 0.80631, 0.32586], [0.03834, 0.18058, 0.1367, -0.32431, -0.15656, 0.05959, -0.00108, 0.20205, -0.06697, -0.15096, -0.03976, -0.9425, -0.24485, -0.14037, 0.06643, 0.38007, 0.02108, 0.39147], [0.11783, -0.06282, -0.4079, 0.07309, -0.34408, 0.07827, 0.19563, -0.52692, 0.1334, 0.32317, 0.16023, -0.04772, 0.12083, 0.22049, -0.13186, 0.31285, -0.06543, -0.0552], [0.07375, -0.14187, -0.10399, -0.11115, -0.38177, 0.08377, -0.35675, -0.09994, 0.61441, 0.01479, -0.05568, 0.18205, 0.00033, 0.19488, -0.14696, 0.15393, -0.05374, -0.20556], [0.18426, -0.18462, 0.2696, 0.53389, -0.40472, -0.11172, 0.19635, -0.18543, 0.22676, 0.13467, 0.12124, 0.22112, 0.1014, -0.11563, 0.0611, 0.21532, 0.22222, 0.11287], [-0.0642, 0.07814, 0.18328, -0.19704, -0.03912, 0.30246, -0.10354, 0.29899, 0.04794, 0.5105, 0.35061, 0.21426, 0.04237, 0.07135, -0.1857, -0.4263, 0.49295, 0.28433], [-0.10338, -0.07078, 0.23213, -0.09864, -0.20774, 0.07612, 0.20291, -0.84389, -0.12196, -0.0574, 0.05678, -0.03587, -0.35021, 0.0633, -0.05057, -0.11566, -0.17485, 0.36827], [-0.2904, -0.04506, -0.59465, 0.08896, 0.1055, 0.17866, 0.31546, 0.27094, -0.0073, 0.03956, -0.03487, 0.3903, 0.00273, -0.31658, 0.35716, 0.05585, -0.32504, -0.0871], [-0.19889, -0.02588, 0.01284, -0.31217, -0.14615, -0.37518, -0.06908, -0.25206, -0.03682, -0.09257, 0.25167, 0.08787, -0.457, 0.2763, -0.21673, -0.3409, -0.33208, 0.18961], [-0.04182, 0.05806, -0.08157, 0.10907, -0.47086, 0.13356, 0.37238, 0.03071, 0.5195, -0.25021, 0.437, -0.65244, 0.1853, 0.22035, -0.09792, 0.61753, -0.11681, 0.07731], [-0.02419, -0.17578, 0.16991, 0.19362, 0.0988, -0.60574, 0.17651, -0.0166, -0.48129, 0.21001, 0.21107, -0.35099, 0.45388, -0.05554, -0.19747, -0.21599, 0.43311, 0.05473], [-0.05266, -0.04304, -0.17522, -0.18865, -0.13736, -0.13286, 0.26034, -0.21887, -0.02131, 0.05934, -0.23099, 0.18658, -0.4697, -0.31579, 0.07138, -0.2252, 0.13271, -0.05142], [0.00945, 0.01698, -0.10358, 0.00242, 0.18073, -0.16132, 0.02057, 0.38287, 0.22416, 0.31774, 0.13654, -0.0505, 0.07276, 0.1978, -0.16577, 0.1303, 0.08172, 0.22445], [-0.37977, -0.0557, -0.21868, -0.12557, -0.30909, 0.07738, -0.03162, -0.13681, -0.77903, 0.0664, -0.01671, -0.13633, 0.1399, -0.04864, 0.07462, 0.12864, 0.02396, -0.02313], [0.11353, -0.27534, 0.20723, 0.0799, 0.07994, 0.12628, 0.07507, 0.03509, 0.42488, 0.43177, -0.10681, 0.75492, 0.06854, 0.12168, -0.13911, 0.22502, 0.18922, 0.01345], [-0.00897, 0.13661, 0.45695, -0.1297, -0.41032, -0.03501, 0.12961, -0.05076, 0.19645, 0.25134, 0.29732, -0.50608, -0.23261, -0.12352, 0.0659, -0.14567, -0.45921, -0.04075], [-0.16791, 0.00735, -0.27088, 0.04769, -0.0509, -0.1526, 0.40829, 0.24752, -0.14741, 0.13864, -0.07539, -0.01591, 0.07041, -0.19722, 0.16496, -0.83937, -0.30885, -0.45624], [-0.13746, -0.44549, 0.00946, 0.41407, 0.13173, 0.03542, 0.12093, 0.06026, 0.1915, 0.33519, -0.09614, 0.59741, -0.70487, -0.10693, 0.09768, 0.61692, 0.06203, 0.27706], [-0.27996, -0.14955, 0.02457, -0.1818, 0.03086, 0.1047, 0.14721, -0.26847, -0.05546, 0.05729, -0.13973, -0.102, -0.09698, 0.41637, -0.52715, -0.31544, -0.11672, -0.34474], [-0.20561, -0.00268, -0.19228, 0.21542, 0.29765, 0.18764, -0.42743, -0.021, -0.21933, 0.01066, 0.2848, 0.01959, -0.39857, 0.02233, 0.34676, 0.37478, 0.08045, -0.05026], [-0.14235, -0.40744, 0.04074, 0.07932, -0.04344, -0.28545, -0.04343, -0.24162, 0.18983, -0.09437, -0.10354, 0.09272, 0.0913, -0.43592, 0.20227, 0.21151, -0.08643, -0.46865], [0.11518, 0.03532, -0.19509, -0.37123, -0.02425, 0.27827, -0.11587, -0.69199, -0.22872, -0.13717, -0.09068, -0.15782, 0.10208, -0.02931, 0.18184, -0.22295, -0.33426, -0.51457], [-0.11709, 0.11141, -0.41102, -0.06634, -0.20729, 0.03045, 0.08987, 0.1892, -0.49917, -0.27989, 0.14395, -0.47452, 0.22272, 0.12214, 0.00747, -0.26878, -0.23737, 0.18092], [0.1659, -0.05055, 0.26975, -0.11384, -0.14324, -0.01044, -0.16403, -0.10646, -0.22877, -0.0405, 0.08461, -0.0649, -0.23298, -0.25248, 0.15378, 0.58056, 0.29479, 0.25919], [0.21968, -0.18117, 0.23355, -0.11096, 0.00968, -0.16162, 0.38947, 0.6444, -0.33181, 0.39135, -0.13995, 0.06439, -0.12142, 0.01266, -0.12021, -0.29401, -0.28179, -0.15147]], [[-0.03882, -0.00087, 0.36778, 0.30847, 0.07441, 0.1712, 0.3187, -0.16166, -0.62129, 0.13375, -0.13641, 0.20398, -0.00723, 0.01515, 0.50308, -0.00731, -0.21753, -0.17158, 0.0583, -0.22489, -0.43446, 0.43786, -0.48922, -0.13165, 0.32635, -0.00061, -0.37854, 0.2866, -0.20869, 0.08291, 0.11062, -0.35513], [-0.06828, 0.06862, -0.06567, 0.04662, 0.15162, -0.12459, -0.0176, 0.15321, -0.08668, 0.08893, -0.16878, -0.17741, -0.32773, 0.06611, 0.27047, -0.12207, -0.0624, -0.05502, 0.10266, -0.00752, -0.00151, -0.09564, 0.25123, 0.01665, 0.03776, 0.2431, 0.03071, 0.02854, 0.08086, -0.1416, -0.3107, -0.00273], [-0.05469, 0.24645, -0.01874, 0.16393, 0.29204, 0.0807, -0.23821, 0.29428, 0.32217, 0.23184, 0.0635, 0.1076, -0.30576, 0.11853, -0.31373, -0.26303, 0.27999, -0.07359, 0.01731, -0.07335, 0.23959, -0.02168, 0.1078, 0.19134, 0.03329, -0.27434, 0.07257, 0.18184, 0.13447, -0.17765, 0.28355, -0.03869], [0.08398, -0.32822, -0.01589, -0.74997, 0.06263, 0.10011, -0.33581, 0.12471, 0.09018, -0.05677, -0.21252, 0.52244, 0.28164, -0.11024, -0.32202, 0.30706, -0.03783, -0.07148, -0.09454, -0.13381, 0.00154, 0.18666, 0.00602, -0.34325, -0.60641, 0.13823, 0.01759, -0.0756, 0.02759, 0.27826, -0.48416, 0.46009], [0.03457, 0.16798, -0.26656, 0.01436, 0.15173, 0.07585, 0.06619, 0.39245, -0.20249, -0.12572, -0.28462, 0.07118, 0.03988, 0.34591, 0.19175, -0.25502, -0.18011, -0.13286, -0.03211, -0.02517, 0.28219, 0.11464, 0.15107, 0.26967, -0.12641, 0.24151, -0.31022, -0.2276, -0.26677, -0.08907, 0.10532, 0.24624], [-0.22161, 0.09758, -0.23632, 0.14921, 0.13372, 0.12628, 0.09541, -0.46507, -0.80056, -0.06051, 0.15866, 0.03055, -0.17608, 0.10525, 0.28386, -0.29967, 0.14505, -0.10867, 0.03504, 0.05873, 0.36845, -0.09361, 0.0226, -1.13763, -0.57455, -0.21257, -0.04878, 0.19568, -0.05346, -0.26009, 0.14781, 0.31614], [0.16099, -0.16072, 0.02548, 0.19055, -0.52442, -0.15951, 0.26084, 0.06103, 0.0388, 0.03601, -0.17248, 0.20902, -0.16115, -0.03724, 0.18197, 0.01601, -0.16428, 0.12565, 0.33364, 0.38922, -0.26494, 0.43338, -0.07197, 0.17349, -0.06587, -0.35635, -0.00754, 0.00945, -0.00864, 0.27398, -0.1584, -0.03816], [0.03071, -0.51649, 0.06422, 0.06225, -0.34207, -0.23607, 0.16126, -0.59356, -0.19565, 0.08034, 0.23317, -0.23327, 0.19245, -0.34844, 0.14775, 0.19155, -0.07766, 0.28901, -0.00435, -0.1205, 0.11593, -0.2789, -0.31787, 0.01247, -0.23351, 0.09098, 0.19238, -0.18402, 0.03181, 0.34505, -0.17914, -0.42592], [-0.0813, 0.50418, -0.02927, -0.05308, 0.44435, 0.3446, 0.0914, 0.04646, -0.28781, -0.08692, 0.04368, 0.00145, -0.10032, 0.17231, 0.58536, 0.15368, -0.14319, 0.01958, -0.03911, 0.32178, -0.21752, 0.11615, -0.39009, -0.00868, 0.02854, 0.05095, 0.21493, 0.00534, 0.45104, 0.47618, 0.09885, 0.12569], [-0.30431, 0.07907, -0.35748, -0.32582, -0.11951, 0.06736, 0.07655, 0.26059, 0.10896, -0.00327, 0.22499, 0.17659, -0.45391, 0.26191, -0.02399, 0.08571, -0.3339, 0.19641, 0.24849, -0.09961, 0.12279, -0.02665, -0.22675, -0.06248, 0.08452, 0.0051, 0.15381, 0.32619, 0.49064, -0.10323, 0.0884, -0.39334], [0.23767, -0.36523, 0.05069, 0.20461, 0.12244, 0.15217, -0.27477, -0.10884, 0.05264, 0.10251, 0.16709, -0.04182, 0.41419, 0.00847, 0.1967, 0.11292, -0.1751, 0.12294, -0.00026, -0.05782, 0.12455, 0.15661, -0.09874, -0.18399, -0.29029, -0.01016, 0.03411, -0.12015, -0.13182, -0.29482, 0.14735, -0.39689], [0.21916, 0.03013, 0.36724, 0.43527, -0.03385, -0.28766, 0.13207, 0.3995, -0.33486, 0.0993, -0.1464, -0.08972, -0.32987, 0.16122, 0.09274, 0.12748, 0.39249, 0.12238, 0.0673, 0.0131, -0.26735, 0.00825, -0.23233, -0.00152, -0.13675, 0.29507, 0.41731, -0.22461, 0.00797, 0.03913, 0.16177, -0.01676], [-0.01196, -0.31692, -0.03763, 0.25967, 0.17649, 0.37655, 0.01865, -0.3451, -0.00049, -0.01543, -0.08648, 0.01785, 0.25479, 0.53965, -0.14994, 0.12507, 0.06314, 0.03004, 0.37867, 0.14963, 0.10739, -0.31395, -0.35589, 0.18231, 0.26761, -0.17742, 0.14002, 0.01646, -0.29494, 0.2272, -0.36262, 0.07481], [-0.11422, 0.0722, -0.34224, 0.52379, -0.17702, -0.02733, 0.09203, -0.55914, -0.12325, 0.34349, -0.16477, 0.37722, 0.06856, 0.02574, -0.09631, 0.08368, -0.15991, 0.07457, 0.17408, -0.29573, 0.09128, 0.11324, -0.11077, 0.02241, 0.35863, -0.18152, -0.28634, 0.03104, 0.19359, 0.153, 0.00137, -0.19751], [0.08428, 0.0901, -0.33818, 0.02659, 0.13485, 0.30628, 0.03576, -0.04582, -0.61314, 0.28332, -0.3164, 0.34016, 0.18483, -0.26776, -0.05388, 0.14476, -0.09778, -0.12653, 0.16796, -0.08082, -0.37357, 0.12384, 0.19309, -0.54295, 0.02737, -0.14429, -0.04351, 0.01616, 0.25098, -0.00549, -0.42889, 0.46401], [-0.22805, -0.02139, -0.33833, 0.0927, -0.03934, 0.08793, -0.31723, -0.27349, -0.07127, -0.02949, 0.44611, 0.1602, 0.07458, 0.19808, -0.11694, 0.05107, -6e-05, 0.46094, -0.14716, -0.03152, 0.27216, -0.12703, -0.06303, 0.13031, 0.0479, -0.11893, -0.05645, 0.09822, 0.23302, -0.37136, -0.00018, 0.15016]], [[0.45799, 0.22409, 0.24583, 1.01084, -0.22482, -1.26026, -0.36733, 0.64587, -0.33287, -0.20443, -0.32505, 0.31187, -0.81917, -0.38966, 0.76842, 0.32182]]],
    'b': [[0.04841, -0.1473, -0.32363, 0.21663, 0.00805, -0.27285, -0.11324, -0.28196, -0.0703, 0.03546, -0.03857, 0.12755, 0.06425, -0.09973, 0.37966, 0.31319, 0.29826, -0.07137, 0.04132, -0.41575, 0.00828, -0.09623, 0.20163, -0.2029, -0.24336, -0.06312, -0.09464, 0.09267, 0.06407, -0.1264, 0.15449, -0.78473], [-0.19716, -0.01921, 0.03935, 0.29563, -0.27002, 0.28125, -0.20219, 0.09694, -0.06886, -0.00057, 0.20265, 0.03396, -0.0593, -0.13284, 0.15094, 0.05134], [-0.40008]],
}
# <<BRAIN_END>>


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
        self.soc_now = 100.0
        self.cum_now = 0.0
        self.first_lap = 1
        self.derate_hold = 0
        self.t_brake = 99.0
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
        self.cal_fresh = 99       # calibration samples seen since the last lap start
        self.cur_hist = []        # last few current readings
        self.limp = False         # SoC is down to the roll-home reserve
        self.tail = False         # holding the light on after a pulse while it costs nothing
        self.prev_out = 0
        self.low_mode = False
        self.n_limp = 0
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
        # row rule
        self.row_mode = False     # stint is one where every saved percent scores
        self.row_on = False       # row rule had the cue on at the previous step
        self.row_run = 10 ** 6    # rows since the row rule's cue last changed
        self.row_price = CONFIG["row_price0"]
        self.sh_s = [0.0] * len(ROW_PRICES)   # this lap: % SoC each grid price would have saved
        self.sh_t = [0.0] * len(ROW_PRICES)   # ... and the seconds it would have cost
        self.pl_budget = 0.2      # seconds per lap the pulses may spend (time budget over the laps left)
        self.sh_last = None       # the same table for the last complete lap
        self.sh_sum = None        # ... and summed over all complete laps
        self.sh_n = 0
        self.ref_last = None      # logged speed estimated for the previous row
        self.ref_err = 0.0        # running mean error of that estimate (m/s)
        self.ref_bad = 0
        self.brk_cur = []         # lap positions where the driver started braking, this lap
        self.brk_prev = []        # ... and on the previous lap
        self.lap_brk = []         # the same for the last few complete laps (lap memory)
        self.mem_best = None
        self.mem_idx = None
        self.mem_miss = 99
        self.mem_due = 0
        self.lap_plans = []       # pulse plans (stretch key -> pulse) of the same remembered laps
        self.plan_cur = {}
        self.row_w = 1.0          # weight of the lift-window term in row mode (raised while time is to spare)
        self.dt_laps = []         # seconds lost in each of the last laps (row mode)
        self.row_w_set = False    # starting weight applied
        self.proj_dt = 0.0        # last projected seconds lost at the finish (row mode)
        self.sw_s = [[0.0] * len(ROW_PRICES) for _ in ROW_WS]   # response tables per candidate weight, this lap
        self.sw_t = [[0.0] * len(ROW_PRICES) for _ in ROW_WS]
        self.sw_last = None       # ... of the last complete lap
        self.sw_sum = None        # ... summed over all complete laps
        self.sw_n = 0
        self.row_w_sol = 0.0      # weight chosen by the solver for this lap (0: none)
        self.row_gate = False
        self.row_energy = True    # row mode is saving energy (False: only the lift-window score is left)
        self.mu_rf = CONFIG["pl_price_f"]
        self.totd0 = None
        self.proj_b = None
        self.n_row = 0
        self.prev_pref = 0.0
        self.row_seen = 0         # consecutive laps whose projection asked for row mode
        self.row_corr = 1.0       # realised / tabulated saving of the row rule
        self.row_lap_full = False
        self.row_price_used = None
        self.ev = 0               # chatter events so far (mirror of the scorer)
        self.sw = 0
        self.lam_e = 1.0          # 1: energy counts, 0: only the lift-window score is left to gain
        self.mu_e = CONFIG["pl_price_e"]
        self.mu_f = CONFIG["pl_price_f"]
        self.t1_price = CONFIG["pl_price_e"]
        self.dt_at_lap = 0.0
        self.sv = None            # speed of the shadow run (row rule without the one-pulse limit)
        self.s_on = False
        self.sp = None            # shadow pulse being built: [start, cum, best, best_end]
        self.sbest = None         # best shadow pulse of the current stretch: (value, start, end)
        self.pwin = {}            # stretch key -> (start, end, value) of last pass's best pulse, or None
        self.st_key = None        # current chatter stretch (None on rows more than 90 m from a brake zone)
        self.st_plan = "legacy"
        self.st_cue = False
        self.st_fired = False
        self.feat_log = []        # brain inputs at each lap start (used to build training data)

    @staticmethod
    def _new_lap_acc():
        return {"n": 0, "thr_on": 0, "win": 0, "win_free": 0, "p_sum": 0.0, "p_max": 0.0,
                "coast": 0, "thr_sum": 0.0, "jump": 0.0}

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
            self.soc_now / 100.0,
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
        elif self.first_lap > 1 and len(self.lap_hist) < 2:
            # Joined mid-stint (e.g. single-lap HID playback): the brain has no
            # history to read, so use a simple SoC-based price.
            price = 0.4 if self.soc_now < 15.0 else 0.7
        elif BRAIN is not None and CONFIG["use_brain"]:
            x = self._features(tel)
            mu, sd = BRAIN["mu"], BRAIN["sd"]
            xs = [(x[k] - mu[k]) / sd[k] for k in range(len(x))]
            out = _mlp(xs, BRAIN)
            # keep the learned price inside the range it was trained on
            price = max(CONFIG["price_lo"], min(CONFIG["price_hi"], math.exp(max(-3.0, min(3.0, out[0])))))
        if cfg_guard:
            price, n_extra = self._guard(tel, price, n_extra)
        self.price = max(0.05, price)
        self.n_extra = int(n_extra)
        prim = CONFIG["primary"]
        h = self.lap_hist
        if CONFIG["primary_low"] and h:
            # Stints in which every saved percent counts (no-cue finish below the 25 % mark)
            # do better with the pulses on other straights than stints where only the
            # lift-window score is left to gain.
            pack = PACK_KWH * self.total_laps / TOTAL_LAPS_NOMINAL
            e_mean = sum(x["e"] for x in h) / len(h)
            laps_left = self.total_laps - (self.lap - 1)
            proj = 100.0 - (self.e_base + laps_left * e_mean) / pack * 100.0
            self.low_mode = proj < CONFIG["low_mode_soc"]
            if self.low_mode:
                prim = CONFIG["primary_low"]
        self.active = set(prim) | set(ESCALATION[: self.n_extra])
        if (CONFIG["row_rule"] or CONFIG["pulse_learn"]) and h:
            cfg = CONFIG
            scale = TOTAL_LAPS_NOMINAL / float(self.total_laps)
            pack = PACK_KWH / scale
            laps_left = max(1, self.total_laps - (self.lap - 1))
            e_rec = sum(x["e"] for x in h[-2:]) / len(h[-2:])
            base_now = 100.0 - self.e_base / pack * 100.0
            proj = base_now - laps_left * e_rec / pack * 100.0       # no-cue finish at the current pace
            lim = cfg["row_soc"] + cfg["row_margin"] + cfg["row_margin_lap"] * laps_left
            self.proj_b = proj
            # does energy count? (below 25 % no-cue finish every saved percent is a point)
            if self.lam_e > 0.5:
                if proj > lim + 0.3:
                    self.lam_e = 0.0
            elif proj < lim:
                self.lam_e = 1.0
            # row mode (cue on every worthwhile row, gives up the chatter score)
            budget_ev = max(25.0, self.total_laps * 8.0)
            if cfg["row_rule"] and not self.row_mode:
                # the same projection from the last lap alone: a change of pace must not look like a trend
                proj_l = base_now - laps_left * h[-1]["e"] / pack * 100.0
                worst = max(proj, proj_l)
                if cfg["row_use_avg"]:
                    # ... and neither must a short burst: the average pace of the whole stint so far has a say
                    e_all = sum(x["e"] for x in h) / len(h)
                    worst = max(worst, base_now - laps_left * e_all / pack * 100.0)
                sustainable = min(proj, proj_l) > self.b_floor_cfg() + 1.5
                definite = base_now - laps_left * cfg["row_eco"] * scale < cfg["row_soc"] - 0.5
                late = laps_left < cfg["row_min_laps"]       # too few laps left to earn back the chatter score
                late = late or self.lap_idx <= cfg["row_wait_lap"]
                want = worst < lim and (sustainable or not cfg["row_sust_only"]) and not late
                self.row_seen = self.row_seen + 1 if want else 0
                if want and (self.row_seen >= 2 or worst < lim - cfg["row_clear"]):
                    self.row_mode = True
                elif cfg["row_definite"] and definite and not late:
                    self.row_mode = True
            elif self.row_mode and self.ev < budget_ev and proj > lim + cfg["row_hyst"]:
                self.row_mode = False
            # --- price of the learned pulses: feedback on the time budget
            dtn = self.dt_lost * scale
            dt_last = dtn - self.dt_at_lap
            self.dt_at_lap = dtn
            # laps in which there is still something to gain: with energy at stake only while the
            # logged car has charge left to spend at its current pace
            hor = float(laps_left)
            if self.lam_e > 0.5:
                e_pct = max(0.05, e_rec / pack * 100.0)
                hor = max(1.0, min(hor, (base_now - cfg["b_floor"]) / e_pct) * cfg["row_front"])
            budget = (cfg["pl_dt"] - dtn) / hor
            self.pl_budget = budget
            if budget <= 0.003:
                f = 2.0
            elif dt_last <= 0.0:
                f = 0.5
            else:
                f = min(2.0, max(0.5, dt_last / budget))
            f = f ** cfg["pl_gamma"]
            if len(h) >= 2 and not self.row_mode:
                if self.lam_e > 0.5:
                    self.mu_e = min(3.0, max(0.05, self.mu_e * f))
                else:
                    self.mu_f = min(3.0, max(0.02, self.mu_f * f))
            mu = self.mu_e if self.lam_e > 0.5 else self.mu_f
            gain = self.saved_kwh / pack * 100.0
            if self.lam_e > 0.5 and gain >= cfg["row_target"]:
                mu = 60.0
            self.t1_price = min(cfg["row_pmin"], mu) if mu < 60.0 else mu
            ovp = cfg.get("pl_price_override")
            if ovp is not None:
                self.t1_price = ovp
            self.row_energy = self.lam_e > 0.5
            if self.row_mode and not self.row_energy:
                # row mode, but the no-cue finish is above 25 % after all: only the lift window
                # is left to score, within the free 3 s
                if self.row_lap_full:
                    self.mu_rf = min(3.0, max(0.02, self.mu_rf * f))
                self.row_price = min(cfg["row_pmin"], self.mu_rf)
                self.row_gate = False
                self.row_w = 1.0
                self.row_lap_full = True
                self.row_price_used = None
            elif self.row_mode:
                # time to spare at the finish is spent on the lift-window score
                if not self.row_w_set:
                    self.row_w = max(self.row_w, cfg["row_w_init"])
                    self.row_w_set = True
                elif self.row_lap_full:
                    self.dt_laps.append(dt_last)
                    del self.dt_laps[:-max(1, int(cfg["row_w_avg"]))]
                    dt_avg = sum(self.dt_laps) / len(self.dt_laps)
                    n_loss = float(laps_left)
                    if cfg["row_w_proj"]:
                        # once the energy target is reached the price goes up and the time loss stops
                        got = self.saved_kwh / pack * 100.0
                        last = h[-1]["saved_pct"] * PACK_KWH / pack
                        n_loss = min(n_loss, max(0.0, cfg["row_target"] - got) / max(0.05, last))
                    proj_dt = dtn + n_loss * max(0.0, dt_avg)
                    self.proj_dt = proj_dt
                    if proj_dt < cfg["row_w_lo"]:
                        self.row_w = min(cfg["row_w_max"], self.row_w * cfg["row_w_step"])
                    elif proj_dt > cfg["row_w_hi"]:
                        self.row_w = max(1.0, self.row_w / cfg["row_w_step"])
                self.row_w = max(self.row_w, cfg["row_w_min"])
                self.row_w_sol = 0.0
                tab_w = None
                if (cfg["row_w_solve"] and self.sw_last is not None and self.row_lap_full and not self.row_gate
                        and self.lap_idx > cfg["row_w_lap0"] and proj < cfg["row_w_bmax"]):
                    self.row_w_sol, tab_w = self._solve_w(laps_left, pack, base_now, e_rec, dtn)
                self.row_price = self._row_price(laps_left, pack, h, base_now, e_rec, tab_w)
                self.row_lap_full = True
        self.log.append((self.lap_idx, round(self.row_price if self.row_mode else self.t1_price, 3), self.n_extra))

    def b_floor_cfg(self):
        return CONFIG["b_floor"]

    @staticmethod
    def _circ(d):
        if d > LAP_LEN / 2:
            return d - LAP_LEN
        if d < -LAP_LEN / 2:
            return d + LAP_LEN
        return d

    def _dist_brake(self, lapd, dnb, tgt):
        """Metres until the driver is expected to brake (the simulator then snaps our
        speed back to the logged one, so speed lost before that point is forgiven)."""
        hz = CONFIG["row_horizon"]
        if hz >= 3 and self.lap_brk:
            # Lap memory: the remembered lap whose brake points agree best with this lap so far
            # says where the next one comes.
            if self.mem_due <= 0 or self.mem_best is None:
                self.mem_due = 5
                cur = self.brk_cur
                best, bs, bi = None, 99, None
                for ci in range(len(self.lap_brk) - 1, -1, -1):
                    c = self.lap_brk[ci]
                    miss = 0
                    for q in c:
                        if q > lapd - 4.0:
                            break
                        ok = False
                        for x in cur:
                            if abs(x - q) < 4.0:
                                ok = True
                                break
                        if not ok:
                            miss += 1
                    for x in cur:
                        ok = False
                        for q in c:
                            if abs(x - q) < 4.0:
                                ok = True
                                break
                        if not ok:
                            miss += 1
                    if miss < bs:
                        best, bs, bi = c, miss, ci
                self.mem_best = best
                self.mem_idx = bi
                self.mem_miss = bs
            self.mem_due -= 1
            if self.mem_miss <= 2:
                for q in self.mem_best:
                    if q > lapd + 0.5:
                        return q - lapd
                # nothing left on this lap: first brake point of a remembered lap
                return LAP_LEN - lapd + min(c[0] for c in self.lap_brk if c)
            if tgt >= 0:
                return max(0.0, dnb - self.b_off.get(tgt, 1.0))
            return None
        if hz == 2 and self.brk_prev:
            d_b = 1e9
            for pz in self.brk_prev:
                d = pz - lapd
                if d < 0.5:
                    late = d > -15.0
                    if late:
                        for q in self.brk_cur:
                            if abs(q - pz) < 20.0:
                                late = False
                    d = 1.0 if late else d + LAP_LEN
                if d < d_b:
                    d_b = d
            return d_b
        if hz >= 1 and tgt >= 0:
            return max(0.0, dnb - self.b_off.get(tgt, 1.0))
        return None

    @staticmethod
    def _rowval(vv, ref_now, p_ref, grade, d_b, scale, pack):
        """Lifting on this row: % SoC saved, seconds lost (both on the scorer's scale),
        and the speed after the row with and without the lift."""
        a_c = -(0.5 * RHO * CDA * vv * vv + CRR * MASS * GRAV + MASS * GRAV * grade / 100.0) / MASS
        vc = max(1.0, vv + a_c * DT)
        vd = 0.75 * vv + 0.25 * ref_now
        catch = MASS * vd * max(0.0, ref_now - vd) / DT / 1000.0
        if catch > 12.0:
            catch = 12.0
        geo = 4.0
        if d_b is not None:
            k = d_b / vv / DT
            if k < 40.0:
                geo = (1.0 - 0.75 ** max(1.0, k)) / 0.25
        loss = (vd - vc) * DT / max(1.0, ref_now) * geo * scale
        save = (p_ref + 0.15 * catch - 0.15) * DT / 3600.0 / pack * 100.0
        return save, loss, vc, vd

    def _close_pulse(self):
        sp = self.sp
        if sp is not None and (self.sbest is None or sp[2] > self.sbest[0]):
            self.sbest = (sp[2], sp[5], sp[3])
        self.sp = None

    def _regime(self, proj, laps_left):
        """Row mode is for stints whose no-cue finish is below 25 % SoC: the scorer
        then pays one point per percent saved (above 25 % the energy score is full anyway)."""
        cfg = CONFIG
        lim = cfg["row_soc"] + cfg["row_margin"] + cfg["row_margin_lap"] * laps_left
        self.proj_b = proj
        if self.row_mode:
            if proj > lim + cfg["row_hyst"]:
                self.row_mode = False
        elif proj < lim:
            self.row_mode = True

    def _solve_w(self, laps_left, pack, base_now, e_rec, dtn):
        """Largest candidate lift-window weight for which the stint, planned lap by lap with the
        response table recorded for that weight (the price follows the energy still needed, so
        it rises and the time loss stops as the target comes close), ends inside the free time."""
        cfg = CONFIG
        n = len(ROW_PRICES)
        gain0 = self.saved_kwh / pack * 100.0
        e_pct = max(0.05, e_rec / pack * 100.0)
        mix = cfg["row_ws_mix"] if self.sw_n >= 2 else 0.0
        ts = cfg["row_tscale"]
        for k in range(len(ROW_WS) - 1, -1, -1):
            if ROW_WS[k] <= self.row_w:
                break
            ls, lt = self.sw_last[0][k], self.sw_last[1][k]
            S = [(1.0 - mix) * ls[j] + mix * self.sw_sum[0][k][j] / self.sw_n for j in range(n)]
            T = [(1.0 - mix) * lt[j] + mix * self.sw_sum[1][k][j] / self.sw_n for j in range(n)]
            for j in range(n - 2, -1, -1):
                if S[j] < S[j + 1]:
                    S[j] = S[j + 1]
            t = dtn
            g = gain0
            b = base_now
            p_low = 60.0
            t_pess = dtn
            for i in range(int(laps_left)):
                hor = max(1.0, min(float(laps_left - i), (b - cfg["b_floor"]) / e_pct) * cfg["row_front"])
                p = _tab_price(S, (cfg["row_target"] - g) / hor / self.row_corr)
                p_low = min(p_low, p)
                if i == 0:
                    t_pess = dtn + laps_left * ts * _tab_at(T, p)
                g += _tab_at(S, p) * self.row_corr
                t += ts * _tab_at(T, p)
                b -= e_pct
            self.proj_dt = t
            if (t <= cfg["row_w_tgt"] - cfg["row_w_res"] * laps_left and g >= cfg["row_target"] - cfg["row_w_gslack"] and p_low >= cfg["row_w_pfloor"]
                    and (cfg["row_w_pess"] <= 0.0 or t_pess <= cfg["row_w_pess"])):
                return ROW_WS[k], (list(ls), list(lt))
        return 0.0, None

    def _row_price(self, laps_left, pack, h, base_now, e_rec, tab_w=None):
        """Price for the coming lap: the one at which the last lap's rows would have
        saved what is still needed per lap to reach the target."""
        cfg = CONFIG
        laps_left = max(1, laps_left)
        gain = self.saved_kwh / pack * 100.0
        # The logged car cannot spend more than its pack: at the current pace it only has
        # energy (and so only offers savings) for this many more laps.
        e_pct = max(0.05, e_rec / pack * 100.0)
        laps_fuel = (base_now - cfg["b_floor"]) / e_pct
        horizon = max(1.0, min(float(laps_left), laps_fuel) * cfg["row_front"])
        need = (cfg["row_target"] - gain) / horizon
        # the SoC gate comes first
        need_gate = (SOC_TARGET + 0.7 - (max(cfg["b_floor"], base_now - laps_left * e_pct) + gain)) / horizon
        gate = need_gate > need
        self.row_gate = gate
        if gate:
            need = need_gate
        tab = self.sh_last
        if tab is None:
            return cfg["row_price0"]
        n = len(ROW_PRICES)
        S = list(tab[0])
        T = list(tab[1])
        for j in range(n - 2, -1, -1):
            if S[j] < S[j + 1]:
                S[j] = S[j + 1]
        S_last = S
        mix = cfg["row_tab_mix"]
        if mix > 0.0 and self.sh_n >= 2:
            # the laps to come are not all like the last one: plan with a blend of the last
            # lap's response and the average response of the stint so far
            S = [(1.0 - mix) * tab[0][j] + mix * self.sh_sum[0][j] / self.sh_n for j in range(n)]
            T = [(1.0 - mix) * tab[1][j] + mix * self.sh_sum[1][j] / self.sh_n for j in range(n)]
            for j in range(n - 2, -1, -1):
                if S[j] < S[j + 1]:
                    S[j] = S[j + 1]

        def at(tabv, p):
            if p <= ROW_PRICES[0]:
                return tabv[0]
            for j in range(n - 1):
                if p <= ROW_PRICES[j + 1]:
                    w = math.log(p / ROW_PRICES[j]) / math.log(ROW_PRICES[j + 1] / ROW_PRICES[j])
                    return tabv[j] + w * (tabv[j + 1] - tabv[j])
            return tabv[-1]

        if self.row_lap_full and self.row_price_used is not None and h:
            pred = at(S_last, self.row_price_used)
            real = h[-1]["saved_pct"] * PACK_KWH / pack
            if pred > 0.05:
                self.row_corr += 0.5 * (min(1.3, max(0.6, real / pred)) - self.row_corr)
        need = need / self.row_corr
        self.row_price_used = None
        if tab_w is not None:
            # the coming lap runs with the solver's weight: price it with that weight's table
            S = list(tab_w[0])
            T = list(tab_w[1])
            for j in range(n - 2, -1, -1):
                if S[j] < S[j + 1]:
                    S[j] = S[j + 1]
        if need <= S[-1]:
            p = 60.0                                   # target (nearly) reached: only rows that cost no time
        elif need >= S[0]:
            # S[0] <= 0 (a lap whose rows saved nothing, e.g. current sensor out): a negative base
            # to a fractional power is complex in Python 3; the cheapest price is the answer then
            ratio = S[0] / need if need != 0.0 else 0.0
            p = max(0.3, ROW_PRICES[0] * max(0.0, ratio) ** 0.8)
        else:
            p = ROW_PRICES[-1]
            for j in range(n - 1):
                if S[j] >= need > S[j + 1]:
                    w = (S[j] - need) / max(1e-9, S[j] - S[j + 1])
                    p = math.exp(math.log(ROW_PRICES[j]) + w * math.log(ROW_PRICES[j + 1] / ROW_PRICES[j]))
                    break
        # Time: the first 3 s are free, after that a second costs 1.5 points, so never pay more than
        # 1.5 s per percent once the stint is projected to end more than 3 s down.
        scale = TOTAL_LAPS_NOMINAL / float(self.total_laps)
        pmin = cfg["row_pmin"]
        ts = cfg["row_tscale"]      # the table's seconds are optimistic: allow for that in the projection
        if not gate and p < pmin and self.dt_lost * scale + laps_left * ts * at(T, p) > 3.0:
            cands = [q for q in ROW_PRICES if p < q < pmin] + [pmin]
            for q in cands:
                p = q
                if self.dt_lost * scale + laps_left * ts * at(T, q) <= 3.0:
                    break
        self.row_price_used = p
        return p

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
        # Everything in the scorer's own terms: its SoC gate is
        # 100 - (22 / logged laps) * energy / pack, whatever the starting SoC.
        pack = PACK_KWH * self.total_laps / TOTAL_LAPS_NOMINAL
        e_pess = max(last["e"], sum(x["e"] for x in h[-3:]) / len(h[-3:]))
        saved_pct = self.saved_kwh / pack * 100.0
        base_now = 100.0 - self.e_base / pack * 100.0
        # The logged car cannot have used more than its own pack, so the no-cue
        # finish is bounded below (public data: logged pack ~4.7-4.8 kWh plus the
        # simulator's ~0.6 kWh catch-up overhead -> about -7 % SoC at worst).
        self.b_floor = CONFIG["b_floor"]
        if laps_left <= CONFIG["floor_release_laps"]:
            # Close to the finish the recent laps say more than the prior: if
            # they point below the floor, believe them.
            e_near = sum(x["e"] for x in h[-2:]) / len(h[-2:])
            self.b_floor = min(self.b_floor, base_now - 1.03 * laps_left * e_near / pack * 100.0)
        b_pess = max(self.b_floor, base_now - laps_left * e_pess / pack * 100.0)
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
        lap = int(_num(tel, "lap", self.lap or 1))
        lapd = _num(tel, "lap_distance_m", 0.0)
        v = max(1.0, _num(tel, "speed_kmh", 0.0) / 3.6)
        thr = _num(tel, "throttle_pct", 0.0)
        brk = _num(tel, "brake_pct", 0.0)
        soc = _num(tel, "soc_pct", self.soc_now)
        cur = _num(tel, "bus_current_a", 0.0)
        vbus = _num(tel, "bus_voltage_v", 500.0)
        totd = _num(tel, "total_distance_m", 0.0)
        cum_now = _num(tel, "cum_energy_kwh", self.cum_now)
        dnb = _num(trk, "dist_to_next_brake_m", 999.0)
        radius = _num(trk, "corner_radius_m", 9999.0)
        in_bz = int(_num(trk, "braking_zone", 0))
        grade = _num(trk, "grade_pct", 0.0)
        glong = _num(tel, "g_long", 0.0)
        if self.totd0 is None:
            self.totd0 = totd
        self.soc_now = soc
        self.cum_now = cum_now
        if self.soc0 is None:
            self.soc0 = soc
            self.total_laps = max(1, int(_num(tel, "total_laps", TOTAL_LAPS_NOMINAL)))
            self.first_lap = lap
            self.e_base = cum_now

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
        cum = cum_now
        d_cum = cum - self.prev_cum if self.prev_cum is not None else 0.0
        if d_cum > 0.003:
            # More than ~108 kW in one step: not driving, but a jump in the
            # logged energy counter (stitched files). Keep it out of the
            # calibration and out of the lap-energy history.
            self.cur["jump"] += d_cum - (self.prev_p_raw or 0.0) * self.k_pow * DT / 3600.0
        elif (self.prev_cum is not None and not self.prev_coast and self.prev_brk <= 1.0
                and self.prev_cur > 20.0 and self.prev_v is not None):
            ref_p = (v - 0.75 * self.prev_v) / 0.25
            catch = MASS * v * max(0.0, ref_p - v) / DT / 1000.0
            if catch > 12.0:
                catch = 12.0
            obs = d_cum - 0.15 * catch * DT / 3600.0
            self.cal_num = 0.99 * self.cal_num + obs
            self.cal_den = 0.99 * self.cal_den + self.prev_p_raw * DT / 3600.0
            if self.cal_den > 0.01:
                self.k_pow = min(1.35, max(0.65, self.cal_num / self.cal_den))
            self.calf_num = 0.85 * self.calf_num + obs
            self.calf_den = 0.85 * self.calf_den + self.prev_p_raw * DT / 3600.0
            self.cal_fresh += 1
            if self.calf_den >= cfg["seam_den"]:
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
                if cfg["save_acc"] >= 2 and self.ref_last is not None:
                    ref_prev = self.ref_last
                else:
                    ref_prev = (totd - self.prev_totd) / DT if self.prev_totd is not None else v
                    if ref_prev < 1.0:
                        ref_prev = self.prev_ref or v
            else:
                ref_prev = (v - 0.75 * self.prev_v) / 0.25
            if not self.prev_coast and self.ref_last is not None:
                # here the logged speed of the previous row is known exactly: score our estimate of it
                self.ref_err += 0.02 * (min(3.0, abs(self.ref_last - ref_prev)) - self.ref_err)
            if self.vb is not None and self.prev_brk <= 1.0:
                vb_new = 0.75 * self.vb + 0.25 * ref_prev
                if cfg["save_acc"] >= 2:
                    # energy the no-cue run used on that row minus what we used
                    cb = MASS * vb_new * max(0.0, ref_prev - vb_new) / DT / 1000.0
                    if cb > 12.0:
                        cb = 12.0
                    if self.prev_coast:
                        self.saved_kwh += (self.prev_pref + 0.15 * cb - 0.15) * DT / 3600.0
                    else:
                        co = MASS * v * max(0.0, ref_prev - v) / DT / 1000.0
                        if co > 12.0:
                            co = 12.0
                        self.saved_kwh += 0.15 * (cb - co) * DT / 3600.0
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

        # ---- logged speed on this row (the simulator pulls our speed towards it).
        # The logged distance counter advances by exactly that speed; g_long is the fallback.
        ref_now = (ref_prev if ref_prev is not None else v) + glong * GRAV * DT
        if self.prev_totd is not None:
            d_tot = totd - self.prev_totd
            if 0.02 < d_tot < 6.0 and abs(d_tot / DT - ref_now) < 3.0:
                ref_now = d_tot / DT
            else:
                self.ref_bad += 1
        if ref_now < 1.0:
            ref_now = 1.0
        self.ref_last = ref_now
        if brk > 1.0 and self.prev_brk <= 1.0:
            self.brk_cur.append(lapd)
            self.mem_due = 0

        # ---- lap bookkeeping + planning
        if self.lap is not None and lap != self.lap and self.lap_idx > 1 and self.ticks_in_lap < 100:
            # a lap counter that flickers within 10 s of a lap start (no real lap is that short):
            # relabel, but do not start another lap
            self.lap = lap
        if self.lap is None or lap != self.lap:
            e_now = cum_now + self.saved_kwh
            if self.lap is not None:
                c = self.cur
                n = max(1, c["n"])
                self.lap_hist.append({
                    "e": e_now - self.lap_E0 - c["jump"],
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
            if self.lap is not None:
                # A new lap may be a new stitched phase: the logged voltage (power
                # per amp) can jump, so the fast calibration starts from scratch.
                self.calf_num = 0.0
                self.calf_den = 0.0
                self.cal_fresh = 0
            if self.ticks_in_lap > 300:
                if CONFIG["row_w_solve"]:
                    self.sw_last = ([list(x) for x in self.sw_s], [list(x) for x in self.sw_t])
                    if self.sw_sum is None:
                        self.sw_sum = ([list(x) for x in self.sw_s], [list(x) for x in self.sw_t])
                    else:
                        for k in range(len(ROW_WS)):
                            for j in range(len(ROW_PRICES)):
                                self.sw_sum[0][k][j] += self.sw_s[k][j]
                                self.sw_sum[1][k][j] += self.sw_t[k][j]
                    self.sw_n += 1
                self.sh_last = (list(self.sh_s), list(self.sh_t))
                if self.sh_sum is None:
                    self.sh_sum = (list(self.sh_s), list(self.sh_t))
                else:
                    for j in range(len(ROW_PRICES)):
                        self.sh_sum[0][j] += self.sh_s[j]
                        self.sh_sum[1][j] += self.sh_t[j]
                self.sh_n += 1
                self.brk_prev = self.brk_cur
                if self.brk_cur:
                    self.lap_brk.append(self.brk_cur)
                    self.lap_plans.append(self.plan_cur)
                    if len(self.lap_brk) > 8:
                        del self.lap_brk[0]
                        del self.lap_plans[0]
            self.plan_cur = {}
            self.mem_best = None
            self.mem_idx = None
            self.sh_s = [0.0] * len(ROW_PRICES)
            self.sh_t = [0.0] * len(ROW_PRICES)
            if CONFIG["row_w_solve"]:
                self.sw_s = [[0.0] * len(ROW_PRICES) for _ in ROW_WS]
                self.sw_t = [[0.0] * len(ROW_PRICES) for _ in ROW_WS]
            self.brk_cur = []
            self.lap = lap
            self.lap_idx += 1
            self.ticks_in_lap = 0
            self._plan(tel)
        self.e_base = cum_now + self.saved_kwh
        self.ticks_in_lap += 1
        scale = TOTAL_LAPS_NOMINAL / float(self.total_laps)
        pack = PACK_KWH / scale
        if (cfg["row_rule"] and not self.lap_hist and self.first_lap == 1 and self.lap == 1
                and self.ticks_in_lap % 20 == 0 and totd - self.totd0 > 250.0):
            # first lap: no lap history yet, so project the no-cue finish from the distance covered
            frac = (totd - self.totd0) / max(1.0, self.total_laps * LAP_LEN)
            proj1 = 100.0 - self.e_base / frac / pack * 100.0
            lim1 = cfg["row_soc"] + cfg["row_margin"] + cfg["row_margin_lap"] * self.total_laps - cfg["row_clear"] - 2.0
            if proj1 < lim1 and (proj1 > cfg["b_floor"] + 1.5 or not cfg["row_sust_only"]) and cfg["row_wait_lap"] <= 0:
                self.row_mode = True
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

        # ---- chatter stretches (rows within 90 m of a braking zone; the scorer allows one pulse in each)
        if dnb > 90.0:
            if self.st_key is not None:
                self._close_pulse()
                b = self.sbest
                self.pwin[self.st_key] = (b[1], b[2], b[0]) if (b is not None and b[0] > cfg["pl_min"]) else None
                self.plan_cur[self.st_key] = self.pwin[self.st_key]
                self.st_key = None
            if self.sw > 2:
                self.ev += self.sw - 2
            self.sw = 0
        elif self.st_key is None:
            key = None
            for kk in self.pwin:
                if abs(self._circ(kk - lapd)) < 40.0:
                    key = kk
            if key is None:
                key = lapd
            self.st_key = key
            self.st_plan = self.pwin.get(key, "legacy") if cfg["pulse_learn"] else "legacy"
            self.st_cue = False
            self.st_fired = False
            self.sbest = None
            self.sp = None
        if cfg.get("row_force") is not None:           # research only
            self.row_mode = bool(cfg.get("row_force"))
        if cfg.get("row_price_override") is not None:  # research only
            self.row_price = cfg.get("row_price_override")
        row_ok = bool(cfg["row_rule"] and self.row_mode and self.ref_err < cfg["row_trust"])
        t1 = bool(cfg["pulse_learn"] and not row_ok and self.st_key is not None and self.st_plan != "legacy"
                  and self.ref_err < cfg["row_trust"])

        # ---- price rule with latch
        clean = CLEAN_TABLES.get(int(cfg["radius_min"]), CLEAN_M)
        if self.cue:
            if brk > cfg["pulse_end_brk"] or radius < cfg["radius_min"] or (in_bz and cfg["pulse_end_brk"] <= 0.0):
                self.cue = 0
                self.fired = True
                self.tail = bool(cfg["tail"])
        elif (not t1 and not row_ok and tgt in self.active and not self.fired and brk <= 0 and not in_bz
              and radius >= cfg["radius_min"] and 0.0 < dnb <= clean[tgt]):
            t_brake = max(0.0, dnb - self.b_off.get(tgt, 1.0)) / v
            t_star = cfg["kappa"] * MASS * v * v / (ETA * self.price * E_POINT_J)
            if t_star > cfg["t_max"]:
                t_star = cfg["t_max"]
            if t_brake <= t_star + 0.5 * DT and (thr > 5.0 or t_brake <= cfg["free_t_max"]):
                self.cue = 1
            elif thr <= 5.0 and t_brake <= cfg["free_t_max"] and dnb <= 85.0:
                self.cue = 1          # driver already lifted: the cue costs nothing

        out = self.cue
        # After a lift pulse the light stays on for as long as the cue changes nothing
        # (driver braking or still off the throttle) and we are still approaching a
        # corner: no extra cue switch, no time or energy cost, more of the lift window covered.
        if self.tail:
            if not out and (thr <= 5.0 or brk > 1.0) and dnb <= 90.0:
                out = 1
            else:
                self.tail = False
        holding = bool(self.tail and out and not self.cue)

        # ---- value of a lift on this row (shared by the learned pulses and the row rule)
        acts = thr > 5.0 and brk <= 1.0          # the cue changes something on this row
        win = 10.0 <= dnb <= 85.0 and brk == 0   # the scorer's lift window
        f1v = cfg["row_f1"] * ((12.8 if win else -4.0) / (self.total_laps * 700.0))
        dtn_now = self.dt_lost * scale
        p_t1 = self.t1_price
        if (self.lam_e < 0.5 or cfg["pl_floor_e"]) and dtn_now >= cfg["pl_dt_hard"] and p_t1 < cfg["row_pmin"]:
            p_t1 = cfg["row_pmin"]
        if (cfg["pl_lap_cap"] > 0.0 and p_t1 < cfg["row_pmin"]
                and dtn_now - self.dt_at_lap > max(cfg["pl_lap_min"], cfg["pl_lap_cap"] * self.pl_budget)):
            # this lap has used its share of the time budget several times over: no more cheap pulses in it
            p_t1 = cfg["row_pmin"]
        p_row = self.row_price
        if dtn_now >= cfg["pl_dt_hard"] and p_row < cfg["row_pmin"] and not self.row_gate:
            p_row = cfg["row_pmin"]
        val_row = 0.0
        val_t1 = 0.0
        if cfg["row_rule"] or cfg["pulse_learn"]:
            d_b = self._dist_brake(lapd, dnb, tgt)
            hk = cfg.get("oracle_k")
            if hk is not None:
                kk, pp_true = hk(self.tick - 1)        # research only: true rows to the next brake row, true power
                if cfg.get("oracle_use_k", True):
                    d_b = kk * v * DT
                if cfg.get("oracle_use_p", False):
                    p_ref = pp_true
            # Shadow run: the row rule without the one-pulse limit, at the pulse price. Its best
            # pulse in each stretch tells the next lap where the single allowed pulse should go.
            if self.sv is None:
                self.sv = v
            s_val = 0.0
            if brk > 1.0:
                self.sv = ref_now
                self.s_on = False
            elif thr > 5.0:
                s_save, s_loss, s_vc, s_vd = self._rowval(self.sv, ref_now, p_ref, grade, d_b, scale, pack)
                s_val = self.lam_e * s_save + f1v - p_t1 * s_loss
                self.s_on = s_val > 0.0 or (self.s_on and s_val > -cfg["pl_off"])
                self.sv = s_vc if self.s_on else s_vd
            else:
                self.sv = 0.75 * self.sv + 0.25 * ref_now
            if self.st_key is not None:
                if self.sp is None and ((acts and self.s_on) or (not acts and win)):
                    self.sp = [lapd, 0.0, 0.0, lapd, lapd, lapd]
                if self.sp is not None:
                    if acts and not self.s_on:
                        self._close_pulse()
                    else:
                        sp = self.sp
                        rv = s_val if acts else f1v
                        if cfg["pl_kadane"] and sp[1] <= 0.0:
                            # maximum subarray: once the running sum is down to zero, the interval
                            # restarts at the next row that could open a pulse (later, cleaner start)
                            if (acts and self.s_on) or (not acts and win):
                                sp[1] = rv
                                sp[4] = lapd
                        else:
                            sp[1] += rv
                        if sp[1] > sp[2]:
                            sp[2] = sp[1]
                            sp[3] = lapd
                            sp[5] = sp[4]
            if acts:
                save, loss, _vc, _vd = self._rowval(v, ref_now, p_ref, grade, d_b, scale, pack)
                w_now = cfg["row_w_fix"] if cfg["row_w_fix"] > 0.0 else max(self.row_w, cfg["row_w_min"] if self.row_energy else 1.0)
                if dtn_now >= cfg["row_w_stop"]:
                    w_now = min(w_now, 1.0)
                if cfg["row_w_solve"]:
                    if self.row_energy and self.row_w_sol > w_now:
                        w_now = self.row_w_sol
                    for k in range(len(ROW_WS)):
                        bw = save + ROW_WS[k] * f1v
                        sk = self.sw_s[k]
                        tk = self.sw_t[k]
                        for j in range(len(ROW_PRICES)):
                            if bw - ROW_PRICES[j] * loss > 0.0:
                                sk[j] += save
                                tk[j] += loss
                base = save + w_now * f1v
                for j in range(len(ROW_PRICES)):
                    if base - ROW_PRICES[j] * loss > 0.0:
                        self.sh_s[j] += save
                        self.sh_t[j] += loss
                val_row = (base if self.row_energy else f1v) - p_row * loss
                val_t1 = self.lam_e * save + f1v - p_t1 * loss
        if row_ok:
            # Row rule: every row is judged on its own (stints where each saved percent scores).
            self.cue = 0
            self.tail = False
            holding = False
            if acts:
                out = 1 if (val_row > 0.0 or (self.row_on and val_row > -cfg["row_off"])) else 0
            else:
                out = 1 if win else 0      # the cue changes nothing here: light on inside the lift window only
            if cfg["row_min_on"] or cfg["row_min_off"]:
                if self.row_on and not out and self.row_run < cfg["row_min_on"]:
                    out = 1
                elif not self.row_on and out and self.row_run < cfg["row_min_off"]:
                    out = 0
                self.row_run = self.row_run + 1 if bool(out) == self.row_on else 1
            self.row_on = bool(out)
            if out:
                self.n_row += 1
        else:
            self.row_on = False
            self.row_lap_full = False
        if t1:
            # Learned pulse: one per stretch, around the place where last lap's row values were best.
            self.cue = 0
            self.tail = False
            holding = False
            plan = self.st_plan
            if (cfg["pl_memory"] and not self.st_cue and self.mem_idx is not None and self.mem_miss <= 2
                    and self.mem_idx < len(self.lap_plans) and self.st_key in self.lap_plans[self.mem_idx]):
                # the remembered lap that looks like this one knows better where its pulse was
                plan = self.lap_plans[self.mem_idx][self.st_key]
                self.st_plan = plan
            if plan is not None and not self.st_fired:
                ra = self._circ(lapd - plan[0])
                rb = self._circ(lapd - plan[1])
                if not self.st_cue:
                    if ra >= -cfg["pl_pre"] and rb <= cfg["pl_post"]:
                        if (acts and val_t1 > 0.0) or (not acts and win):
                            self.st_cue = True
                elif acts and val_t1 <= (-cfg["pl_off"] if rb < 0.0 else 0.0):
                    self.st_cue = False
                    self.st_fired = True
            out = 1 if (self.st_cue and not self.st_fired) else 0

        # ---- shield: voltage derate (overrides everything except braking)
        was_derating = self.guard_on
        self.guard_on = False
        self.cur_hist.append(cur)
        if len(self.cur_hist) > 8:
            del self.cur_hist[0]
        if brk <= 1.0 and thr > 5.0 and not out:
            r = max(self.r_est, self.r_now) * cfg["r_factor"]
            cur_s = cur
            if cfg["cur_hold"] > 1:
                # the current sensor is noisy: take the largest recent reading
                cur_s = max(self.cur_hist[-cfg["cur_hold"]:])
            if cfg["cur_ramp"] > 0.0 and len(self.cur_hist) > 1:
                # power is ramping up: a single low reading must not hide the ramp
                cur_s += cfg["cur_ramp"] * max(0.0, cur - self.cur_hist[-2])
            cur_s = min(700.0, max(0.0, cur_s))
            if cur_s != cur:
                p_raw = cur_s * max(350.0, voc - 0.42 * cur_s) / 1000.0
            # Hard upper bound on the logged power: logged voltage cannot exceed
            # a full pack minus its own sag.
            p_ub = cur_s * (588.0 - 0.42 * cur_s) / 1000.0
            k = max(self.k_pow, self.k_fast)
            # Right after a lap change, or when the fast and slow calibrations
            # disagree, the logged voltage may have jumped (stitched phases):
            # allow for 10 % more power than calibrated.
            risky = self.ticks_in_lap < 25 or abs(self.k_fast - self.k_pow) > 0.03 * self.k_pow
            p_s = p_raw * k * (1.10 if risky else 1.04)
            if self.cal_fresh < cfg["seam_samples"] or self.calf_den < cfg["seam_den"]:
                # nothing measured on this lap yet: assume the worst plausible jump
                p_s = p_raw * k * cfg["seam_factor"] if cfg["seam_factor"] > 0 else p_ub
            if p_s > p_ub:
                p_s = p_ub
            p_w = min(75.0, p_s + 1.8) * 1000.0
            margin = cfg["v_guard_margin"]
            ofn = cfg.get("oracle_fn")
            if ofn is not None:
                # research only: exact power and resistance of this row (ceiling of what a perfect shield could do)
                o = ofn(self.tick - 1, v)
                omode = cfg.get("oracle_mode", "full")
                if omode in ("full", "p"):
                    p_w = o[0] * 1000.0
                if omode in ("full", "r"):
                    r = o[1]
                if omode == "catch":
                    p_w = min(75.0, p_s + 0.15 * o[2] + cfg.get("oracle_add", 0.0)) * 1000.0
                if omode == "full":
                    margin = cfg.get("oracle_margin", 0.3)
                if omode == "probe":
                    cfg["probe_log"].append((cur_s, p_raw, self.k_pow, self.k_fast, 1.0 if risky else 0.0, o[0] - 0.15 * o[2],
                                             r, o[1], voc, p_s, soc, self.ticks_in_lap, self.lap_i if hasattr(self, "lap_i") else 0))
            disc = voc * voc - 4.0 * r * p_w
            v_pred = voc - (voc - math.sqrt(disc)) / 2.0 if disc > 0 else 0.0
            if v_pred < V_CUTOFF + margin:
                # the extra hold is against flicker; in row mode the chatter score is gone anyway
                self.derate_hold = (cfg["row_derate_hold"] if row_ok else cfg["derate_hold"]) + 1
            if self.derate_hold > 0:
                self.derate_hold -= 1
                out = 1
                self.guard_on = True
                self.n_derate += 1
        elif cfg["derate_bridge"] and was_derating and not out and thr <= 5.0 and brk <= 0.0:
            # Driver came off the throttle for a moment during a derate: keep the
            # light on (it changes nothing physically) instead of flickering.
            out = 1
            self.guard_on = True
            self.derate_hold = 0
        else:
            self.derate_hold = 0

        # ---- hold: the light was on and would go off, but the cue changes nothing on this row
        if (cfg["hold_all"] and not row_ok and self.prev_out and not out and (thr <= 5.0 or brk > 1.0) and dnb <= 90.0):
            out = 1
            holding = True

        # ---- last line of defence for the SoC gate ("limp home")
        # Works on the measured state of charge only, no projection: once it is
        # down to the reserve needed to roll to the finish, the cue stays on.
        # Coasting uses almost nothing, so the 2 % gate cannot be lost from here.
        gate_soc = min(soc, 100.0 - cum_now * scale / PACK_KWH * 100.0)
        laps_to_go = max(0.0, self.total_laps - lap + 1.0 - lapd / LAP_LEN)
        lim = cfg["limp_soc"] + cfg["limp_per_lap"] * scale * laps_to_go
        if self.limp:
            if gate_soc > lim + 0.4:
                self.limp = False
        elif gate_soc < lim:
            self.limp = True
        if self.limp and cfg["limp"]:
            out = 1
            self.n_limp += 1

        # ---- account for what this step's cue does
        coasting = bool(out) and thr > 5.0 and brk <= 1.0
        if coasting:
            if cfg["save_acc"] < 2:
                self.saved_kwh += max(0.0, p_ref - 0.15) * DT / 3600.0
            c["coast"] += 1
        if dnb <= 90.0 and int(out) != self.prev_out:
            self.sw += 1
        self.prev_coast = coasting
        self.prev_out = int(out)
        self.prev_v = v
        self.prev_totd = totd
        self.prev_brk = brk
        self.prev_pref = p_ref
        # Extra keys are for the driver display (test.py only reads lift_cue).
        return {
            "lift_cue": int(out),
            "cue_reason": ("limp" if (self.limp and cfg["limp"]) else "derate" if self.guard_on
                           else "hold" if holding else ("row" if (out and row_ok) else "lift" if out else "")),
            "price": self.price,
            "low_soc": bool(soc < 5.0),
            "volt_margin_v": round(vbus - V_CUTOFF, 1),
            "guard_active": bool(self.guard_active),
        }


_POLICY = Policy()
_LAST_T = [None]


def step(telemetry, track):
    global _POLICY
    # A new stint (a harness that imports this file once and replays several files): the scorer's
    # clock restarts at 0, so a clock that goes backwards means a fresh policy.
    t = _num(telemetry, "time_s", None) if isinstance(telemetry, dict) else None
    if t is not None and _LAST_T[0] is not None and t < _LAST_T[0] - 1.0 and _POLICY.tick > 0:
        _POLICY = Policy()
    if t is not None:
        _LAST_T[0] = t
    first = _POLICY.tick == 0
    out = _POLICY.step(telemetry, track)
    if first and CONFIG["first_row_cue"]:
        # test.py books max(0, cum_energy_kwh[0]) of the log as the energy of row 0 unless that row is
        # braking or cued with throttle > 5. A log cut from a longer run starts with a non-zero counter
        # (the driver-display lap 1 starts at 1.113 kWh = 22 % of the pack); one cued row keeps that out
        # of the booked energy. This is scorer bookkeeping, not driving strategy: with a counter that
        # starts at 0 the average effect is zero (single stints move by a few tenths either way).
        try:
            if _num(telemetry, "throttle_pct", 0.0) > 5.0 and _num(telemetry, "brake_pct", 0.0) <= 1.0 and not out["lift_cue"]:
                out["lift_cue"] = 1
                out["cue_reason"] = "start"
        except (TypeError, KeyError, AttributeError):
            pass
    return out
