"""pres_timeline.py - data for the presentation's "what the driver actually does" demo (NOT the official score).

Runs models through human_sim.run(..., record=True) on one public stint and writes
  D:/GPTcode/hackathon/BCHacks2027/web/presentation/timeline_data.js   (window.TIMELINE = {...})
with, per model and driver level:
  * one lap, row by row: the displayed cue (scored for chatter / F1), what the simulated driver applied, the rows
    the car actually coasted, and the cue blocks the driver missed (lap-relative row ranges);
  * the whole stint: cue blocks per lap, missed blocks per lap, SoC at the last row of each lap, seconds behind the
    never-cue car at the last row of each lap, block statistics, and the stint score in our harness.
Common data (brake, lap distance, time of the lap's rows) comes from the stint itself, so the page needs no other file.

Usage (from solution/):
  ../.venv/Scripts/python.exe -W ignore pres_timeline.py [--models=all (default) | --models=m1s,m3s,m4s] [--stint=ds1] [--lap=10]
                                                     [--levels=perfect,typical] [--seed=0] [--workers=4] [--out=PATH]
Re-runnable: models already in the output file are kept unless re-run here (if stint, lap or seed change, the file
is rebuilt from scratch).  A model whose file does not exist yet is skipped and reported.
M4 structured: model4_human.py when it exists, otherwise the stand-in human_aware.py (CONFIG obs = "energy"); the
file actually run is written next to every track, and the page shows it.
"""
import os
import sys
import json
import time
import hashlib
from multiprocessing import Pool

import numpy as np

import human_sim as hs
import ha_eval

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DEFAULT = r"D:\GPTcode\hackathon\BCHacks2027\web\presentation\timeline_data.js"
STINTS = {"ds1": "ds1_unmanaged", "ds2": "ds2_lift_coast", "ds3": "ds3_hard_push", "ds4": "ds4_noisy_ir", "ds5": "ds5_time_optimal"}

# model id -> candidate specs, first existing file wins.  "pedal": 1 = telemetry carries the ADDED key driver_lift.
MODELS = {
    "m1s":    [dict(file="team_submission.py")],
    "m1n_bc": [dict(file="nn_perfect_bc.py")],
    "m1n":    [dict(file="nn_perfect.py")],
    "m2s":    [dict(file="model2_human.py")],
    "m2s_p":  [dict(file="model2_human_pedal.py", pedal=1)],
    "m2n":    [dict(file="nn_m2.py")],
    "m2n_p":  [dict(file="nn_m2_pedal.py", pedal=1), dict(file="nn_m2_pedal_bc.py", pedal=1)],   # only the BC net was shipped
    "m3s":    [dict(file="driver_mode_v2.py")],
    "m3n":    [dict(file="nn_m3.py")],
    "m3n_bc": [dict(file="nn_m3_bc.py")],
    "m4s":   [dict(file="model4_human.py"), dict(file="human_aware.py", cfg={"obs": "energy"}, standin=1)],
    "m4s_p":  [dict(file="model4_human_pedal.py", pedal=1), dict(file="human_aware.py", cfg={"obs": "pedal"}, pedal=1, standin=1)],
    "m4n":    [dict(file="nn_m4.py")],
    "m4n_p":  [dict(file="nn_m4_pedal.py", pedal=1), dict(file="nn_m4_pedal_bc.py", pedal=1)],   # only the BC net was shipped
}


def resolve(mid):
    for spec in MODELS[mid]:
        p = os.path.join(HERE, spec["file"])
        if os.path.exists(p):
            s = dict(spec)
            s["md5"] = hashlib.md5(open(p, "rb").read()).hexdigest()
            return s
    return None


def bits(a):
    return "".join("1" if int(x) else "0" for x in a)


def blocks_of(arr):
    out = []; s = -1
    for i, v in enumerate(list(arr) + [0]):
        if v and s < 0:
            s = i
        elif not v and s >= 0:
            out.append((s, i - 1)); s = -1
    return out


