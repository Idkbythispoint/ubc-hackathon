"""demo_render.py <trace.npz> <out.mp4> [workers] [laps,comma] [still frame indices]: race demo video from demo_trace.py's output.
Segments: title card, the chosen lap(s) at 2x, the whole stint at 30x, result card.
Everything shown is the scorer's own simulation (test.py simulate_trace): blue = with lift cues, orange = no cues."""
import os, sys, json, subprocess, tempfile
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FFMpegWriter
from multiprocessing import Pool

BG, SURF, INK, INK2, MUTED, GRID = "#0d0d0d", "#1a1a19", "#f0efec", "#c3c2b7", "#898781", "#2c2c2a"
BLUE, ORANGE, AMBER, CRIT, TRACK = "#3987e5", "#d95926", "#fab219", "#d03b3b", "#3b3b38"
FPS = 30
REASON = {0: "", 1: "pulse before the braking zone", 2: "row mode: lifting where it pays", 3: "voltage guard", 4: "hold", 5: "reserve guard", 6: "start"}
D = None

def load(path):
    global D
    z = np.load(path, allow_pickle=True)
    D = {k: z[k] for k in z.files}
    D["res"] = json.loads(str(D["res"]))
    D["name"] = str(D["name"])
    n = len(D["lap"])
    D["n"] = n
    # lowest bus voltage over about one lap (the raw 10 Hz trace is a band of sag spikes)
    for k in ("volt_o", "volt_m"):
        v = D[k]; w = 650
        D[k + "_min"] = np.array([v[max(0, i - w + 1): i + 1].min() for i in range(n)])
    D["gap"] = D["t_m"] - D["t_o"]                  # seconds behind the no-cue car at the same point of the track
    D["dsoc"] = D["soc_m"] - D["soc_o"]
    D["laps"] = int(D["lap"].max())
    return D

def schedule(laps):
    """List of frames: (kind, payload)."""
    fr = [("title", None)] * (FPS * 4)
    for lap in laps:
        idx = np.where(D["lap"] == lap)[0]
        t0, t1 = D["t_m"][idx[0]], D["t_m"][idx[-1]]
        for t in np.arange(t0, t1, 2.0 / FPS):
            fr.append(("lap", (lap, float(t))))
    for t in np.arange(0.0, max(D["t_m"][-1], D["t_o"][-1]) + 1.0, 1.0):
        fr.append(("race", float(t)))
    fr += [("race", float(max(D["t_m"][-1], D["t_o"][-1])))] * FPS
    fr += [("end", None)] * (FPS * 7)
    return fr

def base_fig():
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100, facecolor=BG)
    return fig

def panel(fig, rect):
    ax = fig.add_axes(rect, facecolor=SURF)
    for s in ax.spines.values(): s.set_visible(False)
    ax.tick_params(colors=MUTED, labelsize=9, length=0)
    return ax

def xy(d):
    # the circuit is tall and narrow: turn it a quarter so it fills the panel
    return np.interp(d, D["trk_d"], D["trk_z"]), np.interp(d, D["trk_d"], D["trk_x"])

