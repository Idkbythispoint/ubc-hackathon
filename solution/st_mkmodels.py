"""st_mkmodels.py - write the four structured human-model strategy files (model2_human*.py, model4_human*.py) from the
CFG dicts below, so the four stay consistent.  Each file loads human_aware.py by importlib and installs Policy(CFG)
as the module policy, with the same clock-backwards reset as driver_mode_v2.py's step.

  st_mkmodels.py            (writes the files in solution/)
"""
import os
import json

HERE = os.path.dirname(os.path.abspath(__file__))

M4 = {"obs": "energy", "lead": 1}
M2 = {"obs": "energy", "lead": 1}
EXTRA_M4 = {"lead_cap": 0.8, "sh_pw": 5.0, "sh_where": "shield", "sh_arm": 10.0}
EXTRA_M2 = {"lead_cap": 0.8, "sh_pw": 5.0, "sh_where": "shield", "sh_arm": 10.0, "nmax": 30, "maxb": 30}

TEMPLATE = '''"""{name} - {title}

Research strategy for the human-in-the-loop study (solution/human_sim.py); NOT the submission (team_submission.py is).
The official scorer (test.py) has no human and no pedal key; this file runs there like any strategy.

{body}

Configuration: human_aware.py's CONFIG with the overrides in CFG below.
test.py loads this file fresh for every stint; a harness that imports it once and replays several stints is
handled by the clock-backwards reset (as driver_mode_v2.py).  Run time: numpy only.
"""
import os
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = {cfg}

_sp = importlib.util.spec_from_file_location("{tag}_human_aware_%d" % os.getpid(), os.path.join(HERE, "human_aware.py"))
_HA = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(_HA)


def Policy(cfg=None):
    c = dict(CFG)
    if cfg:
        c.update(cfg)
    return _HA.Policy(c)


_POLICY = Policy()
_LAST_T = [None]


def step(telemetry, track):
    global _POLICY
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
'''

OBS_E = ("obs \"energy\": the policy infers what the driver actually did on each row from the cumulative energy counter\n"
         "  (cum_energy_kwh, an official key), learns the driver's lift / release reaction delays online (median of the\n"
         "  last lead_n observed blocks) and corrects cand_v10's energy / time bookkeeping to the applied action.")
OBS_P = ("obs \"pedal\": the policy reads what the driver actually did from the telemetry key \"driver_lift\" (the applied\n"
         "  action; an ADDED input that the official data does NOT have), learns the driver's reaction delays online and\n"
         "  corrects cand_v10's bookkeeping to the applied action.  When the key is absent from the first packet\n"
         "  (official test.py) it plays the no-pedal variant (obs \"energy\", pedal_fb), so its official score is that one's.")
LEAD = ("lead 1: planned blocks are started and ended early by the learned delays (capped at lead_cap).\n"
        "With a perfect driver the learned delays are 0 and the protection below is idle, so it plays (almost) the plain cue.")


def prot_text(c):
    t = []
    if c.get("sh_pw"):
        where = "the shield check only" if c.get("sh_where") == "shield" else "the shield / keep / plan_v checks"
        arm = ("\n  It is armed only in a lap, or the lap after one, whose derate prediction came within %.0f V of the\n"
               "  shield level (396 V), so a healthy pack never sees it." % c["sh_arm"]) if c.get("sh_arm") else ""
        t.append("sh_pw %.1f (%s): once a lift delay of k rows is learned, %s also uses cand_v10's\n"
                 "  derate prediction at %.1f x k kW more power than now (capped at 75 kW): a driver who keeps pushing while\n"
                 "  he reacts, so a protective cue comes about k rows earlier.%s"
                 % (c["sh_pw"], "sh_where " + c.get("sh_where", "all"), where, c["sh_pw"], arm))
    if c.get("lead_cap") is not None and c.get("lead_cap") != 1.2:
        t.append("lead_cap %.1f s: the lead is never more than this (default 1.2 s)." % c["lead_cap"])
    if c.get("recue"):
        t.append("recue %d: a protective block the driver visibly did not follow (throttle still on %d rows after his learned\n"
                 "  lift delay) is re-cued: one row off, then a new block." % (c["recue"], c["recue"]))
    if c.get("map_sh"):
        t.append("map_sh %d: danger map of the matched last lap, cued from (delay + %d) rows ahead." % (c["map_sh"], c["map_sh"]))
    if c.get("don_guard"):
        t.append("don_guard 1: a lift delay is learned only from blocks whose rows were all observable.")
    return "\n".join(t) if t else "No extra protection against a late driver (all of human_aware's late-driver options off)."


def rules_text(c):
    keys = ("nmax", "pmin", "min_on", "min_off", "maxb")
    if any(k in c for k in keys):
        return ("Block rules loosened (NOT bound by driver_mode_v2's anti-flicker rules): " +
                ", ".join("%s %s" % (k, c[k]) for k in keys if k in c) + " (driver_mode_v2: nmax 12, pmin / min_on / min_off 6, maxb 12).")
    return "Block rules of driver_mode_v2 (anti-flicker): every block and every gap >= 6 rows, <= 12 blocks per lap."


def write(name, title, cfg, obs, tag):
    body = "\n".join([rules_text(cfg), "", obs, LEAD, "", prot_text(cfg)])
    s = TEMPLATE.format(name=name, title=title, body=body, cfg=json.dumps(cfg), tag=tag)
    open(os.path.join(HERE, name), "w", encoding="utf8").write(s)
    print("wrote", name, cfg)


if __name__ == "__main__":
    m4 = dict(M4, **EXTRA_M4); m2 = dict(M2, **EXTRA_M2)
    write("model4_human.py", "Model 4 (structured): imperfect driver + anti-flicker rules, official telemetry keys only.", m4, OBS_E, "m4h")
    write("model4_human_pedal.py", "Model 4 (structured), pedal variant: imperfect driver + anti-flicker rules, reads the ADDED key driver_lift.",
          dict(m4, obs="pedal"), OBS_P, "m4p")
    write("model2_human.py", "Model 2 (structured): imperfect driver, adapts afterwards, NOT bound by the anti-flicker rules; official keys only.",
          m2, OBS_E, "m2h")
    write("model2_human_pedal.py", "Model 2 (structured), pedal variant: imperfect driver, NOT bound by the anti-flicker rules, reads the ADDED key driver_lift.",
          dict(m2, obs="pedal"), OBS_P, "m2p")