def job(args):
    mid, spec, sid, level, seed = args
    try:
        import psutil
        psutil.Process().nice(psutil.HIGH_PRIORITY_CLASS if os.name == "nt" else -5)
    except Exception:
        pass
    sc = hs.public()[STINTS[sid]]
    L = hs.load_levels()
    rng = np.random.default_rng([0, int(sc.sid), int(seed)])     # = ha_eval / human_sim.evaluate for public stints
    tel_soc = np.zeros(sc.n); tel_t = np.zeros(sc.n); k = [0]
    if spec is None:                                              # never-cue reference car
        def step(tel, trk):
            tel_soc[k[0]] = tel["soc_pct"]; tel_t[k[0]] = tel["time_s"]; k[0] += 1
            return {"lift_cue": 0}
        human = L["perfect"]; pedal = False
    else:
        m = ha_eval.make(spec)
        inner = m.step

        def step(tel, trk):
            tel_soc[k[0]] = tel["soc_pct"]; tel_t[k[0]] = tel["time_s"]; k[0] += 1
            return inner(tel, trk)
        human = L[level]; pedal = bool(spec.get("pedal"))
    t0 = time.time()
    st = hs.run(sc, hs.track(), step_fn=step, human=human, rng=rng, pedal=pedal, record=True)
    r = hs.score(st, hs.baseline(sc, hs.track()))
    rec = st["rec"]
    return dict(mid=mid, level=level, seed=seed, cue=rec["cue"].tolist(), app=rec["app"].tolist(), coast=rec["coast"].tolist(),
                blocks=[dict(s=b["s"], e=b["e"], missed=b["missed"]) for b in rec["blocks"]],
                soc=tel_soc.tolist(), t=tel_t.tolist(), score=r, human=st["human"], secs=time.time() - t0)


def summarise(res, sc, lap, t_nocue):
    lap_arr = np.asarray(sc.lap); n = sc.n
    a, b = int(np.argmax(lap_arr == lap)), int(n - 1 - np.argmax(lap_arr[::-1] == lap))
    last = [int(n - 1 - np.argmax(lap_arr[::-1] == L)) for L in range(1, sc.logged_laps + 1)]
    cue = np.asarray(res["cue"]); app = np.asarray(res["app"]); coast = np.asarray(res["coast"])
    bl = res["blocks"]
    for x in bl:
        if x["e"] is None:
            x["e"] = n - 1
    durs = [(x["e"] - x["s"] + 1) * hs.DT_S for x in bl]
    missed_lap = [[x["s"] - a, min(x["e"], b) - a] for x in bl if x["missed"] and a <= x["s"] <= b]
    per_lap = lambda pred: [sum(1 for x in bl if lap_arr[x["s"]] == L and pred(x)) for L in range(1, sc.logged_laps + 1)]
    app_bl = blocks_of(app)
    r = res["score"]; h = res["human"]
    return dict(
        lap=dict(cue=bits(cue[a:b + 1]), app=bits(app[a:b + 1]), coast=bits(coast[a:b + 1]), missed=missed_lap,
                 shown=sum(1 for x in bl if a <= x["s"] <= b), missedN=len(missed_lap),
                 cueRows=int(cue[a:b + 1].sum()), appRows=int(app[a:b + 1].sum()), coastRows=int(coast[a:b + 1].sum()),
                 bothRows=int((cue[a:b + 1] & app[a:b + 1]).sum())),
        stint=dict(blocksPerLap=per_lap(lambda x: True), missedPerLap=per_lap(lambda x: x["missed"]),
                   appliedBlocks=len(app_bl), socEndOfLap=[round(res["soc"][j], 3) for j in last],
                   timeLostEndOfLap=[round(res["t"][j] - t_nocue[j], 2) for j in last],
                   blocks=len(bl), missed=sum(1 for x in bl if x["missed"]),
                   medianBlockS=round(float(np.median(durs)), 2) if durs else None,
                   blocksUnder05=sum(1 for d in durs if d < 0.5 - 1e-9),
                   cueRows=int(cue.sum()), appRows=int(app.sum()), coastRows=int(coast.sum())),
        score=dict(total=r["total"], pace=round(r["pace"], 2), energy=round(r["energy"], 2), chatter=round(r["chatter"], 2),
                   f1pts=round(r["f1pts"], 2), events=r["events"], dt=round(r["dt"], 2), saved=round(r["saved"], 2),
                   minV=round(r["min_v"], 2), fails=r["fails"]),
    )


