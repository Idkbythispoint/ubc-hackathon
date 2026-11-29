_on = 0
def step(t, k):
    global _on
    d = k["dist_to_next_brake_m"]
    if t["brake_pct"] > 0 or k["braking_zone"]: _on = 0
    elif 10 <= d <= 25: _on = 1
    elif d > 90: _on = 0
    return {"lift_cue": _on}
