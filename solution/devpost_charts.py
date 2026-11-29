"""Devpost gallery charts (1800x1200 PNG, 3:2). Data: official test.py result files, results.json, web/race_data.js.
Run from the repo root: .venv/Scripts/python.exe solution/devpost_charts.py"""
import json, pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
FINAL = ROOT / "solution" / "runs_local" / "final"
OUT = ROOT / "devpost_media" / "charts"
OUT.mkdir(parents=True, exist_ok=True)

# reference palette (light mode), fixed order by entity: Model 1..4
SURF, INK, INK2, GRID, NEUTRAL = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df", "#9a9993"
M = {"m1s": "#2a78d6", "m2s": "#eb6834", "m3s": "#1baf7a", "m4s": "#eda100"}
NAME = {"m1s": "Model 1, the submission", "m2s": "Model 2, adapts to the driver", "m3s": "Model 3, anti-flicker", "m4s": "Model 4, both"}
GATE = "#e34948"
STINTS = ["ds1", "ds2", "ds3", "ds4", "ds5"]
SLABEL = {"ds1": "ds1\nunmanaged", "ds2": "ds2\nlift & coast", "ds3": "ds3\nhard push", "ds4": "ds4\nnoisy IR", "ds5": "ds5\ntime optimal"}

plt.rcParams.update({
    "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
    "font.family": "DejaVu Sans", "font.size": 15, "text.color": INK,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 1, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 17, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "legend.frameon": False,
})


def fig(title, sub):
    f = plt.figure(figsize=(12, 8), dpi=150)
    f.text(0.045, 0.955, title, fontsize=24, fontweight="bold", color=INK, va="top")
    f.text(0.045, 0.895, sub, fontsize=14.5, color=INK2, va="top")
    return f


def foot(f, text):
    f.text(0.045, 0.025, text, fontsize=11.5, color=INK2)


def save(f, name):
    p = OUT / name
    f.savefig(p, dpi=150)
    plt.close(f)
    print("wrote", p)


official = {m: {s["scenario"][:3]: s for s in json.load(open(FINAL / f"official_{m}.json"))["scenarios"]} for m in M}
results = json.load(open(FINAL / "results.json"))["models"]
t = (ROOT / "web" / "race_data.js").read_text(encoding="utf-8")
RACE = json.loads(t[t.index("{"): t.rstrip().rstrip(";").rindex("}") + 1])

# ---------- 1. official points per stint, Model 1 vs never cue ----------
nocue = {"ds1": None, "ds2": 78.00, "ds3": 78.00, "ds4": 78.00, "ds5": None}   # test.py --public-only (DIARY 1)
f = fig("Model 1 against never cueing, official test.py",
        "Points per stint out of 85. Never cueing fails the charge and voltage gates on ds1 and ds5, so it scores 0 there.")
ax = f.add_axes([0.07, 0.13, 0.9, 0.68])
x = np.arange(5); w = 0.36
for i, s in enumerate(STINTS):
    v0 = nocue[s]
    if v0 is None:
        ax.text(x[i] - w / 2 - 0.02, 3, "FAIL\n0", ha="center", va="bottom", color=GATE, fontsize=14, fontweight="bold")
    else:
        ax.bar(x[i] - w / 2 - 0.02, v0, w, color=NEUTRAL, edgecolor=SURF, linewidth=2)
        ax.text(x[i] - w / 2 - 0.02, v0 + 1, f"{v0:.2f}", ha="center", va="bottom", color=INK2, fontsize=13)
    v1 = official["m1s"][s]["score_total"]
    ax.bar(x[i] + w / 2 + 0.02, v1, w, color=M["m1s"], edgecolor=SURF, linewidth=2)
    ax.text(x[i] + w / 2 + 0.02, v1 + 1, f"{v1:.2f}", ha="center", va="bottom", color=INK, fontsize=13, fontweight="bold")