def draw_map(fig, rect, i_m, i_o, lap_rows_cue, show_lamp, cue_on, reason):
    bgax = fig.add_axes(rect, facecolor=SURF); bgax.set_xticks([]); bgax.set_yticks([])
    for sp in bgax.spines.values(): sp.set_visible(False)
    x0, y0, w, h = rect
    ax = fig.add_axes([x0 + 0.01, y0 + 0.09, w - 0.02, h - 0.22], facecolor="none"); ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values(): sp.set_visible(False)
    tx, tz = xy(D["trk_d"])
    ax.plot(np.r_[tx, tx[0]], np.r_[tz, tz[0]], color=TRACK, lw=9, solid_capstyle="round", zorder=1)
    seg = np.where(D["trk_bz"] > 0, 1.0, np.nan)
    ax.plot(tx * seg, tz * seg, color="#5c5b56", lw=9, solid_capstyle="butt", zorder=2)
    if lap_rows_cue is not None and len(lap_rows_cue):
        cx, cz = xy(D["lapd"][lap_rows_cue])
        ax.scatter(cx, cz, s=9, color=AMBER, zorder=3, linewidths=0)
    for i, col in ((i_o, ORANGE), (i_m, BLUE)):
        px, pz = xy(D["lapd"][i])
        ax.scatter([px], [pz], s=190, color=col, edgecolors=SURF, linewidths=2.2, zorder=5)
    ax.set_aspect("equal"); ax.margins(0.06)
    yl = y0 + 0.045
    for xx, sym, col, fs, lab in ((0.035, "●", BLUE, 15, "with lift cues"), (0.155, "●", ORANGE, 15, "no cues"),
                                  (0.235, "●", AMBER, 9, "cue given this lap"), (0.385, "━", "#5c5b56", 12, "braking zone")):
        fig.text(xx, yl, sym, color=col, fontsize=fs, va="center")
        fig.text(xx + 0.018 + (0.012 if sym == "━" else 0.0), yl, lab, color=INK2, fontsize=11, va="center")
    if show_lamp:
        la = fig.add_axes([x0 + 0.012, y0 + h - 0.125, 0.062, 0.110], facecolor="none"); la.set_xticks([]); la.set_yticks([])
        for sp in la.spines.values(): sp.set_visible(False)
        la.scatter([0.5], [0.5], s=2300, color=AMBER if cue_on else "#33322f", linewidths=0); la.set_xlim(0, 1); la.set_ylim(0, 1)
        la.text(0.5, 0.5, "LIFT", color="#0b0b0b" if cue_on else MUTED, fontsize=12, fontweight="bold", ha="center", va="center")
        fig.text(x0 + 0.085, y0 + h - 0.07, REASON.get(int(reason), "") if cue_on else "", color=INK2, fontsize=12, va="center")
    return ax

def tiles(fig, x0, y, w, items):
    """Row of stat tiles: (label, value, sub)."""
    k = len(items); gap = 0.012; tw = (w - gap * (k - 1)) / k
    for j, (lab, val, sub) in enumerate(items):
        ax = fig.add_axes([x0 + j * (tw + gap), y, tw, 0.13], facecolor=SURF); ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values(): s.set_visible(False)
        ax.text(0.08, 0.80, lab, color=MUTED, fontsize=10, transform=ax.transAxes, va="center")
        ax.text(0.08, 0.45, val, color=INK, fontsize=21, fontweight="bold", transform=ax.transAxes, va="center")
        ax.text(0.08, 0.13, sub, color=INK2, fontsize=9.5, transform=ax.transAxes, va="center")

def header(fig, right):
    fig.text(0.02, 0.955, "FSAE EV endurance stint · lift-and-coast cue policy", color=INK, fontsize=15, fontweight="bold", va="center")
    fig.text(0.98, 0.955, right, color=INK2, fontsize=12, va="center", ha="right")

def rows_at(t):
    i_m = min(D["n"] - 1, int(np.searchsorted(D["t_m"], t)))
    i_o = min(D["n"] - 1, int(np.searchsorted(D["t_o"], t)))
    return i_m, i_o

