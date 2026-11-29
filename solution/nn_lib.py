"""Shared helpers for the neural policy (BC + ES): run nn_core on a stint with a given network
(or with the teacher deciding), collect (features, teacher label) pairs, flatten/unflatten weights."""
import os, sys, json, importlib.util
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import fastsim as fs, gen  # noqa: E402

OUT = os.path.join(HERE, "runs_local", "nn_perfect")
_mod = None
_track = None
_n = [0]


def core():
    global _mod
    if _mod is None:
        _n[0] += 1
        spec = importlib.util.spec_from_file_location("nn_core_%d" % _n[0], os.path.join(HERE, "nn_core.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _mod = m
    return _mod


def track():
    global _track
    if _track is None:
        _track = fs.load_track()
    return _track


def scenario(seed, kind="mix"):
    return gen.random_scenario(np.random.default_rng(seed), track(), kind=None if kind == "mix" else kind, idx=seed)


def run(sc, net=None, record=False):
    """Drive stint `sc` with nn_core. net: dict (mu, sd, W, b) or None (teacher decides).
    Returns (score dict, policy)."""
    m = core()
    dec = m.NetDecider(net) if net is not None else None
    m._DECIDER = dec
    m._LAST_T[0] = None
    m._POLICY = m.Policy()
    if record:
        m._POLICY.rec = {"x": [], "y": [], "f": [], "o": []}
    flag = [False]

    def step(tel, trk):
        o = m.step(tel, trk)
        if m._POLICY.row_mode:
            flag[0] = True
        return o
    tr = track()
    st = fs.run(sc, tr, step_fn=step)
    r = fs.score(sc, tr, st)
    r["row_used"] = flag[0]
    r["kind"] = getattr(sc, "kind", "public")
    p = m._POLICY
    r["n_rows"] = p.n_rows
    r["n_force_shield"] = p.n_force_shield
    r["n_force_limp"] = p.n_force_limp
    r["n_net_on"] = p.n_net_on
    r["n_derate"] = p.n_derate
    r["n_limp"] = p.n_limp
    m._DECIDER = None
    return r, p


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


def to_json(net):
    return {"mu": [float(x) for x in net["mu"]], "sd": [float(x) for x in net["sd"]],
            "W": [np.asarray(w, float).tolist() for w in net["W"]], "b": [np.asarray(b, float).tolist() for b in net["b"]],
            "thr": float(net.get("thr", 0.0))}


def load_net(path):
    d = json.load(open(path))
    return {"mu": d["mu"], "sd": d["sd"], "W": [np.asarray(w, float) for w in d["W"]],
            "b": [np.asarray(b, float) for b in d["b"]], "thr": d.get("thr", 0.0)}


def low_priority():
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)   # below normal: other agents share this PC
    except Exception:
        pass


def layer_mask(base, layers):
    """Which entries of the flat weight vector ES may move: 'all', 'last' (output layer) or 'last2'."""
    sh = shapes(base)
    nW = [a * b for a, b in sh]
    nb = [a for a, b in sh]
    m = []
    k = len(sh)
    use = {"all": set(range(k)), "last": {k - 1}, "last2": {k - 2, k - 1}}[layers]
    for li in range(k):
        m.append(np.full(nW[li], li in use))
    for li in range(k):
        m.append(np.full(nb[li], li in use))
    return np.concatenate(m)


SCORE_KEYS = ("total", "pace", "energy", "chatter", "f1", "dt", "base_soc", "soc", "min_v", "events",
              "row_used", "kind", "n_rows", "n_force_shield", "n_force_limp", "n_net_on", "n_derate", "n_limp")


def slim(r):
    d = {k: r[k] for k in SCORE_KEYS}
    d["fails"] = list(r["fails"])
    return d
