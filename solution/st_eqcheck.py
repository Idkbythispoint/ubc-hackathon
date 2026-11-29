"""st_eqcheck.py - check that human_aware.py with obs "cue" + lead 0 plays exactly driver_mode_v2.py's cue
(human-in-the-loop harness engine; rows compared one by one).
  st_eqcheck.py <level> [seed] [gen_seed ...]"""
import sys
import numpy as np
import human_sim as hs
import ha_eval as he
level = sys.argv[1]; seed = int(sys.argv[2]) if len(sys.argv) > 2 else 0
scs = [(k, v, False) for k, v in hs.public().items()] + [(str(g), hs.generated(int(g)), True) for g in sys.argv[3:]]
for name, sc, gen in scs:
    cues = []
    for spec in ({"file": "driver_mode_v2.py"}, {"file": "human_aware.py", "cfg": {"obs": "cue", "lead": 0}}):
        m = he.make(spec)
        rng = np.random.default_rng([1 if gen else 0, int(sc.sid), seed])
        st = hs.run(sc, hs.track(), step_fn=m.step, human=hs.load_levels()[level], rng=rng, ocv=hs.fs.ocv if gen else hs.ocv_test, record=True)
        cues.append(np.array(st["rec"]["cue"]))
    print(name, "rows", len(cues[0]), "differ", int((cues[0] != cues[1]).sum()))
