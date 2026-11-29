"""human_parity.py - zero-error parity proof of human_sim.py.  Writes runs_local/human_parity.json.

1. Public stints: for each strategy (sub = team_submission.py on all five, v2 = human_dmv2_snapshot.py on all five,
   dme = human_dm_edges copy of dm_edges.py on ds1 / ds5 with p 3.10 / 2.40) the strategy is run through test.py's own
   evaluate_scenario (official module loaded in-process; its plot function replaced by a no-op so no PNG is written)
   and through human_sim with the perfect driver, pedal off and pedal on.  Compared exactly (==): every rounded
   ScenarioResult field (except failure_reason text, rebudget_rmse_kwh, avg_step_ms), the per-row displayed cue,
   and the raw unrounded stats (norm_time_s, norm_energy_kwh, norm_final_soc, min_v, max_p_kw, chatter, spatial_f1).
2. dm_edges copy vs dm_edges.run() itself (in-process, no dump, nothing written): total, parts, events, F1.
3. Generated stints 5400000..5400004 (kind mix): sub and v2 through fastsim.run / fastsim.score and through human_sim's
   generated engine with the perfect driver: total, parts, events, F1, min V, time, SoC compared with ==.
4. Human mode sanity: typical driver seed 0 on the public stints with pedal on vs off (identical results expected,
   because no strategy reads driver_lift) and pre_mismatch == 0 (driver_lift known before step()).
"""
import os, sys, json, dataclasses, importlib.util
import numpy as np
import fastsim as fs
import human_sim as hs

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); DATA = os.path.join(ROOT, "Data for Algorithm")


def official():
    sp = importlib.util.spec_from_file_location("official_test_hpar", os.path.join(ROOT, "test.py"))
    off = importlib.util.module_from_spec(sp); sys.modules["official_test_hpar"] = off; sp.loader.exec_module(off)
    off.plot_scenario_comparison = lambda *a, **k: ""
    cap = []
    orig = off.simulate_trace

    def sim(*a, **k):
        tr, st = orig(*a, **k); cap.append((tr, st)); return tr, st
    off.simulate_trace = sim
    return off, cap


RAW = ("norm_time_s", "norm_energy_kwh", "norm_final_soc", "min_v", "max_p_kw", "chatter_events", "spatial_f1")
SKIP = ("scenario", "failure_reason", "rebudget_rmse_kwh", "avg_step_ms")


