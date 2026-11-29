"""nnx_lib.py - shared helpers for the neural M2 / M3 / M4 models (BC + ES): run nnx_core.py on one stint under the
human-in-the-loop harness (human_sim.run; level "perfect" = official scorer physics), with a given network or with
the teacher deciding, record (features, teacher label, weight) rows, flatten / unflatten weights.

Models (CONFIG overrides of nnx_core / human_aware, telemetry pedal key, human levels of the objective):
  m3   obs "cue", lead 0  = driver_mode_v2.py      objective: perfect driver (official scorer physics)
  m4   = model4_human.py (M4_CFG, obs "energy")    objective: human-in-the-loop, good / typical / tired
  m4p  = model4_human_pedal.py (+ driver_lift)     objective: human-in-the-loop, good / typical / tired
  m2   = model2_human.py (M2_CFG), m2p = model2_human_pedal.py
  m4old / m4pold / m2old / m2pold: the teachers used before 04:14 (human_aware defaults; fallback M2)
"""
import os, sys, json, importlib.util
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import human_sim as hs  # noqa: E402

OUT = os.path.join(HERE, "runs_local", "nnx")
HUMAN = ["good", "typical", "tired"]
M2_CFG_FALLBACK = {"min_on": 3, "min_off": 3, "pmin": 3, "nmax": 24, "maxb": 24}   # used before model2_human.py existed
# final structured teachers (04:14): model4_human.py / model2_human.py CFG (overrides of human_aware.CONFIG)
M4_CFG = {"obs": "energy", "lead": 1, "lead_cap": 0.8, "sh_pw": 5.0, "sh_where": "shield", "sh_arm": 10.0}
M2_CFG = dict(M4_CFG, nmax=30, maxb=30)
MODELS = {
    "m3": dict(cfg={"obs": "cue", "lead": 0}, pedal=False, levels=["perfect"]),
    "m4": dict(cfg=dict(M4_CFG), pedal=False, levels=HUMAN),
    "m4p": dict(cfg=dict(M4_CFG, obs="pedal"), pedal=True, levels=HUMAN),
    "m2": dict(cfg=dict(M2_CFG), pedal=False, levels=HUMAN),
    "m2p": dict(cfg=dict(M2_CFG, obs="pedal"), pedal=True, levels=HUMAN),
    # earlier teachers (human_aware defaults; fallback M2) - the first BC / DAgger rounds were collected with these
    "m4old": dict(cfg={}, pedal=False, levels=HUMAN),
    "m4pold": dict(cfg={"obs": "pedal"}, pedal=True, levels=HUMAN),
    "m2old": dict(cfg=dict(M2_CFG_FALLBACK), pedal=False, levels=HUMAN),
    "m2pold": dict(cfg=dict(M2_CFG_FALLBACK, obs="pedal"), pedal=True, levels=HUMAN),
}
_mod = None
_LV = None


def core():
    global _mod
    if _mod is None:
        spec = importlib.util.spec_from_file_location("nnx_core_%d" % os.getpid(), os.path.join(HERE, "nnx_core.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _mod = m
    return _mod


def levels():
    global _LV
    if _LV is None:
        _LV = hs.load_levels()
    return _LV


_SC = {}


def stint(seed):
    """seed >= 0: generated stint; seed in -1..-5: public stint ds1..ds5"""
    if seed not in _SC:
        if len(_SC) > 60:
            _SC.clear()
        if seed < 0:
            pub = list(hs.public().values())
            _SC[seed] = pub[-seed - 1]
        else:
            _SC[seed] = hs.generated(seed)
    return _SC[seed]


def run(seed, model, net=None, level="perfect", hseed=0, record=False, cfg_extra=None):
    """Drive stint `seed` with nnx_core (model's CONFIG), network `net` (None = teacher decides), simulated driver at
    `level` with human seed `hseed`.  Returns (score dict, policy)."""
    m = core()
    spec = MODELS[model]
    cfg = dict(spec["cfg"])
    if cfg_extra:
        cfg.update(cfg_extra)
    m._DECIDER = m.NetDecider(net) if net is not None else None
    m._REC[0] = {"x": [], "y": [], "w": []} if record else None
    P = m.Policy(cfg)
    m._POLICY = P
    m._LAST_T[0] = None
    sc = stint(seed)
    gen_stint = seed >= 0
    ocv = hs.fs.ocv if gen_stint else hs.ocv_test
    rng = np.random.default_rng([1 if gen_stint else 0, int(sc.sid), int(hseed)])
    st = hs.run(sc, hs.track(), step_fn=m.step, human=levels()[level], rng=rng, pedal=bool(spec["pedal"]), ocv=ocv)
    r = hs.score(st, hs.baseline(sc, hs.track(), ocv=ocv))
    r["n_net"] = P.n_net
    r["n_diff"] = P.n_diff
    m._DECIDER = None
    m._REC[0] = None
    return r, P


def slim(r):
    return {k: (list(r[k]) if k == "fails" else float(r[k])) for k in
            ("total", "pace", "energy", "chatter", "f1pts", "events", "dt", "saved", "min_v", "fails", "n_net", "n_diff")}


# ---- weights <-> flat vector
def shapes(net):
    return [np.asarray(w).shape for w in net["W"]]


def flat(net):
    return np.concatenate([np.asarray(w, float).ravel() for w in net["W"]] + [np.asarray(b, float).ravel() for b in net["b"]])


def unflat(theta, base):
    W, b, k = [], [], 0
    for s in shapes(base):
        n = s[0] * s[1]
        W.append(theta[k:k + n].reshape(s))
        k += n
    for s in shapes(base):
        b.append(theta[k:k + s[0]])
        k += s[0]
    d = dict(base)
    d["W"] = W
    d["b"] = b
    return d


def to_json(net, extra=None):
    d = {"mu": [float(x) for x in net["mu"]], "sd": [float(x) for x in net["sd"]],
         "W": [np.asarray(w, float).tolist() for w in net["W"]], "b": [np.asarray(b, float).tolist() for b in net["b"]],
         "thr": float(net.get("thr", 0.0))}
    if extra:
        d.update(extra)
    return d


def load_net(path):
    d = json.load(open(path))
    return {"mu": d["mu"], "sd": d["sd"], "W": [np.asarray(w, float) for w in d["W"]],
            "b": [np.asarray(b, float) for b in d["b"]], "thr": d.get("thr", 0.0)}


def priority():
    try:
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x0080)   # high
    except Exception:
        pass