def main():
    flags = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
    sid = flags.get("stint", "ds1"); lap = int(flags.get("lap", 10)); seed = int(flags.get("seed", 0))
    levels = flags.get("levels", "perfect,typical").split(",")
    out = flags.get("out", OUT_DEFAULT); nw = int(flags.get("workers", 4))
    want = list(MODELS) if flags.get("models", "all") == "all" else flags.get("models").split(",")
    specs, skipped = {}, []
    for mid in want:
        s = resolve(mid)
        if s is None:
            skipped.append(mid)
        else:
            specs[mid] = s
    sc = hs.public()[STINTS[sid]]
    old = None
    if os.path.exists(out):
        txt = open(out, encoding="utf-8").read()
        try:
            old = json.loads(txt[txt.index("{"):txt.rindex("}") + 1])
        except Exception:
            old = None
    if old and (old.get("stint") != sid or old.get("lap") != lap or old.get("seed") != seed):
        print("stint / lap / seed changed: rebuilding %s from scratch" % out)
        old = None
    jobs = [("nocue", None, sid, "perfect", seed)] + [(mid, specs[mid], sid, lv, seed) for mid in specs for lv in levels]
    print("%d runs (%s), skipped (no file yet): %s" % (len(jobs), ", ".join(specs), ", ".join(skipped) or "none"), flush=True)
    t0 = time.time()
    with Pool(min(nw, len(jobs))) as pool:
        res = pool.map(job, jobs, chunksize=1)
    print("runs done in %.0f s" % (time.time() - t0))
    base = [x for x in res if x["mid"] == "nocue"][0]
    lap_arr = np.asarray(sc.lap)
    a, b = int(np.argmax(lap_arr == lap)), int(sc.n - 1 - np.argmax(lap_arr[::-1] == lap))
    D = old or dict(models={})
    D.update(dict(
        schema=1, generator="solution/pres_timeline.py", harness="solution/human_sim.py (our simulated driver; NOT the official score)",
        stint=sid, stintName=STINTS[sid], lap=lap, seed=seed, rows=b - a + 1, firstRow=a, rowS=hs.DT_S,
        updated=time.strftime("%Y-%m-%d %H:%M"),
        brake="".join("1" if x > 1.0 else "0" for x in sc.brk[a:b + 1]),
        lapDistance=[round(float(x), 1) for x in sc.lapd[a:b + 1]],
        lapTime=[round(base["t"][j] - base["t"][a], 2) for j in range(a, b + 1)],
        levelParams={lv: hs.load_levels()[lv] for lv in sorted(set(levels) | set(D.get("levelParams", {})))},
    ))
    D["levelParams"].update({lv: hs.load_levels()[lv] for lv in levels})
    base_last = [int(sc.n - 1 - np.argmax(lap_arr[::-1] == L)) for L in range(1, sc.logged_laps + 1)]
    D["nocue"] = dict(socEndOfLap=[round(base["soc"][j], 3) for j in base_last], score=base["score"]["total"])
    for x in res:
        if x["mid"] == "nocue":
            continue
        sp = specs[x["mid"]]
        m = D["models"].setdefault(x["mid"], {})
        m["file"] = sp["file"]; m["md5"] = sp["md5"]; m["cfg"] = sp.get("cfg"); m["pedal"] = int(bool(sp.get("pedal")))
        m["standin"] = int(bool(sp.get("standin")))
        m.setdefault("levels", {})[x["level"]] = summarise(x, sc, lap, base["t"])
        s = m["levels"][x["level"]]["score"]
        print("%-7s %-8s %-22s total %6.2f  pace %5.2f en %5.2f ch %4.2f f1 %4.2f  dt %+6.2f  minV %6.1f  fails %s  blocks %d missed %d  (%.0fs)" % (
            x["mid"], x["level"], sp["file"], s["total"], s["pace"], s["energy"], s["chatter"], s["f1pts"], s["dt"], s["minV"],
            s["fails"] or "-", m["levels"][x["level"]]["stint"]["blocks"], m["levels"][x["level"]]["stint"]["missed"], x["secs"]))
    D["skipped"] = sorted(set(D.get("skipped", [])) - set(specs) | set(skipped))
    hdr = ("// GENERATED by solution/pres_timeline.py - do not edit by hand. Our human-in-the-loop harness "
           "(solution/human_sim.py), NOT the official score.\n")
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(hdr + "window.TIMELINE = " + json.dumps(D, separators=(",", ":")) + ";\n")
    os.replace(tmp, out)
    print("wrote %s (%.0f KB)" % (out, os.path.getsize(out) / 1024))


if __name__ == "__main__":
    main()