def main():
    off, cap = official()
    tdf = off.load_clean_csv(os.path.join(DATA, "track.csv"))
    pub = hs.public(); out = {"public": [], "dme_vs_dm_edges": [], "generated": [], "human_mode": []}
    ok_all = True
    for name, fn, ir, w in off.PUBLIC_DATASETS:
        df = off.load_clean_csv(os.path.join(DATA, fn)); sc = pub[name]
        for strat in ("sub", "v2", "dme"):
            if strat == "dme" and name not in ("ds1_unmanaged", "ds5_time_optimal"):
                continue
            step = hs.make_strategy(strat, sc); cues = []
            keys_seen = set()

            def wstep(tel, trk, step=step, cues=cues):
                keys_seen.update(tel.keys())
                o = step(tel, trk); cues.append(1 if int((o or {}).get("lift_cue", 0)) > 0 else 0); return o
            cap.clear()
            res = dataclasses.asdict(off.evaluate_scenario(name, df, tdf, wstep, ir_scale=ir)[0])
            ost = cap[1][1]
            for pedal in (False, True):
                r = hs.evaluate(sc, strat, "perfect", 0, pedal=pedal, record=True)
                o = r["official"]
                diff = {k: (res[k], o[k]) for k in res if k not in SKIP and res[k] != o.get(k)}
                if res["passed_gate"] != o["passed_gate"]:
                    diff["passed_gate"] = (res["passed_gate"], o["passed_gate"])
                hcue = r["rec"]["cue"].astype(int).tolist()
                cue_eq = hcue == cues
                # raw stats: re-run human_sim's stats (record keeps them in r? recompute from score inputs)
                st = hs.run(sc, hs.track(), step_fn=hs.make_strategy(strat, sc), human=None, pedal=pedal)
                raw = {k: (ost[k], st[k]) for k in RAW if ost[k] != st[k]}
                ok = not diff and cue_eq and not raw
                ok_all &= ok
                row = dict(stint=name, strat=strat, pedal=pedal, ok=ok, field_diffs=diff, cue_equal=cue_eq, raw_diffs=raw,
                           official_total=res["score_total"], human_total=o["score_total"], events=res["chatter_events"],
                           f1=res["spatial_f1"], breakdown=res["score_breakdown"], official_min_v=ost["min_v"],
                           official_keys=sorted(keys_seen))
                out["public"].append(row)
                print("%-17s %-4s pedal %d | official %.2f human %.2f | ev %d F1 %.3f | fields %s cue %s raw %s -> %s" % (
                    name, strat, pedal, res["score_total"], o["score_total"], res["chatter_events"], res["spatial_f1"],
                    "==" if not diff else diff, "==" if cue_eq else "DIFF", "==" if not raw else raw, "OK" if ok else "FAIL"), flush=True)
    # 2. dm_edges copy vs dm_edges.run
    import dm_edges, human_dm_edges as hde
    for name in ("ds1_unmanaged", "ds5_time_optimal"):
        cfg = dict(hde.DME_CFG, p=hde.DME_P[name])
        a = dm_edges.run((name, cfg))
        rr = [x for x in out["public"] if x["stint"] == name and x["strat"] == "dme" and not x["pedal"]][0]
        b = rr["breakdown"]
        ok = (abs(a["total"] - rr["official_total"]) == 0 and a["events"] == rr["events"] and a["f1"] == rr["f1"]
              and a["parts"] == [b["pace_45"], b["energy_25"], b["ergonomics_15"]])
        ok_all &= ok
        out["dme_vs_dm_edges"].append(dict(stint=name, dm_edges=dict(total=a["total"], parts=a["parts"], events=a["events"], f1=a["f1"]),
                                           copy_official=dict(total=rr["official_total"], events=rr["events"], f1=rr["f1"], breakdown=b), ok=ok))
        print("dm_edges.run %-17s total %.2f parts %s ev %d F1 %.3f | copy %.2f ev %d F1 %.3f -> %s" % (
            name, a["total"], a["parts"], a["events"], a["f1"], rr["official_total"], rr["events"], rr["f1"], "OK" if ok else "FAIL"), flush=True)
    # 3. generated stints vs fastsim
    tr = hs.track()
    for seed in range(5400000, 5400005):
        for strat in ("sub", "v2"):
            sc = hs.generated(seed)
            fr = fs.score(sc, tr, fs.run(sc, tr, step_fn=hs.make_strategy(strat, sc)))
            sc2 = hs.generated(seed)
            hr = hs.evaluate(sc2, strat, "perfect", 0, gen_stint=True)
            pairs = dict(total=(fr["total"], hr["total_raw"]),
                         pace=(fr["pace"], hr["pace"]), energy=(fr["energy"], hr["energy"]), chatter=(fr["chatter"], hr["chatter"]),
                         f1=(fr["f1"], hr["f1pts"]), events=(fr["events"], hr["events"]), min_v=(fr["min_v"], hr["min_v"]),
                         dt=(fr["dt"], hr["dt"]), soc=(fr["soc"], hr["soc"]), fails=(fr["fails"], hr["fails"]))
            diff = {k: v for k, v in pairs.items() if v[0] != v[1]}
            ok = not diff; ok_all &= ok
            out["generated"].append(dict(seed=seed, kind=sc.kind, strat=strat, ok=ok, diffs=diff, total=fr["total"], min_v=fr["min_v"],
                                         base_soc=fr["base_soc"]))
            print("gen %d %-9s %-4s fastsim %.4f human %.4f minV %.3f | %s" % (seed, sc.kind, strat, fr["total"], pairs["total"][1], fr["min_v"],
                                                                         "== OK" if ok else diff), flush=True)
    # 4. human mode: pedal on vs off, driver_lift known before step()
    for name, sc in pub.items():
        for strat in ("sub", "v2", "dme"):
            if strat == "dme" and name not in ("ds1_unmanaged", "ds5_time_optimal"):
                continue
            a = hs.evaluate(sc, strat, "typical", 0, pedal=False)
            b = hs.evaluate(sc, strat, "typical", 0, pedal=True)
            same = a["official"] == b["official"] and a["human"] == b["human"]
            ok = same and b["human"]["pre_mismatch"] == 0
            ok_all &= ok
            out["human_mode"].append(dict(stint=name, strat=strat, pedal_same=same, pre_mismatch=b["human"]["pre_mismatch"], total=a["total"]))
            print("typical s0 %-17s %-4s pedal off %.2f on %.2f identical %s pre_mismatch %d" % (
                name, strat, a["total"], b["total"], same, b["human"]["pre_mismatch"]), flush=True)
    out["all_ok"] = bool(ok_all)
    out["v2_snapshot_md5"] = __import__("hashlib").md5(open(os.path.join(HERE, "human_dmv2_snapshot.py"), "rb").read()).hexdigest()
    json.dump(out, open(os.path.join(HERE, "runs_local", "human_parity.json"), "w"), indent=1, default=str)
    print("ALL OK" if ok_all else "SOME CHECK FAILED")


if __name__ == "__main__":
    main()
