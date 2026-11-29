"""hmi_core.py - everything the driver display needs except the screen itself. Standard library only.

  load_rows / load_track / track_context   read a telemetry CSV and the track the same way test.py does
  fresh_step                               a freshly loaded copy of the submitted step(telemetry, track)
  Display                                  turns each step() output into what the driver sees (lamp + warnings)
  replay                                   one pass over a file: yields a display frame per telemetry row

The strategy file is used as it is. The display only decides how its cue is shown:
  * the lamp is cleared on the same frame the driver touches the brake or the track radius drops below 40 m;
  * it lights only on a real instruction from the strategy and never twice within half a second, so brake dabs and
    the many 1-6 m gaps between tight sections of this track cannot make it blink;
  * the one-row bookkeeping cue on the very first row (cue_reason == "start") is never shown;
  * charge and voltage warnings are separate from the lamp, latched, and never flash;
  * a count-in ("ready" 1-3) shows that a place where the lamp came on last time round is 1.5 / 1.0 / 0.5 s away.
"""
import csv, importlib.util, io, math, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SOLUTION = os.path.dirname(HERE)
ROOT = os.path.dirname(SOLUTION)
TRACK_CSV = os.path.join(ROOT, "Data for Algorithm", "track.csv")
STRATEGY = os.path.join(SOLUTION, "team_submission.py")

V_CUTOFF = 392.0
TEL_KEYS = ["time_s", "lap", "lap_distance_m", "total_distance_m", "speed_kmh", "throttle_pct", "brake_pct",
            "bus_voltage_v", "bus_current_a", "soc_pct", "cum_energy_kwh", "g_lat", "g_long"]

CONFIG = {
    "radius_min_m": 40.0,     # rubric: no cue inside corners tighter than this
    "look_ahead_rows": 2,     # do not light if the track turns tighter than that within the next 0.2 s of travel
    "relight_rows": 5,        # after the lamp was cleared it stays dark at least 0.5 s
    "brake_phase": (3, 6),    # no switch-on while the driver is mid-braking: brake touched on 3 of the last 6 frames
    "zone_rows": 3,           # no switch-on inside a braking zone or when one starts within 0.3 s of travel (0 = off)
    "bridge_rows": 4,         # lamp stays on through gaps in the strategy's cue up to this long (0.4 s)
    "min_on_rows": 5,         # once lit, the lamp stays lit at least 0.5 s unless brake / tight corner clears it
    "soc_low_pct": 5.0,       # rubric: low charge below 5 %
    "soc_low_release": 6.0,
    "v_window_rows": 50,      # voltage warning looks at the lowest reading of the last 5 s
    "v_caution": 402.0,       # lowest recent voltage under this: caution
    "v_critical": 396.0,      # under this: critical (cut-off is 392 V)
    "v_release_rows": 50,     # a warning level is given up only after 5 s clearly above it
    "v_release_margin": 4.0,
}
PASSIVE = ("", "start", "hold")   # cue reasons that are not a new instruction to the driver


def _num(x, default=float("nan")):
    try:
        v = float(x)
        return v
    except (TypeError, ValueError):
        return default


def _read_table(path):
    """Same clean-up as test.py's load_clean_csv: skip anything before the header, undo escaped underscores."""
    with open(path, "rb") as f:
        raw = f.read()
    for marker in (b"time\\_s", b"time_s", b"lap\\_distance\\_m", b"lap_distance_m"):
        idx = raw.find(marker)
        if idx != -1:
            break
    else:
        idx = 0
    text = raw[idx:].decode("utf-8", errors="ignore").replace("\\_", "_")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    rd = csv.reader(io.StringIO("\n".join(lines)))
    header = [h.strip() for h in next(rd)]
    return header, [r for r in rd if len(r) == len(header)]


def load_rows(path):
    header, rows = _read_table(path)
    out = []
    for r in rows:
        d = dict(zip(header, r))
        if math.isnan(_num(d.get("time_s"))):
            continue
        out.append(d)
    return out


def load_track(path=TRACK_CSV):
    header, rows = _read_table(path)
    return [{h: _num(v) for h, v in zip(header, r)} for r in rows]


