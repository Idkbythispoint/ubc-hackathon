"""verify_common.py - shared helpers for the verify_*.py audit scripts (no audited file is changed)."""
import numpy as np
import hind_blocks2 as hb

CAP = []          # one dict per simulate_trace call: step calls, trace, stats


def patch(name):
    """Wrap test.simulate_trace (inside hind_blocks2's cached copy of test.py) to count step calls and keep the trace."""
    off = hb.load(name)[0]
    if getattr(off, "_verify_patched", False):
        return off
    orig = off.simulate_trace

    def st(df, tdf, step_fn, ir_scale=1.0):
        calls = [0]

        def f(tel, trk):
            calls[0] += 1
            return step_fn(tel, trk)
        tr, s = orig(df, tdf, f, ir_scale=ir_scale)
        CAP.append(dict(calls=calls[0], n=len(df), trace=tr, stats=s))
        return tr, s
    off.simulate_trace = st
    off._verify_patched = True
    return off


def dnb_far(name):
    off, row, df, tdf, f1v, laps, lap, dist = hb.load(name)
    dnb = np.array([off.lookup_track_context(tdf, float(x))["dist_to_next_brake_m"] for x in dist])
    return dnb, dnb > 90.0


def events_scorer_rule(cue, dnb):
    """Own re-implementation of test.py 237-245. Returns (booked events, switches beyond 2 left unbooked in the last approach)."""
    prev = 0; cnt = 0; ev = 0
    for t in range(len(cue)):
        cq = 1 if int(cue[t]) > 0 else 0
        if dnb[t] <= 90.0:
            if cq != prev:
                cnt += 1
        else:
            if cnt > 2:
                ev += cnt - 2
            cnt = 0
        prev = cq
    return ev, max(0, cnt - 2)


def events_dp_assumed(cue, far):
    """The cost viterbi_exact's state machine charges (in units of c) for a cue array: starts at cue 0 / count 0,
    a switch on a near row raises the count, the 3rd and later cost 1 each, a far row resets the count for free.
    The last approach IS charged (the DP has no end-of-stint exemption)."""
    prev = 0; k = 0; ev = 0
    for t in range(len(cue)):
        q = int(cue[t])
        if far[t]:
            k = 0
        elif q != prev:
            k += 1
            if k > 2:
                ev += 1
        prev = q
    return ev


def blocks(cue):
    """Independent block finder (run lengths by a plain loop): list of (start, end_exclusive)."""
    out = []; s = None
    for i, x in enumerate(cue):
        if x and s is None:
            s = i
        elif not x and s is not None:
            out.append((s, i)); s = None
    if s is not None:
        out.append((s, len(cue)))
    return out
