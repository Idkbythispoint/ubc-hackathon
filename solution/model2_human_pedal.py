"""model2_human_pedal.py - Model 2 (structured), pedal variant: imperfect driver, NOT bound by the anti-flicker rules, reads the ADDED key driver_lift.

Research strategy for the human-in-the-loop study (solution/human_sim.py); NOT the submission (team_submission.py is).
The official scorer (test.py) has no human and no pedal key; this file runs there like any strategy.

Block rules loosened (NOT bound by driver_mode_v2's anti-flicker rules): nmax 30, maxb 30 (driver_mode_v2: nmax 12, pmin / min_on / min_off 6, maxb 12).

obs "pedal": the policy reads what the driver actually did from the telemetry key "driver_lift" (the applied
  action; an ADDED input that the official data does NOT have), learns the driver's reaction delays online and
  corrects cand_v10's bookkeeping to the applied action.  When the key is absent from the first packet
  (official test.py) it plays the no-pedal variant (obs "energy", pedal_fb), so its official score is that one's.
lead 1: planned blocks are started and ended early by the learned delays (capped at lead_cap).
With a perfect driver the learned delays are 0 and the protection below is idle, so it plays (almost) the plain cue.

sh_pw 5.0 (sh_where shield): once a lift delay of k rows is learned, the shield check only also uses cand_v10's
  derate prediction at 5.0 x k kW more power than now (capped at 75 kW): a driver who keeps pushing while
  he reacts, so a protective cue comes about k rows earlier.
  It is armed only in a lap, or the lap after one, whose derate prediction came within 10 V of the
  shield level (396 V), so a healthy pack never sees it.
lead_cap 0.8 s: the lead is never more than this (default 1.2 s).

Configuration: human_aware.py's CONFIG with the overrides in CFG below.
test.py loads this file fresh for every stint; a harness that imports it once and replays several stints is
handled by the clock-backwards reset (as driver_mode_v2.py).  Run time: numpy only.
"""
import os
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = {"obs": "pedal", "lead": 1, "lead_cap": 0.8, "sh_pw": 5.0, "sh_where": "shield", "sh_arm": 10.0, "nmax": 30, "maxb": 30}

_sp = importlib.util.spec_from_file_location("m2p_human_aware_%d" % os.getpid(), os.path.join(HERE, "human_aware.py"))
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
