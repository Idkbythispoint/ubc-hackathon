"""nnx_export.py <net.json> <model> <out.py> [extra cfg json]
Write a standalone strategy file: a copy of nnx_core.py with the model's CONFIG overrides (nnx_lib.MODELS[model]
cfg, plus optional extra JSON) in CFG and the network weights in NET.  Run time needs numpy only (and cand_v10.py
in the same folder, as for driver_mode_v2.py / human_aware.py)."""
import sys, os, json
import nnx_lib as L

note = [a[7:] for a in sys.argv if a.startswith("--note=")]
fb = [a[5:] for a in sys.argv if a.startswith("--fb=")]
sys.argv = [a for a in sys.argv if not a.startswith("--note=") and not a.startswith("--fb=")]
net_path, model, out = sys.argv[1], sys.argv[2], sys.argv[3]
extra = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
src = open(os.path.join(L.HERE, "nnx_core.py"), encoding="utf-8").read()
cfg = dict(L.MODELS[model]["cfg"]); cfg.update(extra)
net = L.to_json(L.load_net(net_path))
a = "CFG = {}   # <<CFG>>  (export writes the model's CONFIG overrides here)"
b = "NET = None   # <<NET>>  (export writes the weights here)"
assert src.count(a) == 1 and src.count(b) == 1
src = src.replace(a, "CFG = %r   # model %s (written by nnx_export.py)" % (cfg, model))
src = src.replace(b, "NET = %s   # from %s" % (json.dumps(net), os.path.basename(net_path)))
if fb:
    c = "NET_FB = None   # <<NETFB>>"
    assert src.count(c) == 1
    src = src.replace(c, "NET_FB = %s   # from %s;" % (json.dumps(L.to_json(L.load_net(fb[0]))), os.path.basename(fb[0])))
hdr = ('"""%s - neural model %s (research; NOT the submission).  Written by nnx_export.py from %s.\n'
       'Network: %d -> %s tanh MLP deciding the per-row desired cue; hard rules on top (see below).\n'
       'Official keys only unless CONFIG obs = "pedal" (then reads the added key driver_lift when present).\n%s\n') % (
    os.path.basename(out), model, os.path.basename(net_path), len(net["mu"]), " -> ".join(str(len(x)) for x in net["b"]),
    ("NOTE: " + note[0] + "\n") if note else "")
assert src.startswith('"""')
src = hdr + src[3:]
open(out, "w", encoding="utf-8").write(src)
print("wrote", out, "cfg", cfg)
