"""nnx_build.py [teacher.py] - rebuild nnx_core.py from the CURRENT teacher file (default human_aware.py, which is
still being changed by the safety work) by inserting the neural pieces of the existing nnx_core.py at fixed anchors.
The old core is kept as runs_local/nnx/nnx_core_prev.py.  Afterwards run nnx_check.py (parity with the teacher)."""
import os, sys, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
teacher = sys.argv[1] if len(sys.argv) > 1 else "human_aware.py"
old = open(os.path.join(HERE, "nnx_core.py"), encoding="utf-8").read()
src = open(os.path.join(HERE, teacher), encoding="utf-8").read()


def between(s, a, b):
    i = s.index(a); j = s.index(b, i)
    return s[i:j]


hdr = between(old, '"""nnx_core.py', "driver_mode_v2.py - standalone")
P1 = between(old, "CFG = {}   # <<CFG>>", "def _load_cand(tag):")
_i = old.index("        # neural layer\n"); _j = old.index("\n", old.index("self.n_net = 0; self.n_diff = 0", _i)) + 1
P2 = old[_i:_j]
P3 = between(old, "        # ---- neural decision layer", "        # protection: cand_v10")
P4 = between(old, "        if out:\n            if self.out_prev:\n                self.x_cum", "        if out == self.out_prev:")
P5 = "if NET is not None:\n    _DECIDER = NetDecider(NET)\nif NET_FB is not None:\n    _DECIDER_FB = NetDecider(NET_FB)\n"


def ins_before(s, anchor, text):
    assert s.count(anchor) == 1, anchor
    return s.replace(anchor, text + anchor)


def ins_after(s, anchor, text):
    assert s.count(anchor) == 1, anchor
    return s.replace(anchor, anchor + text)


assert src.startswith('"""driver_mode_v2.py - standalone')
out = '"""' + hdr[3:] + src[3:]
out = ins_before(out, "def _load_cand(tag):", P1)
a2 = "        self.cue_hist = []          # displayed cue per row (for the predicted applied action)\n"
out = ins_after(out, a2, P2)
out = ins_before(out, "        # protection: cand_v10's own protective cues", P3)
out = ins_after(out, "        if out and not self.out_prev:\n            self.nbl += 1\n", P4)
out = ins_before(out, "_POLICY = Policy()\n_LAST_T", P5)
shutil.copy(os.path.join(HERE, "nnx_core.py"), os.path.join(HERE, "runs_local", "nnx", "nnx_core_prev.py"))
open(os.path.join(HERE, "nnx_core.py"), "w", encoding="utf-8").write(out)
print("rebuilt nnx_core.py from", teacher, len(out), "chars")
