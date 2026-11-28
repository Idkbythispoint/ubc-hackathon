"""Reviewer's case: a public stint with power, current and energy scaled up beyond the pack."""
import sys, json, copy, numpy as np
import fastsim as fs, harness as h
track = fs.load_track(); pub = fs.load_public()
cfgs = json.loads(sys.argv[1])
for cfg in cfgs:
    out = []
    for di in (0, 4):
        for k in (1.08, 1.12, 1.16, 1.22):
            src = pub[di]
            cols = {c: src.a[c].copy() for c in fs.Scenario.COLS}
            for c in ("bus_current_a", "dc_power_kw", "cum_energy_kwh"): cols[c] = cols[c] * k
            sc = fs.Scenario(cols=cols, name="x", ir_scale=src.ir_scale)
            r = h.run(sc, track, **cfg)
            out.append("ds%d x%.2f: base %.1f -> %.2f %s %.1f" % (di + 1, k, r["base_soc"], r["soc"], "FAIL" + str(r["fails"]) if r["fails"] else "ok", r["total"]))
    print(cfg); [print("    ", o) for o in out]
