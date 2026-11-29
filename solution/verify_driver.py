"""verify_driver.py <name> '<cfg json>' - claims 1 (driver_mode causal, no state between passes), 4 (row values),
lap-seam behaviour of the replay.  run_copy() is a line-by-line copy of driver_mode.run with optional instrumentation;
with all options off it must give the same cue array as driver_mode.run (checked)."""
import os, sys, json, dataclasses, importlib.util
import numpy as np
import hind_blocks2 as hb
import driver_mode as dm
from hind_blocks3 import viterbi_exact
import verify_common as vc

HERE = hb.HERE
DT = 0.1


def run_copy(job, inform=False, log=None):
    name, cfg = job
    p, c, slack, drop = cfg["p"], cfg["c"], cfg.get("slack", 0.0), cfg.get("drop", 9.9)
    off, row, df, tdf, f1v_all, laps, lap_arr, dist_arr = hb.load(name)
    sp = importlib.util.spec_from_file_location("strat_dm", os.path.join(HERE, "cand_v10.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    orig = m.Policy.__dict__["_rowval"]; f = orig.__func__ if isinstance(orig, staticmethod) else orig
    last = [None]; largs = [None]

    def wrap(*a, **k):
        r = f(*a, **k); last[0] = r; largs[0] = a; return r
    m.Policy._rowval = staticmethod(wrap)
    match = cfg.get("match", 0)
    S = dict(lap=None, rows=[], blocks=[], bi=0, on=False, cum=0.0, peak=0.0, cur=None, cues=[], mem=[], err=[], d_off=-1e9, k=-1, tr=[])

    def plan(rows):
        d = np.array([r[0] for r in rows]); v = np.array([r[1] for r in rows]); far = np.array([r[2] for r in rows])
        cue = viterbi_exact(v, c, far)
        if log is not None:
            log["plans"].append(vc.events_dp_assumed(cue, far))
        e = np.diff(np.concatenate([[0], cue, [0]])); on = np.flatnonzero(e == 1); of = np.flatnonzero(e == -1) - 1
        return [(float(d[a]), float(d[b])) for a, b in zip(on, of) if d[b] >= d[a]]

    def step(tel, trk):
        last[0] = None; largs[0] = None
        m.step(tel, trk)
        lap = int(tel["lap"]); d = float(tel["lap_distance_m"]); dnb = float(trk["dist_to_next_brake_m"]); brk = float(tel["brake_pct"])
        win = 10.0 <= dnb <= 85.0 and brk == 0
        fv = (12.8 if win else -4.0) / (laps * 700.0)
        val = (last[0][0] + fv - p * last[0][1]) if last[0] is not None else fv
        thr = float(tel["throttle_pct"])
        if lap != S["lap"]:
            if S["lap"] is not None and len(S["rows"]) > 300:
                S["blocks"] = plan(S["rows"])
                if match:
                    dd = np.array([r[0] for r in S["rows"]]); o = np.argsort(dd)
                    S["mem"].append((dd[o], np.array(S["tr"])[o], S["blocks"]))
                    S["mem"] = S["mem"][-match:]
            S["lap"] = lap; S["rows"] = []; S["bi"] = 0; S["tr"] = []; S["err"] = [0.0] * len(S["mem"]); S["d_off"] = -1e9
        S["rows"].append((d, val, dnb > 90.0)); S["tr"].append((thr, 1.0 if brk > 0 else 0.0))
        if match and S["mem"]:
            for k, (dmm, tm, _b) in enumerate(S["mem"]):
                j = min(len(dmm) - 1, int(np.searchsorted(dmm, d)))
                S["err"][k] += abs(thr - tm[j, 0]) / 100.0 + abs((1.0 if brk > 0 else 0.0) - tm[j, 1])
            kb = len(S["mem"]) - 1
            for k in range(len(S["mem"]) - 1, -1, -1):
                if S["err"][k] < S["err"][kb] - 1e-9:
                    kb = k
            if kb != S["k"] or S["bi"] == 0:
                S["k"] = kb; S["blocks"] = S["mem"][kb][2]
                S["bi"] = 0
                while S["bi"] < len(S["blocks"]) and S["blocks"][S["bi"]][0] < S["d_off"]:
                    S["bi"] += 1
        B = S["blocks"]
        if S["on"]:
            a, b = S["cur"]
            S["cum"] += val; S["peak"] = max(S["peak"], S["cum"])
            if slack <= 0.0:
                if d > b: S["on"] = False
            elif (d > b and val <= 0.0) or d > b + slack or S["cum"] < S["peak"] - drop:
                S["on"] = False
            if not S["on"]:
                S["d_off"] = d
        if not S["on"]:
            while S["bi"] < len(B) and d > B[S["bi"]][1]:
                S["bi"] += 1
            if S["bi"] < len(B):
                a, b = B[S["bi"]]
                if (slack <= 0.0 and d >= a) or (slack > 0.0 and d >= a - slack and (val > 0.0 or d >= a + slack)):
                    S["on"] = True; S["cur"] = (a, b); S["bi"] += 1; S["cum"] = val; S["peak"] = val
        S["cues"].append(1 if S["on"] else 0)
        if log is not None:
            log["val"].append(val); log["acts"].append(last[0] is not None)
            log["save"].append(last[0][0] if last[0] is not None else 0.0); log["loss"].append(last[0][1] if last[0] is not None else 0.0)
            log["ref_now"].append(largs[0][1] if largs[0] is not None else np.nan); log["p_ref"].append(largs[0][2] if largs[0] is not None else np.nan)
            log["kpow"].append(m._POLICY.k_pow); log["cur_blk"].append(S["cur"] if S["on"] else None)
            log["own_cue"].append(int(m._POLICY.prev_out))
        if inform:
            # research variant: tell the policy which cue was really played (its calibration assumes its own)
            pl = 1 if S["on"] else 0
            m._POLICY.prev_coast = bool(pl) and thr > 5.0 and brk <= 1.0
            m._POLICY.prev_out = pl
        return {"lift_cue": 1 if S["on"] else 0}
    r = dataclasses.asdict(off.evaluate_scenario(name, df, tdf, step, ir_scale=row[2], plots_dir=os.environ.get("TEMP", "."))[0])
    cue = np.array(S["cues"][-len(df):], dtype=np.int8)
    return r, cue, len(S["cues"])


def main():
    name = sys.argv[1]; cfg = json.loads(sys.argv[2]); which = sys.argv[3] if len(sys.argv) > 3 else "all"
    off = vc.patch(name)
    base = hb.load(name); _, row, df, tdf, f1v, laps, lap, dist = base
    dnb, far = vc.dnb_far(name)
    res = {"name": name, "cfg": cfg}

    # ---- claim 1a: step calls per evaluate_scenario, and the original driver_mode.run's cue
    del vc.CAP[:]
    r0 = dm.run((name, cfg))
    cue0 = vc.CAP[-1]["trace"]["lift_cue"].values.astype(np.int8)
    res["dm_total"] = r0["total"]; res["dm_events"] = r0["events"]
    res["sim_calls"] = [(cp["calls"], cp["n"]) for cp in vc.CAP]
    # same job again in the same process
    del vc.CAP[:]
    r1 = dm.run((name, cfg)); cue1 = vc.CAP[-1]["trace"]["lift_cue"].values.astype(np.int8)
    res["rerun_same_process_identical"] = bool(np.array_equal(cue0, cue1)); res["rerun_total"] = r1["total"]
    print(json.dumps({k: res[k] for k in ("dm_total", "dm_events", "sim_calls", "rerun_same_process_identical", "rerun_total")}), flush=True)

    # ---- copy is faithful
    log = dict(plans=[], val=[], acts=[], save=[], loss=[], ref_now=[], p_ref=[], kpow=[], cur_blk=[], own_cue=[])
    del vc.CAP[:]
    rc, cuec, ncalls = run_copy((name, cfg), log=log)
    trace_c = vc.CAP[-1]["trace"]
    res["copy_identical_cue"] = bool(np.array_equal(cuec, cue0)); res["copy_total"] = rc["score_total"]; res["copy_S_cues_len"] = ncalls
    print("copy identical:", res["copy_identical_cue"], rc["score_total"], "S['cues'] length", ncalls, "rows", len(df), flush=True)

    # ---- chatter: what the per-lap plans assumed vs what the played cue costs
    ev_own, unb = vc.events_scorer_rule(cue0, dnb)
    res["events_scorer"] = r0["events"]; res["events_own"] = ev_own; res["plans_assumed_sum"] = int(sum(log["plans"]))
    # events in the approaches that contain a lap change vs the others
    e = np.diff(np.concatenate([[1], far.astype(int), [1]])); st = np.flatnonzero(e == -1); en = np.flatnonzero(e == 1)
    lb = set((np.flatnonzero(np.diff(lap) != 0) + 1).tolist())
    ev_seam = ev_other = 0; sw_seam = []
    for a, b in zip(st, en):
        seg = cue0[a:b]; prev = cue0[a - 1] if a > 0 else 0
        sw = int((np.diff(np.r_[prev, seg]) != 0).sum()); ev = max(0, sw - 2) if b < len(cue0) else 0
        if any(a < x < b for x in lb):
            ev_seam += ev; sw_seam.append(sw)
        else:
            ev_other += ev
    res["events_in_seam_approaches"] = ev_seam; res["events_other_approaches"] = ev_other
    res["seam_switches_median"] = float(np.median(sw_seam))
    # ---- seam: blocks alive across a lap change
    bl = vc.blocks(cue0)
    lbs = sorted(lb)
    straddle = [(a, b) for a, b in bl if any(a < x < b for x in lbs)]
    lens = np.array([b - a for a, b in bl])
    j = int(np.argmax(lens)); a, b = bl[j]
    res["blocks"] = len(bl); res["blocks_straddling_lap_change"] = len(straddle)
    res["longest_block_rows"] = int(lens[j]); res["longest_block_from"] = [int(lap[a]), float(dist[a])]; res["longest_block_to"] = [int(lap[b - 1]), float(dist[b - 1])]
    res["blocks_over_100_rows"] = int((lens > 100).sum())
    # rows in a straddling block after the lap change whose block's planned end b belongs to last lap
    carried = [x for x in log["cur_blk"][:]]
    n_carry = 0
    for x in lbs:
        if log["cur_blk"][x] is not None and log["cur_blk"][x - 1] is not None and log["cur_blk"][x] == log["cur_blk"][x - 1]:
            n_carry += 1
    res["lap_changes_with_block_carried_over"] = n_carry
    tt = trace_c["time_s"].values; rowdur = np.diff(np.r_[0.0, tt])
    ln_true = np.array([rowdur[a:b].sum() for a, b in bl]); res["med_block_s_trace"] = float(np.median(ln_true)); res["med_block_s_0.1035"] = float(np.median(lens * 0.1035))
    print(json.dumps({k: res[k] for k in res if k.startswith(("events", "plans", "seam", "blocks", "longest", "lap_changes", "med_"))}), flush=True)

    # ---- claim 4: row values and the policy's view of the played cue
    acts = np.array(log["acts"]); ref_now = np.array(log["ref_now"]); p_ref = np.array(log["p_ref"]); kp = np.array(log["kpow"])
    own = np.array(log["own_cue"])
    ref_log = df["speed_kmh"].values / 3.6
    cum = df["cum_energy_kwh"].values; dE = np.r_[max(0.0, cum[0]), np.maximum(0.0, np.diff(cum))]
    coast_play = (cue0 > 0) & acts
    mism = coast_play & (own == 0)
    res["acting_rows"] = int(acts.sum()); res["played_coast_rows"] = int(coast_play.sum()); res["played_coast_but_policy_cue_off"] = int(mism.sum())
    res["ref_now_abs_err_mean_acting"] = float(np.nanmean(np.abs(ref_now[acts] - ref_log[acts])))
    pe = p_ref * DT / 3600.0
    sel = acts & (dE > 0) & (dE < 0.003)
    res["p_ref_energy_ratio_acting"] = float(pe[sel].sum() / dE[sel].sum())
    res["kpow_median"] = float(np.median(kp)); res["kpow_last"] = float(kp[-1])
    save = np.array(log["save"]); loss = np.array(log["loss"])
    res["sum_save_on_coast"] = float(save[coast_play].sum()); res["sum_loss_on_coast"] = float(loss[coast_play].sum())
    res["actual_soc_gain"] = rc["final_soc_pct"] - rc["orig_final_soc_pct"]; res["actual_time_delta"] = rc["sim_time_s"] - rc["orig_time_s"]
    res["save_min"] = float(save[acts].min()); res["loss_min"] = float(loss[acts].min())
    print(json.dumps({k: res[k] for k in ("acting_rows", "played_coast_rows", "played_coast_but_policy_cue_off", "ref_now_abs_err_mean_acting",
                                          "p_ref_energy_ratio_acting", "kpow_median", "kpow_last", "sum_save_on_coast", "sum_loss_on_coast",
                                          "actual_soc_gain", "actual_time_delta", "save_min", "loss_min")}), flush=True)
    # same quantities under the policy's own cue (hb.record without forcing)
    log2 = dict(kp=[], pr=[])
    sp = importlib.util.spec_from_file_location("strat_v", os.path.join(HERE, "cand_v10.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    orig = m.Policy.__dict__["_rowval"]; f = orig.__func__ if isinstance(orig, staticmethod) else orig
    la = [None]

    def wrap(*a, **k):
        la[0] = a; return f(*a, **k)
    m.Policy._rowval = staticmethod(wrap)

    def st2(tel, trk):
        la[0] = None; o = m.step(tel, trk); log2["kp"].append(m._POLICY.k_pow); log2["pr"].append(la[0][2] if la[0] is not None else np.nan); return o
    off.simulate_trace(df, tdf, st2, ir_scale=row[2])
    pr2 = np.array(log2["pr"]); kp2 = np.array(log2["kp"])
    res["own_cue_p_ref_energy_ratio_acting"] = float((pr2[sel] * DT / 3600.0).sum() / dE[sel].sum()); res["own_cue_kpow_median"] = float(np.median(kp2))
    print(json.dumps({k: res[k] for k in ("own_cue_p_ref_energy_ratio_acting", "own_cue_kpow_median")}), flush=True)

    # ---- record(forced=...) plays the forced cue
    del vc.CAP[:]
    recf = hb.record(name, forced=cue0)
    res["record_forced_plays_forced"] = bool(np.array_equal(vc.CAP[-1]["trace"]["lift_cue"].values, cue0.astype(int)))
    res["record_forced_calls"] = vc.CAP[-1]["calls"]
    res["record_forced_save_vs_driver_save_maxdiff"] = float(np.abs(recf[:, 1] - save).max())
    print(json.dumps({k: res[k] for k in ("record_forced_plays_forced", "record_forced_calls", "record_forced_save_vs_driver_save_maxdiff")}), flush=True)

    # ---- research variant: policy told the played cue
    del vc.CAP[:]
    log3 = dict(plans=[], val=[], acts=[], save=[], loss=[], ref_now=[], p_ref=[], kpow=[], cur_blk=[], own_cue=[])
    ri, cuei, _ = run_copy((name, cfg), inform=True, log=log3)
    pr3 = np.array(log3["p_ref"])
    res["inform_total"] = ri["score_total"]; res["inform_parts"] = list(ri["score_breakdown"].values()); res["inform_events"] = ri["chatter_events"]
    res["inform_p_ref_energy_ratio_acting"] = float((pr3[sel] * DT / 3600.0).sum() / dE[sel].sum()); res["inform_kpow_median"] = float(np.median(log3["kpow"]))
    res["dm_parts"] = r0["parts"]
    print(json.dumps({k: res[k] for k in ("dm_total", "dm_parts", "inform_total", "inform_parts", "inform_events", "inform_p_ref_energy_ratio_acting", "inform_kpow_median")}), flush=True)

    # ---- claim 1b: perturb rows after N, cues up to N must not change
    rng = np.random.default_rng(3)
    lb_list = sorted(lb)
    Ns = [lb_list[7] - 1, lb_list[7], lb_list[7] + 150]          # last row of lap 8, first row of lap 9, mid lap 9
    pert = []
    for N in Ns:
        d2 = df.copy()
        k = np.arange(N + 1, len(df))
        d2.loc[k, "throttle_pct"] = rng.uniform(0, 100, len(k))
        d2.loc[k, "brake_pct"] = np.where(rng.random(len(k)) < 0.2, rng.uniform(0, 60, len(k)), 0.0)
        d2.loc[k, "bus_current_a"] = rng.uniform(0, 300, len(k))
        d2.loc[k, "speed_kmh"] = df["speed_kmh"].values[k] * rng.uniform(0.8, 1.2, len(k))
        hb._c[name] = (base[0], base[1], d2) + tuple(base[3:])
        del vc.CAP[:]
        try:
            dm.run((name, cfg))
        finally:
            hb._c[name] = base
        cp = vc.CAP[-1]["trace"]["lift_cue"].values.astype(np.int8)
        pert.append(dict(N=int(N), lap=int(lap[N]), dist=float(dist[N]), prefix_identical=bool(np.array_equal(cp[:N + 1], cue0[:N + 1])),
                         rows_changed_after=int((cp[N + 1:] != cue0[N + 1:]).sum())))
        print(json.dumps(pert[-1]), flush=True)
    res["perturb"] = pert
    json.dump(res, open(os.path.join(HERE, "runs_local", "verify_driver_%s.json" % name), "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