ax.set_xticks(x, [SLABEL[s] for s in STINTS]); ax.set_ylim(0, 92); ax.set_ylabel("Official points")
ax.grid(axis="x", visible=False)
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=NEUTRAL), plt.Rectangle((0, 0), 1, 1, color=M["m1s"])],
          labels=["Never cue: weighted 48.22", f"Model 1: weighted {results['m1s']['official']['weighted']:.2f}"],
          loc="upper left", bbox_to_anchor=(0, 1.08), ncol=2, fontsize=14)
foot(f, "Source: official test.py on the five public stints (results files in solution/runs_local/final).")
save(f, "1_official_vs_never_cue.png")

# ---------- 2. ds5 per lap: charge and lowest voltage ----------
sc = next(s for s in RACE["scenarios"] if s["name"].startswith("ds5"))
lap = np.array(sc["lap"])
cars = {c["id"]: c for c in sc["cars"]}
f = fig("ds5: never cueing breaks the 392 V gate, Model 1 finishes",
        "The judges' simulate_trace, lap by lap. The never-cue car stops at the voltage cutoff on lap 21.")
axs = [f.add_axes([0.07, 0.13, 0.40, 0.64]), f.add_axes([0.57, 0.13, 0.40, 0.64])]
for cid, col, lab, ls in [("nocue", NEUTRAL, "Never cue", "--"), ("ml", M["m1s"], "Model 1", "-")]:
    c = cars[cid]
    n = c["dnf"] if c.get("dnf") else len(lap)
    soc, v, lp = np.array(c["soc"][:n]), np.array(c["v"][:n]), lap[:n]
    laps = np.unique(lp)
    end_soc = [soc[lp == k][-1] for k in laps]
    min_v = [v[lp == k].min() for k in laps]
    axs[0].plot(laps, end_soc, ls, color=col, lw=2.5, marker="o", ms=5)
    axs[1].plot(laps, min_v, ls, color=col, lw=2.5, marker="o", ms=5)
    axs[0].text(laps[-1] + 0.3, end_soc[-1], lab, color=INK, fontsize=13, va="center")
    axs[1].text(laps[-1] + 0.3, min_v[-1], lab, color=INK, fontsize=13, va="center")
    if cid == "nocue":
        axs[1].annotate(f"cutoff, lap {int(laps[-1])}", (laps[-1], min_v[-1]), xytext=(laps[-1] - 9, min_v[-1] + 22),
                        color=GATE, fontsize=13, arrowprops=dict(arrowstyle="->", color=GATE))
axs[0].axhline(2, color=GATE, lw=1.5); axs[0].text(1, 3.2, "2 % gate", color=GATE, fontsize=12)
axs[1].axhline(392, color=GATE, lw=1.5); axs[1].text(1, 393.5, "392 V gate", color=GATE, fontsize=12)
axs[0].set_title("State of charge at the end of each lap (%)", fontsize=15)
axs[1].set_title("Lowest pack voltage in each lap (V)", fontsize=15)
for a in axs:
    a.set_xlabel("Lap"); a.set_xlim(0.5, 27); a.set_xticks([1, 5, 10, 15, 20, 22])
foot(f, "Source: web/race_data.js (test.py simulate_trace, ds5_time_optimal).")
save(f, "2_ds5_lap_by_lap.png")

# ---------- 3. driver level slope chart ----------
levels = ["perfect", "good", "typical", "tired"]
f = fig("With a human driver the order flips",
        "Weighted score on the five public stints at four driver levels. Our simulated driver, not the official score;\n"
        "the Perfect column equals official test.py.")
ax = f.add_axes([0.07, 0.15, 0.60, 0.62])
nudge = {"m2s": 0.9, "m4s": -0.9}
for m in M:
    ys = [results[m]["human_pub"][lv]["weighted"] for lv in levels]
    ax.plot(range(4), ys, color=M[m], lw=2.5, marker="o", ms=8, markeredgecolor=SURF, markeredgewidth=2)
    ax.text(3.08, ys[-1] + nudge.get(m, 0), f"{NAME[m]}  {ys[-1]:.1f}", color=INK, fontsize=13, va="center")