def frame_lap(fig, lap, t):
    i_m, i_o = rows_at(t)
    idx = np.where(D["lap"] == lap)[0]; a = idx[0]
    i_m = min(max(i_m, a), idx[-1])
    mode = "row mode" if D["rowmode"][i_m] else "pulse mode"
    header(fig, "Lap %d of %d · 2× speed · %s" % (lap, D["laps"], mode))
    done = np.arange(a, i_m + 1); cued = done[D["cue"][done] > 0]
    draw_map(fig, [0.02, 0.05, 0.50, 0.86], i_m, i_o, cued, True, bool(D["cue"][i_m]), D["reason"][i_m])
    tiles(fig, 0.54, 0.78, 0.44, [
        ("Speed", "%.0f km/h" % D["v_m"][i_m], "no cues: %.0f km/h here" % D["v_o"][i_m]),
        ("Time given up", "%+.2f s" % D["gap"][i_m], "since the start, same point"),
        ("Charge saved", "%+.1f %%" % D["dsoc"][i_m], "of the battery, so far"),
    ])
    ax = panel(fig, [0.59, 0.11, 0.39, 0.59])
    d = D["lapd"][idx]
    ax.plot(d, D["v_o"][idx], color=ORANGE, lw=1.6, alpha=0.35, zorder=2)
    k = i_m - a + 1
    ax.plot(d[:k], D["v_o"][idx][:k], color=ORANGE, lw=2, zorder=3, label="no cues")
    ax.plot(d[:k], D["v_m"][idx][:k], color=BLUE, lw=2, zorder=4, label="with lift cues")
    ax.scatter([d[k - 1]], [D["v_m"][idx][k - 1]], s=70, color=BLUE, edgecolors=SURF, linewidths=2, zorder=5)
    vmax = float(max(D["v_o"].max(), D["v_m"].max())); top = vmax * 1.16
    c = D["cue"][idx][:k] > 0
    ax.fill_between(d[:k], 0, top * 0.045, where=c, color=AMBER, step="mid", zorder=3, linewidth=0)
    bz = D["brake"][idx] > 1.0
    ax.fill_between(d, top * 0.955, top, where=bz, color="#5c5b56", step="mid", zorder=3, linewidth=0)
    ax.set_xlim(0, float(D["trk_d"].max())); ax.set_ylim(0, top)
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
    ax.set_xlabel("distance round the lap (m)", color=MUTED, fontsize=10); ax.set_ylabel("speed (km/h)", color=MUTED, fontsize=10)
    from matplotlib.patches import Patch
    h_, l_ = ax.get_legend_handles_labels()
    h_ += [Patch(color=AMBER), Patch(color="#5c5b56")]; l_ += ["lift cue on", "driver on the brakes"]
    fig.legend(h_, l_, loc="lower left", bbox_to_anchor=(0.58, 0.715), frameon=False, fontsize=10, labelcolor=INK2, ncol=4, handlelength=1.3, columnspacing=1.2)

