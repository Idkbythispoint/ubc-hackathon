"""wf_crash_b2b: one module object replays all five public files in sequence (a harness that imports the
strategy once), compared row for row with each file on a fresh module (what test.py does).
usage: wf_crash_b2b.py [path]   (default team_submission.py)"""
import sys
import fastsim as fs, harness

path = sys.argv[1] if len(sys.argv) > 1 else None
track = fs.load_track()
scs = fs.load_public()
alone = {}
for sc in scs:
    m = harness.fresh(path=path)
    st = fs.run(sc, track, step_fn=m.step, record=True)
    alone[sc.name] = (st["rec"]["cue"].copy(), fs.score(sc, track, st)["total"])
for order in (scs, scs[::-1]):
    m = harness.fresh(path=path)
    tot_a = tot_b = 0.0
    for sc in order:
        st = fs.run(sc, track, step_fn=m.step, record=True)
        r = fs.score(sc, track, st)
        diff = int((st["rec"]["cue"] != alone[sc.name][0]).sum())
        print(f"{'fwd' if order is scs else 'rev'} {sc.name:18s} alone {alone[sc.name][1]:6.2f} in sequence {r['total']:6.2f} "
              f"{'FAIL ' + ','.join(r['fails']) if r['fails'] else 'pass'} rows differing {diff}", flush=True)