ax.set_xticks(range(4), ["Perfect\n(official)", "Good", "Typical", "Tired"]); ax.set_xlim(-0.15, 3.05)
ax.set_ylim(45, 80); ax.set_ylabel("Weighted points out of 85")
ax.text(0, 77.8, "Model 1 leads by 1.3 to 1.8", fontsize=12.5, color=INK2, ha="left")
foot(f, "Reaction delay on / off: good 0.30 / 0.35 s, typical 0.45 / 0.50 s, tired 0.60 / 0.70 s. Missed cues 1 / 3 / 7 %.\n"
        "Source: solution/human_sim.py, 10 driver seeds per stint (results.json).")
save(f, "3_driver_levels.png")

# ---------- 4. flicker on ds1 ----------
rows = [("Model 1 cue, scored", 40.6, 0.24, M["m1s"]), ("Model 1 lamp, filtered", 7.4, 0.35, "#8fb7ea"),
        ("Model 3 cue", 11.5, 1.80, M["m3s"]), ("Model 4 cue", 11.5, 2.10, M["m4s"])]
f = fig("A cue a person can follow",
        "ds1 unmanaged, whole stint, perfect driver. Model 1 switches between brake taps.\n"
        "Models 3 and 4 plan fewer, longer lifts.")
axs = [f.add_axes([0.25, 0.13, 0.33, 0.62]), f.add_axes([0.66, 0.13, 0.30, 0.62])]
y = np.arange(len(rows))[::-1]
for a, idx, title, fmt in [(axs[0], 1, "Cue blocks a lap", "{:.1f}"), (axs[1], 2, "Median block length (s)", "{:.2f} s")]:
    vals = [r[idx] for r in rows]
    a.barh(y, vals, 0.6, color=[r[3] for r in rows], edgecolor=SURF, linewidth=2)
    for yy, vv in zip(y, vals):
        a.text(vv + max(vals) * 0.02, yy, fmt.format(vv), va="center", fontsize=13, color=INK)
    a.set_title(title, fontsize=15); a.set_xlim(0, max(vals) * 1.25); a.grid(axis="y", visible=False)
    a.set_yticks(y, [r[0] for r in rows] if a is axs[0] else [""] * len(rows))
axs[0].axvline(12, color=INK2, lw=1, ls=":"); axs[0].text(12.6, y[-1] - 0.45, "anti-flicker cap, 12 a lap", fontsize=11.5, color=INK2)
foot(f, "Source: web/race_data.js (Model 1 cue and lamp) and web/presentation/timeline_data.js (Models 3 and 4).")
save(f, "4_flicker_ds1.png")

# ---------- 5. where Model 1's points come from ----------
f = fig("Model 1 takes every pace and energy point",
        "Official points per stint by part. The only points left are driver ergonomics: switch count and lift timing.")
ax = f.add_axes([0.07, 0.13, 0.9, 0.66])
parts = [("pace_45", "Pace (45)", "#2a78d6"), ("energy_25", "Energy (25)", "#6250d6"), ("ergonomics_15", "Ergonomics (15)", "#1baf7a")]
x = np.arange(5)
for i, s in enumerate(STINTS):
    b = official["m1s"][s]["score_breakdown"]; base = 0
    for key, lab, col in parts:
        ax.bar(i, b[key], 0.55, bottom=base, color=col, edgecolor=SURF, linewidth=2, label=lab if i == 0 else None)
        base += b[key]
    ax.bar(i, 85 - base, 0.55, bottom=base, color="none", edgecolor=NEUTRAL, hatch="//", linewidth=1, label="Not scored" if i == 0 else None)
    ax.text(i, base / 2 + 22, "", fontsize=1)
    ax.text(i, 86.5, f"{base:.2f}", ha="center", fontsize=14, fontweight="bold", color=INK)
ax.set_xticks(x, [SLABEL[s] for s in STINTS]); ax.set_ylim(0, 92); ax.set_ylabel("Official points out of 85")
ax.grid(axis="x", visible=False)
ax.legend(loc="upper left", bbox_to_anchor=(0, 1.1), ncol=4, fontsize=13.5)
foot(f, "Source: official test.py score_breakdown for solution/team_submission.py.")
save(f, "5_model1_points_by_part.png")
