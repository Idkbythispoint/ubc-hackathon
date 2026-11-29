"""merge_lib.py - helpers for driver_mode_v2.py: fresh copies with CONFIG overrides, fastsim runs, driver-rule check."""
import os, json
import numpy as np
import fastsim as fs
import harness as h

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.join(HERE, "driver_mode_v2.py")


def fresh_v2(cfg=None, path=V2):
    return h.fresh(path=path, **(cfg or {}))


def rules(cue, t_after, lap):
    """Driver-rule check on the scorer's clock.  cue: 0/1 per row; t_after: simulated time after each row
    (fastsim rec['time'] / test.py trace time_s); lap: lap of each row.  A block's duration is the scorer
    time of its rows (= packet time of the row after it minus packet time of its first row)."""
    cue = np.asarray(cue).astype(int); t_after = np.asarray(t_after, dtype=float); lap = np.asarray(lap).astype(int)
    dt = np.diff(np.concatenate([[0.0], t_after]))
    cs = np.concatenate([[0.0], np.cumsum(dt)])
    e = np.diff(np.concatenate([[0], cue, [0]])); on = np.flatnonzero(e == 1); of = np.flatnonzero(e == -1)   # [on, of)
    n = len(cue)
    if len(on) == 0:
        return dict(blocks=0, max_bpl=0, mean_bpl=0.0, min_block_s=None, min_gap_s=None, n_short_block=0, n_short_gap=0,
                    min_block_rows=None, min_gap_rows=None, end_block=False, dt_min=float(dt.min()), dt_q=None)
    dur = cs[of] - cs[on]
    gap = cs[on[1:]] - cs[of[:-1]] if len(on) > 1 else np.array([])
    end_block = bool(of[-1] == n)                 # last block cut by the end of the stint
    dur_in = dur[:-1] if end_block else dur
    laps = int(lap.max())
    bpl = np.bincount(lap[on], minlength=laps + 1)[1:]
    return dict(blocks=int(len(on)), max_bpl=int(bpl.max()), mean_bpl=float(len(on) / max(1, laps)),
                min_block_s=float(dur_in.min()) if len(dur_in) else None, min_gap_s=float(gap.min()) if len(gap) else None,
                n_short_block=int((dur_in < 0.5).sum()), n_short_gap=int((gap < 0.5).sum()),
                min_block_rows=int((of - on)[:-1 if end_block else None].min()) if len(dur_in) else None,
                min_gap_rows=int((on[1:] - of[:-1]).min()) if len(gap) else None,
                end_block=end_block, end_block_s=float(dur[-1]) if end_block else None,
                laps_over12=int((bpl > 12).sum()), dt_min=float(dt.min()),
                short_rows_blocks=[(int(a), int(b - a)) for a, b, x in zip(on, of, dur) if x < 0.5][:10])


def run_v2(sc, track, cfg=None):
    m = fresh_v2(cfg)
    st = fs.run(sc, track, step_fn=m.step, record=True)
    rec = st.pop("rec")
    r = fs.score(sc, track, st)
    P = m._POLICY
    rr = rules(rec["cue"], rec["time"], sc.lap)
    return dict(r=r, rules=rr, viol=dict(P.viol), n=dict(P.n), log=P.log, max_p=st["max_p_kw"])


def fmt(name, x):
    r, q = x["r"], x["rules"]
    return ("%-17s %6.2f | pace %5.2f en %5.2f ch %4.2f F1pt %4.2f | ev %4d | dt %6.2f | soc %5.2f->%5.2f | minV %6.1f | %s | "
            "bpl max %2d mean %4.1f | min block %.3fs gap %.3fs (<0.5: %d/%d) | viol %s | n %s" % (
                name, r["total"], r["pace"], r["energy"], r["chatter"], r["f1"], r["events"], r["dt"], r["base_soc"], r["soc"], r["min_v"],
                ",".join(r["fails"]) or "PASS", q["max_bpl"], q["mean_bpl"], q["min_block_s"] or 0, q["min_gap_s"] or 0,
                q["n_short_block"], q["n_short_gap"], x["viol"], {k: v for k, v in x["n"].items() if k not in ("rows",)}))
