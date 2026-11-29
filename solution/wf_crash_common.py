"""wf_crash_common: helpers for the robustness audit (uses test.py's own simulate_trace)."""
import os, sys, math, time, warnings, importlib.util
warnings.simplefilter("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "Data for Algorithm")
_spec = importlib.util.spec_from_file_location("wf_official_test", os.path.join(ROOT, "test.py"))
T = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(T)
FILES = {n: (f, ir) for n, f, ir, _ in T.PUBLIC_DATASETS}
TRACK = T.load_clean_csv(os.path.join(DATA, "track.csv"))


def load(name):
    f, ir = FILES[name]
    return T.load_clean_csv(os.path.join(DATA, f)), ir


def fresh_module(path=None, tag=[0]):
    """Exactly what test.py's load_team_strategy does: a fresh module object."""
    tag[0] += 1
    spec = importlib.util.spec_from_file_location("team_strategy", path or os.path.join(HERE, "team_submission.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def score(orig, mod):
    """test.py evaluate_scenario scoring, from the two stats dicts."""
    fails = []
    if mod["norm_final_soc"] < 2.0: fails.append("soc")
    if mod["min_v"] < 392.0: fails.append("volt")
    if mod["max_p_kw"] > 75.1: fails.append("power")
    dt = mod["norm_time_s"] - orig["norm_time_s"]
    pace = 45.0 * min(1.0, max(0.0, 1.0 - max(0.0, dt - 3.0) / 30.0))
    b = orig["norm_final_soc"]; m = mod["norm_final_soc"]
    eff = max(max(0.0, m - b), m if b >= 25.0 else 0.0)
    en = 25.0 * min(1.0, max(0.0, min(25.0, eff) / 25.0))
    ch = 8.0 * min(1.0, max(0.0, 1.0 - mod["chatter_events"] / max(25.0, mod["logged_laps"] * 8.0)))
    f1 = 7.0 * mod["spatial_f1"]
    tot = 0.0 if fails else pace + en + ch + f1
    return dict(total=round(tot, 2), fails=fails, dt=round(dt, 2), base_soc=round(b, 2), soc=round(m, 2),
                min_v=round(mod["min_v"], 1), ev=mod["chatter_events"], f1=round(mod["spatial_f1"], 3),
                pace=round(pace, 2), en=round(en, 2), ch=round(ch, 2), step_ms=round(mod["avg_step_ms"], 4))


def evaluate(df, ir, step_fn, orig=None):
    if orig is None:
        _, orig = T.simulate_trace(df, TRACK, lambda a, b: {"lift_cue": 0}, ir_scale=ir)
    tr, mod = T.simulate_trace(df, TRACK, step_fn, ir_scale=ir)
    return score(orig, mod), tr, orig
