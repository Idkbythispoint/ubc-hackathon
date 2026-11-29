"""hmi_filter.py - turns a strategy's raw lift_cue into a lamp a driver can read. Standard library only.

Used by build_race.py for cars marked  "hmi": "filtered"  in cars.json. Cars without it keep the page's
plain rule (cue, and no brake, and corner radius >= 40 m).

Why: a strategy tuned for the scorer may switch its cue many times a lap (the scorer only charges a little for
that), and may keep the cue on while the driver is already braking. Shown as it is, the lamp strobes.
This filter is causal (it only looks at the past and at the track map), so the same code can drive the ESP32.

Lamp rules, in order:
  1. brake touched or radius < 40 m          -> dark on this very frame, whatever the strategy says
  2. lit, strategy cue still on (any reason) -> stays lit; gaps in the cue up to 0.4 s are bridged
  3. dark                                    -> lights only on a real instruction from the strategy, not on
     "hold" frames (cue kept on while the driver is already braking or off the throttle) and not on a "start"
     frame; and only if the lamp has been dark for 0.5 s, the driver is not in the middle of braking (brake on
     3 of the last 6 frames), no corner tighter than 40 m starts within 0.2 s, and no braking zone within 0.3 s.

The reason comes from the optional "cue_reason" key of the strategy's return value. A strategy that does not
give one is treated as: every cue is an instruction.
"""
import math

CONFIG = {
    "radius_min_m": 40.0,
    "look_ahead_rows": 2,
    "relight_rows": 5,
    "brake_phase": (3, 6),
    "zone_rows": 3,
    "bridge_rows": 4,
    "min_on_rows": 5,
}
PASSIVE = ("", "start", "hold")


def _num(x, default=float("nan")):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


class LampFilter:
    def __init__(self, track_radius=None, cfg=None):
        """track_radius: corner radius per metre of lap (track.csv's corner_radius_m), for the look-ahead."""
        self.cfg = dict(CONFIG, **(cfg or {}))
        self.radius = list(track_radius) if track_radius is not None else None
        self.lamp = 0
        self.on_rows = 0
        self.off_rows = 10 ** 6
        self.gap_rows = 0
        self.brk_hist = []
        self.prev_dist = None
        self.adv = 2.0             # metres of lap distance per frame, measured

    def _tight_ahead(self, dist):
        if not self.radius or math.isnan(dist):
            return False
        n = len(self.radius)
        reach = int(round(self.adv * self.cfg["look_ahead_rows"]))
        i0 = int(min(max(round(dist), 0), n - 1))
        return any(self.radius[(i0 + k) % n] < self.cfg["radius_min_m"] for k in range(1, reach + 1))

    def update(self, tel, trk, out):
        """One call per telemetry row, after step(). Returns 1 if the lamp is lit on this row."""
        c = self.cfg
        cue = 1 if int((out or {}).get("lift_cue", 0) or 0) > 0 else 0
        reason = str((out or {}).get("cue_reason", "") or "") if cue else ""
        if cue and not reason:
            reason = "lift"
        shown = cue and reason != "start"
        active = cue and reason not in PASSIVE
        brake = _num(tel.get("brake_pct"), 0.0)
        radius = _num(trk.get("corner_radius_m"), 1e9)
        dist = _num(tel.get("lap_distance_m"))
        if self.prev_dist is not None and not math.isnan(dist) and 0.2 < dist - self.prev_dist < 15.0:
            self.adv += 0.3 * ((dist - self.prev_dist) - self.adv)
        self.prev_dist = dist
        clear = brake <= 0.0 and radius >= c["radius_min_m"]      # a missing (NaN) reading counts as not clear
        self.gap_rows = 0 if shown else self.gap_rows + 1
        k, m = c["brake_phase"]
        braking_phase = sum(self.brk_hist[-m:]) >= k
        self.brk_hist.append(1 if brake > 0.0 else 0)
        if len(self.brk_hist) > 64:
            del self.brk_hist[:32]

        if not clear:
            self.lamp = 0
        elif self.lamp:
            hold = self.on_rows < c["min_on_rows"] or self.gap_rows <= c["bridge_rows"]
            if not shown and not hold:
                self.lamp = 0
        elif (active and self.off_rows >= c["relight_rows"] and not braking_phase and not self._tight_ahead(dist)
              and not (c["zone_rows"] and (int(trk.get("braking_zone", 0) or 0) > 0
                                           or _num(trk.get("dist_to_next_brake_m"), 1e9) < self.adv * c["zone_rows"]))):
            self.lamp = 1
        self.on_rows = self.on_rows + 1 if self.lamp else 0
        self.off_rows = 0 if self.lamp else self.off_rows + 1
        return int(self.lamp)