def frame_race(fig, t):
    i_m, i_o = rows_at(t)
    lap = int(D["lap"][i_m])
    fin_m, fin_o = t >= D["t_m"][-1], t >= D["t_o"][-1]
    header(fig, "Whole stint · 30× speed · lap %d of %d" % (lap, D["laps"]))
    a = np.where(D["lap"] == lap)[0][0]
    done = np.arange(a, i_m + 1); cued = done[D["cue"][done] > 0]
    draw_map(fig, [0.02, 0.05, 0.50, 0.86], i_m, i_o, cued, False, False, 0)
    lim_m = np.searchsorted(D["t_m"], t, side="right"); lim_o = np.searchsorted(D["t_o"], t, side="right")
    lim_m = max(1, min(D["n"], lim_m)); lim_o = max(1, min(D["n"], lim_o))
    low_m = float(D["volt_m"][:lim_m].min()); low_o = float(D["volt_o"][:lim_o].min())
    tiles(fig, 0.54, 0.78, 0.44, [
        ("Race time", "%d:%04.1f" % (int(min(t, D["t_m"][-1]) // 60), min(t, D["t_m"][-1]) % 60), "finished" if fin_m else "lap %d of %d" % (lap, D["laps"])),
        ("Time given up", "%+.1f s" % D["gap"][i_m], "against the no-cue run"),
        ("Charge saved", "%+.1f %%" % D["dsoc"][i_m], "of the battery"),
    ])
    tm, to = D["t_m"] / 60.0, D["t_o"] / 60.0; tend = max(tm[-1], to[-1])
    ax = panel(fig, [0.585, 0.43, 0.395, 0.27])
    ax.axhline(2.0, color=CRIT, lw=1.2, ls=(0, (4, 3)), zorder=2)
    ax.text(0.2, 5.0, "2 % reserve: below it the run scores zero", color=INK2, fontsize=9, va="bottom", zorder=3)
    ax.plot(to[:lim_o], D["soc_o"][:lim_o], color=ORANGE, lw=2, zorder=3)
    ax.plot(tm[:lim_m], D["soc_m"][:lim_m], color=BLUE, lw=2, zorder=4)
    so, sm = float(D["soc_o"][lim_o - 1]), float(D["soc_m"][lim_m - 1])
    ax.scatter([to[lim_o - 1]], [so], s=60, color=ORANGE, edgecolors=SURF, linewidths=2, zorder=5)
    ax.scatter([tm[lim_m - 1]], [sm], s=60, color=BLUE, edgecolors=SURF, linewidths=2, zorder=6)
    off = 7.0 if sm - so < 14 else 0.0
    ax.text(tm[lim_m - 1] + 0.35, sm + off, "with cues %.1f %%" % sm, color=INK, fontsize=10, va="center")
    ax.text(to[lim_o - 1] + 0.35, so - off, "no cues %.1f %%" % so, color=INK, fontsize=10, va="center")
    ax.set_xlim(0, tend * 1.30); ax.set_ylim(-8, 104); ax.set_yticks([0, 25, 50, 75, 100]); ax.set_xticks([0, 5, 10, 15, 20])
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True); ax.set_title("Battery charge (%)", color=INK2, fontsize=11, loc="left", pad=6)
    ax2 = panel(fig, [0.585, 0.08, 0.395, 0.27])
    ax2.axhline(392.0, color=CRIT, lw=1.2, ls=(0, (4, 3)), zorder=2)
    ax2.text(0.2, 395.0, "392 V cutoff: below it the run scores zero", color=INK2, fontsize=9, va="bottom", zorder=3)
    ax2.plot(to[:lim_o], D["volt_o_min"][:lim_o], color=ORANGE, lw=2, zorder=3)
    ax2.plot(tm[:lim_m], D["volt_m_min"][:lim_m], color=BLUE, lw=2, zorder=4)
    vo, vm = float(D["volt_o_min"][lim_o - 1]), float(D["volt_m_min"][lim_m - 1])
    ax2.scatter([to[lim_o - 1]], [vo], s=60, color=ORANGE, edgecolors=SURF, linewidths=2, zorder=5)
    ax2.scatter([tm[lim_m - 1]], [vm], s=60, color=BLUE, edgecolors=SURF, linewidths=2, zorder=6)
    off = 9.0 if vm - vo < 18 else 0.0
    ax2.text(tm[lim_m - 1] + 0.35, vm + off, "with cues, lowest %.0f V" % low_m, color=INK, fontsize=10, va="center")
    ax2.text(to[lim_o - 1] + 0.35, vo - off, "no cues, lowest %.0f V" % low_o, color=INK, fontsize=10, va="center")
    lo = min(380.0, float(min(D["volt_o"].min(), D["volt_m"].min())) - 8.0)
    ax2.set_xlim(0, tend * 1.30); ax2.set_ylim(lo, float(max(D["volt_o_min"].max(), D["volt_m_min"].max())) + 12); ax2.set_xticks([0, 5, 10, 15, 20])
    ax2.grid(axis="y", color=GRID, lw=0.8); ax2.set_axisbelow(True)
    ax2.set_title("Bus voltage, lowest over the last lap (V)", color=INK2, fontsize=11, loc="left", pad=6); ax2.set_xlabel("race time (min)", color=MUTED, fontsize=10)

def frame_title(fig):
    r = D["res"]
    fig.text(0.5, 0.66, "Lift-and-coast cue policy", color=INK, fontsize=34, fontweight="bold", ha="center")
    fig.text(0.5, 0.57, "race demo · BC Hacks FSAE EV challenge", color=INK2, fontsize=18, ha="center")
    fig.text(0.5, 0.42, "Dataset “%s”: a %d-lap stint replayed in the challenge's own simulator (test.py)." % (D["name"], D["laps"]), color=INK2, fontsize=14, ha="center")
    fig.text(0.5, 0.36, "Orange drives the logged lap times with no cues. Blue gets a LIFT cue from the policy, 10 times a second.", color=INK2, fontsize=14, ha="center")
    fig.text(0.5, 0.30, "While the cue is on the car coasts instead of accelerating: that saves energy and costs time.", color=INK2, fontsize=14, ha="center")

def frame_end(fig):
    r = D["res"]; b = r["score_breakdown"]
    ok_o = (float(D["o_soc"]) >= 2.0) and (float(D["o_minv"]) >= 392.0)
    fig.text(0.5, 0.86, "Result of this stint", color=INK, fontsize=28, fontweight="bold", ha="center")
    fig.text(0.5, 0.80, "“%s”, scored by test.py (85 points available from the simulator)" % D["name"], color=INK2, fontsize=13, ha="center")
    cols = [0.30, 0.52, 0.76]
    fig.text(cols[1], 0.70, "●", color=ORANGE, fontsize=16, ha="right", va="center"); fig.text(cols[1] + 0.008, 0.70, "no cues", color=INK, fontsize=15, va="center", fontweight="bold")
    fig.text(cols[2], 0.70, "●", color=BLUE, fontsize=16, ha="right", va="center"); fig.text(cols[2] + 0.008, 0.70, "with lift cues", color=INK, fontsize=15, va="center", fontweight="bold")
    rows = [
        ("Race time", "%.1f s" % float(D["o_time"]), "%.1f s  (%+.1f s)" % (float(D["m_time"]), float(D["m_time"]) - float(D["o_time"]))),
        ("Battery at the finish", "%.1f %%" % float(D["o_soc"]), "%.1f %%" % float(D["m_soc"])),
        ("Lowest bus voltage", "%.0f V" % float(D["o_minv"]), "%.0f V" % float(D["m_minv"])),
        ("Safety gates (2 % reserve, 392 V)", "passed" if ok_o else "FAILED", "passed" if r["failure_reason"] in ("PASS", "", None) or str(r["failure_reason"]).upper().startswith("PASS") else "FAILED"),
        ("Score", "0.00" if not ok_o else "not scored here", "%.2f of 85" % float(r["score_total"])),
    ]
    y = 0.61
    for lab, a, c in rows:
        fig.text(0.12, y, lab, color=INK2, fontsize=15, va="center")
        fig.text(cols[1] - 0.012, y, a, color=INK, fontsize=17, va="center", fontweight="bold" if a == "FAILED" else "normal")
        fig.text(cols[2] - 0.012, y, c, color=INK, fontsize=17, va="center", fontweight="bold" if lab == "Score" else "normal")
        fig.add_artist(plt.Line2D([0.12, 0.92], [y - 0.04, y - 0.04], color=GRID, lw=1))
        y -= 0.08
    fig.text(0.12, 0.17, "Points with cues: pace %.2f of 45 · energy %.2f of 25 · driver ergonomics %.2f of 15" % (b["pace_45"], b["energy_25"], b["ergonomics_15"]), color=INK2, fontsize=13)
    fig.text(0.12, 0.12, "One of five public stints; the hidden judging stint is not available to us.", color=MUTED, fontsize=12)

def render_chunk(args):
    path, k0, k1, out, laps = args
    load(path); fr = schedule(laps)
    fig = base_fig()
    w = FFMpegWriter(fps=FPS, codec="libx264", extra_args=["-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium"])
    with w.saving(fig, out, dpi=100):
        for k in range(k0, k1):
            fig.clf(); fig.set_facecolor(BG)
            kind, p = fr[k]
            if kind == "title": frame_title(fig)
            elif kind == "lap": frame_lap(fig, p[0], p[1])
            elif kind == "race": frame_race(fig, p)
            else: frame_end(fig)
            w.grab_frame(facecolor=BG)
    plt.close(fig)
    return out

if __name__ == "__main__":
    path, out = sys.argv[1], sys.argv[2]
    nw = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    load(path)
    if len(sys.argv) > 4 and sys.argv[4]:
        laps = [int(x) for x in sys.argv[4].split(",")]
    else:
        laps = [D["laps"] // 2 + 1]
    fr = schedule(laps); n = len(fr)
    print("laps", laps, "frames", n, "= %.0f s" % (n / FPS), flush=True)
    if len(sys.argv) > 5:                       # still frames for a look: indices
        for k in [int(x) for x in sys.argv[5].split(",")]:
            fig = base_fig(); kind, p = fr[min(k, n - 1)]
            {"title": lambda: frame_title(fig), "lap": lambda: frame_lap(fig, p[0], p[1]), "race": lambda: frame_race(fig, p), "end": lambda: frame_end(fig)}[kind]()
            fig.savefig(out.replace(".mp4", "_%05d.png" % k), facecolor=BG, dpi=100); plt.close(fig)
        sys.exit()
    tmp = tempfile.mkdtemp(prefix="demo_")
    edges = np.linspace(0, n, nw * 3 + 1).astype(int)
    jobs = [(path, int(edges[j]), int(edges[j + 1]), os.path.join(tmp, "c%04d.mp4" % j), laps) for j in range(len(edges) - 1) if edges[j + 1] > edges[j]]
    with Pool(nw) as pool:
        outs = pool.map(render_chunk, jobs, chunksize=1)
    lst = os.path.join(tmp, "list.txt")
    open(lst, "w").write("".join("file '%s'\n" % o for o in outs))
    subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out])
    print("wrote", out, os.path.getsize(out), flush=True)