def track_context(track, lap_dist_m):
    """test.py's lookup_track_context."""
    d = 0.0 if (lap_dist_m is None or math.isnan(lap_dist_m)) else lap_dist_m
    row = track[int(min(max(round(d), 0), len(track) - 1))]
    return {"sector": int(row["sector"]), "grade_pct": float(row["grade_pct"]),
            "curvature_inv_m": float(row["curvature_inv_m"]), "corner_radius_m": float(row["corner_radius_m"]),
            "ref_speed_kmh": float(row["ref_speed_kmh"]), "braking_zone": int(row["braking_zone"]),
            "dist_to_next_brake_m": float(row["dist_to_next_brake_m"])}


def telemetry_packet(row, total_laps):
    tel = {k: (_num(row.get(k), 0.0)) for k in TEL_KEYS}
    tel["lap"] = int(tel["lap"])
    tel["total_laps"] = int(total_laps)
    return tel


_LOADS = [0]


def fresh_step(path=STRATEGY):
    """A new copy of the submitted module (new state), the way test.py reloads it for every scenario."""
    _LOADS[0] += 1
    spec = importlib.util.spec_from_file_location("team_strategy_hmi_%d" % _LOADS[0], path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.step


class Display:
    """What the driver sees, one call per telemetry row.

    Lamp rules, in order:
      1. brake touched or radius < 40 m          -> dark on this very frame, whatever the strategy says
      2. lit, strategy cue still on (any reason) -> stays lit; short gaps in the cue are bridged
      3. dark                                    -> lights only on a real instruction from the strategy
         (lift, voltage protection, reserve), not on its "hold" frames, which keep the cue on while the
         driver is already braking or off the throttle, and not on the first-row bookkeeping cue;
         and only if the lamp has been dark for half a second, the driver is not in the middle of braking,
         and no tight corner starts within 0.2 s.
    """

    def __init__(self, cfg=None, track=None):
        self.cfg = dict(CONFIG, **(cfg or {}))
        self.track = track
        self.lamp = 0
        self.on_rows = 0           # frames the lamp has been lit
        self.off_rows = 10 ** 6    # frames since the lamp was last lit
        self.gap_rows = 0          # frames since the strategy last asked for a lift
        self.brk_hist = []
        self.prev_dist = None
        self.adv = 2.0             # metres of lap distance per frame, measured
        self.lifts = 0             # lamp switch-ons so far
        self.this_pass = []        # lap positions where the lamp came on during this pass of the lap
        self.known = []            # ... and during the previous pass: "a lift point is coming" for the count-in
        self.low_soc = 0
        self.v_hist = []
        self.v_level = 0           # 0 ok, 1 caution, 2 critical
        self.v_ok_rows = 0

    def _tight_ahead(self, dist):
        if not self.track or math.isnan(dist):
            return False
        n = len(self.track)
        reach = int(round(self.adv * self.cfg["look_ahead_rows"]))
        i0 = int(min(max(round(dist), 0), n - 1))
        return any(self.track[(i0 + k) % n]["corner_radius_m"] < self.cfg["radius_min_m"] for k in range(1, reach + 1))

    def update(self, tel, trk, out):
        c = self.cfg
        cue = 1 if int((out or {}).get("lift_cue", 0) or 0) > 0 else 0
        reason = str((out or {}).get("cue_reason", "") or "") if cue else ""
        if cue and not reason:
            reason = "lift"                       # a strategy that gives no reason: every cue is an instruction
        shown = cue and reason != "start"         # frames on which the lamp may be lit at all
        active = cue and reason not in PASSIVE    # frames on which it may be switched on
        brake = _num(tel.get("brake_pct"), 0.0)
        radius = _num(trk.get("corner_radius_m"), 1e9)
        dist = _num(tel.get("lap_distance_m"))
        if self.prev_dist is not None and not math.isnan(dist):
            if 0.2 < dist - self.prev_dist < 15.0:
                self.adv += 0.3 * ((dist - self.prev_dist) - self.adv)
            elif dist < self.prev_dist - 200.0:          # crossed the start line
                self.known, self.this_pass = self.this_pass, []
        self.prev_dist = dist
        clear = brake <= 0.0 and radius >= c["radius_min_m"]      # a missing (NaN) reading counts as not clear
        self.gap_rows = 0 if shown else self.gap_rows + 1
        k, m = c["brake_phase"]
        braking_phase = sum(self.brk_hist[-m:]) >= k
        self.brk_hist.append(1 if brake > 0.0 else 0)
        if len(self.brk_hist) > 64:
            del self.brk_hist[:32]

        block = ""
        if not clear:
            block = "brake" if brake > 0.0 else "corner"
            self.lamp = 0
        elif self.lamp:
            hold = self.on_rows < c["min_on_rows"] or self.gap_rows <= c["bridge_rows"]
            if not shown and not hold:
                self.lamp = 0
        elif (active and self.off_rows >= c["relight_rows"] and not braking_phase and not self._tight_ahead(dist)
              and not (c["zone_rows"] and (int(trk.get("braking_zone", 0) or 0) > 0
                                           or _num(trk.get("dist_to_next_brake_m"), 1e9) < self.adv * c["zone_rows"]))):
            self.lamp = 1
            self.lifts += 1
            if not math.isnan(dist):
                self.this_pass.append(dist)
        self.on_rows = self.on_rows + 1 if self.lamp else 0
        self.off_rows = 0 if self.lamp else self.off_rows + 1

        # count-in: how close the next place is where the lamp came on last time round (not a cue, a heads-up)
        ready, next_m = 0, None
        if not self.lamp and not math.isnan(dist):
            ahead = [p - dist for p in self.known if p - dist > 0.0]
            if ahead:
                next_m = min(ahead)
                frames_to = next_m / max(self.adv, 0.5)
                ready = 3 if frames_to <= 5 else 2 if frames_to <= 10 else 1 if frames_to <= 15 else 0

        # charge: latched, with a release level it will not normally see again
        soc = _num(tel.get("soc_pct"))
        if not math.isnan(soc):
            if soc < c["soc_low_pct"]:
                self.low_soc = 1
            elif soc > c["soc_low_release"]:
                self.low_soc = 0

        # voltage: judged on the lowest reading of the last few seconds, so the 60 V swing between
        # throttle-on and coasting rows and single noisy readings cannot toggle the warning
        v = _num(tel.get("bus_voltage_v"))
        if not math.isnan(v) and v > 0.0:
            self.v_hist.append(v)
            if len(self.v_hist) > c["v_window_rows"]:
                self.v_hist.pop(0)
        v_low = min(self.v_hist) if self.v_hist else float("nan")
        if not math.isnan(v_low):
            target = 2 if v_low < c["v_critical"] else 1 if v_low < c["v_caution"] else 0
            if target >= self.v_level:
                self.v_level = target
                self.v_ok_rows = 0
            else:
                limit = c["v_critical"] if self.v_level == 2 else c["v_caution"]
                self.v_ok_rows = self.v_ok_rows + 1 if v_low > limit + c["v_release_margin"] else 0
                if self.v_ok_rows >= c["v_release_rows"]:
                    self.v_level = target
                    self.v_ok_rows = 0

        return {
            "lamp": int(self.lamp), "block": block, "cue": cue, "reason": reason,
            "ready": ready, "next_m": None if next_m is None else round(next_m),
            "lifts": self.lifts, "low_soc": int(self.low_soc), "v_level": int(self.v_level),
            "v_low": None if math.isnan(v_low) else round(v_low, 1),
            "v_margin": None if math.isnan(v_low) else round(v_low - V_CUTOFF, 1),
        }


def replay(path, total_laps=22, strategy=STRATEGY, track=None, cfg=None):
    """Yield (row_index, telemetry, track_ctx, step_output, display_state, step_ms) for every row of a file."""
    track = track or load_track()
    rows = load_rows(path)
    step = fresh_step(strategy)
    disp = Display(cfg, track)
    for i, row in enumerate(rows):
        tel = telemetry_packet(row, total_laps)
        trk = track_context(track, tel["lap_distance_m"])
        t0 = time.perf_counter()
        out = step(tel, trk) or {}
        ms = (time.perf_counter() - t0) * 1000.0
        yield i, tel, trk, out, disp.update(tel, trk, out), ms
