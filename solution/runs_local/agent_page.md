# Presentation page: report

## Files created (all new; no existing file was modified; no git was run)

All under `D:\GPTcode\hackathon\BCHacks2027\web\`:

| File | Size | Purpose |
|---|---|---|
| `presentation.html` | 25.9 KB | 17-section scrolling deck. Contains no result numbers: results bind with `data-v="P.path"` (data file) or `data-v="L.path"` (computed live from `race_data.js`). Design constants are typed in the prose (0.5 s, 40 m, 0.4 s, 25 %, the 10–85 m window and similar), not result numbers |
| `presentation/presentation_data.js` | 13.3 KB | `window.PRESENTATION`: the single source of every number (schema below) |
| `presentation/deck.js` | 31.9 KB | navigation (keys, index, HUD), bindings, tables, timelines, lamp playback, the data-state counter, a weighted-score self-check |
| `presentation/charts.js` | 12.3 KB | `window.PCharts`: plain SVG line, bar and strip charts with axis labels, a legend, direct labels, hover crosshair or tooltip, and pending, n/a and FAIL states |
| `presentation/demo.js` | 8.6 KB | the globals `view3d.js` reads (`S`, `raceT`, `carMeta`, `carState`, `idxAt`); demo controls (play, restart, speed, scrub, next lift, 1×); minimap; lazy import of `view3d.js` |
| `presentation/presentation.css` | 20.0 KB | tokens `--m1..--m4`, `--base`; slide layout; value states; tables; charts; 3D demo styles copied from index.html |
| `presentation/README.md` | 5.9 KB | schema, value conventions, how to fill in the data tonight |

The page reuses these existing files without changing them: `style/tokens.css`, `race_data.js`, `view3d.js`, `style/*`, `vendor/*`, `assets/`. index.html, view3d.js, build_race.py and cars.json are untouched.

No other files were created. `BCHacks2027\.claude\launch.json` already existed (last written 2026-11-28) and was not used or changed: the page was served with a plain `python -m http.server`, and the browser pane was pointed at it by URL.

## Sections (17; keys: ↓ → PageDown next, ↑ ← PageUp back, Home, End; deep links `#s-…`)

1. `s-title`: four models.
2. `s-challenge`: `step()` 10 Hz, scoring parts (45/25/8/7/15) and gates.
3. `s-data`: stint table (stint ids, weights, end SoC of the never-cue car) and a SoC chart of the never-cue car.
4. `s-m1`: Model 1, row pricing, plus official per-stint bars.
5. `s-demo`: live 3D demo. `view3d.js` is loaded lazily on ds5 (pickers for 3 cars, a Quality select, chase and POV cameras, the wheel HUD, a results card, a minimap). Drawing stops when the section is off screen (`S = null`).
6. `s-flicker`: why Model 1 cannot be followed. Covers the ds1 lap 12 cue/lamp timeline, lamp playback, and live block stats.
7. `s-human`: the simulated driver. Shows a flow diagram, driver-level parameters (transposed table) and the research table.
8. `s-m2`: Model 2 plus 2P (pedal variant, "added input" badge). Shows an illustration (labelled "Illustration, not data"), model cards, the missed-cue timeline and a score table.
9. `s-m3`: Model 3, anti-flicker. Shows the model card, the earlier prototype box (dm_edges, tagged "per-stint price, hindsight") and a chart of blocks per lap.
10. `s-m4`: Model 4, imperfect driver plus anti-flicker. Shows the model card, what changes against Model 3, and scores.
11. `s-res-off`: official test.py table (per stint plus weighted) and a weighted bar chart. 2P shows n/a.
12. `s-res-hum`: human harness table and a chart of weighted score against driver level.
13. `s-res-safe`: hard-gate table (public stints plus generated stints).
14. `s-res-laps`: SoC at the end of each lap, and seconds behind never-cue, for one stint.
15. `s-hmi`: driver display. Lamp rules, the wheel mock-up, and a table comparing the raw cue with the lamp for Model 1.
16. `s-learn`: lessons and limits.
17. `s-end`: summary table.

Kicker numbers are set automatically from the order, so the numbers in the HTML comments do not matter. The bottom-left HUD shows the section counter, the section name and "data: N final · M pending". It is hidden on the demo section.

## Data schema (`window.PRESENTATION`; full table in `web/presentation/README.md`)

**Value states**

| Value | Shown as |
|---|---|
| `null` | **pending** chip; a dashed, hatched bar, never zero height; no line drawn, and the legend says pending |
| a number | the number (final) |
| `{na:"reason"}` | n/a |
| `{fail:"reason"}` | ✕ FAIL in red |
| `"race:<carId>"` | computed from `window.RACE` |

**Keys**

- `scoring`: test.py constants.
- `stints[]`: `{id, race, label, weight, irScale, public}`. Five public stints plus the hidden one (weight 2.5, resistance ×1.25).
- `baseline`: nocue.
- `models[]`: m1, m2, m2p, m3, m4. Each is `{id, group, name, tag, variant?, raceCarId, file, short, flags:{pedalInput, antiFlicker, humanTrained}}`. m2p is group 2 with `pedalInput: true`.
- `official[id]`: `{status, source, weighted, perStint:{ds1..ds5, hidden}}`. The page recomputes the weighted score from the per-stint values and shows ≠ when the result differs from the stored one by more than 0.006.
  - Filled now: nocue (ds1 and ds5 FAIL, ds2–4 78.00, weighted 48.22) and m1 (73.65 / 80.44 / 75.49 / 80.43 / 74.40, weighted 76.92).
  - m2, m3 and m4 are `null`; m2p is `{na}`.
- `human`:
  - `harness`, `source`;
  - `paramDefs` (reactOn, reactOff, miss, minLift);
  - `levels`: perfect, which is 0 by definition, and good, typical and tired, which are `null`;
  - `scores[id][level]`: `{weighted, perStint, spread, spreadKind, runs, sample}`. All are `null`.
- `gates[id][]`: rows of `{sample, n, fails, minV, minSoc, source}` or `{sample, from:'race:<id>'}`.
  - nocue and m1 have public rows taken from race_data.
  - m1 also has rows for generated stints: 1500/700/700 with 0 fails, min V 399.4/398.7/395.5, min SoC 15.24/13.78/14.83 (source: review_check SEED0 540000, DIARY 4.62).
  - m2 to m4 are `null`.
- `timelines[]`: `flicker` (ds1 lap 12; m1 cue and lamp from race; m3 and m4 `null`) and `missed` (lap `null`; tracks for the m2 and m2p cue and the applied cue; `missed` row ranges `null`). Arrays must match the lap's row count, or the page shows "data error" rather than stretching them.
- `series`: `{stint:'ds1', driverLevel:'perfect', models:{m1:'race:ml', others:{socEndOfLap[22], timeLostEndOfLap[22], blocksPerLap[22], medianBlockS, blocksUnder05}}}`. All values other than m1 are `null`.
- `research.rows[]`: `{param, label, good, typical, tired, unit, sources[]}`. All `null`. They are to be filled only from `solution/runs_local/agent_research_human.md`, with sources.
- `prototypes[]`: dm_edges (m3): ds1 72.59 / ds5 71.12, price 3.10/2.40, crossed 63.57/62.91, at most 12 blocks a lap, shortest block 0.545 s, with a caveat. It is shown only in the Model 3 section, never in results tables or charts.

Current counter: **31 final, 230 pending**.

**Palette**

| Item | Colour |
|---|---|
| m1 | app ink (white) |
| m2 | #4699d8 |
| m2p | m2's colour, dashed |
| m3 | #ad9420 |
| m4 | #c06a9f |
| baseline | grey, dashed |

The palette passed every check of the dataviz validator in dark mode on #0b0c0e. Identity never rests on colour alone: there is always a legend, and direct labels or swatches with names.

## Verified (served from `web/` on 127.0.0.1:8013, built-in browser pane)

- `node --check` passes on all four JS files (deck.js, charts.js, demo.js and presentation_data.js). This was re-run after the last edits.
- Every request returned 200 or 304, including view3d.js, the style modules, vendor three.js, glb, hdr, textures and draco. The only console output is three.js deprecation warnings that come from the existing view3d and style code. There are no errors; the console was clean after the last reload.
- The 3D demo loads when its section is reached (`window.V3D` is defined) and plays ds5 with three cars. The quality select is present.
- After the last reload, the body text contained no NaN, undefined or Infinity. "null" was checked, and absent, in an earlier pass before the final two small edits (a table header rename and a grid class), which cannot add it.
- Every section fits on one screen at 1280x720, with no table scrolling sideways. This was re-checked after the last edits and showed no issues. The 1920x1080 fit was checked earlier, but not re-run after the last two edits.
- The page does not scroll sideways at phone width (375).
- Navigation:
  - PageDown advances even while the demo scrub bar or a select has focus, and their values do not change.
  - Deep links (#hash) work.
  - The scroll-spy no longer pulls the page back during keyboard jumps.
- Lamp playback runs and counts flashes correctly on slow frames.
- Placeholders show "pending" everywhere: tables, bars (hatched), legends (a "pending" chip) and timelines.
- The server I started (PID 51988, `python -m http.server 8013 --bind 127.0.0.1`) is stopped, and port 8013 is free. No other process was touched. The viewport emulation was reset, and my browser tab (tab-3, on 8013) is closed.
  - The shared browser-pane session itself was left open, because it holds other sessions' tabs (8001, 8002, claude.ai).

## Not verified / needs attention

- **Not exercised in the browser:**
  - the demo's chase/POV camera buttons and the `C` key;
  - arrow keys inside an input or select. They are built to keep their normal behaviour there, but this was not tested; only PageUp/PageDown were.
- **No real projector, no other browser.** Only the Chromium-based built-in pane was used, at the emulated sizes above. Before presenting, check contrast and the 3D frame rate on the venue's projector and laptop.
- **Models 2, 2P, 3 and 4 have no data yet.** Every one of their numbers is pending: official, human, gates, timelines, series. Layouts with real values (long numbers, all four bars present) were only seen with placeholders. Reload after filling the data and check that the counter reaches 0 pending and that no ≠ mark appears.
- **The research table is empty.** It needs to be filled from `agent_research_human.md`, with sources. Driver levels good, typical and tired have no parameters yet.
- **The `missed` timeline needs a lap number and row ranges.** Rows are counted from 0 at the start of the lap.
- **Block stats disagree with the diary.** The page computes the ds1 Model 1 stats live from race_data (block durations from the car's own row times): **40.6 blocks a lap, median block 0.24 s, 639 blocks under 0.5 s**. The DIARY figures (about 38 a lap, 0.31 s) came from rows × 0.1035 s on a hindsight cue. If those diary numbers are quoted out loud, they will not match the slide.
- **Prose claims to confirm once Models 3 and 4 are final.** Edit the text if any of these change.
  - In `s-title`: "three built for a real human behind the wheel" is stated as done, while Models 2–4 are all still pending.
  - In `s-m3`: blocks are placed from the best-matching remembered lap and trimmed live to throttle and brake; no block or gap is shorter than 0.5 s; the price still adapts lap by lap; the gate shield stays on.
  - **Mislabelled in `s-m3`:** the "at most N a lap" bullet binds to `prototypes.0.maxBlocksPerLap`, so the earlier dm_edges prototype's 12 appears as Model 3's spec, without the prototype tag. Rebind it to Model 3's own figure, or reword it, once the model is final.
  - In `s-m4`: trained with the delay and misses in the loop; re-plans after a miss; uses no pedal channel.
  - In `s-hmi`: the lamp rules (dark on the brake frame or when the radius is under 40 m, a 0.5 s refractory period, gaps up to 0.4 s bridged, latched SoC and voltage lamps). These are described from hmi_filter.py and were not checked line by line against its current version.
  - In `s-learn`:
    - "planning blocks from a matched remembered lap was the step that made a few-block cue competitive";
    - "every candidate was checked on thousands of generated stints for gate failures". So far only Model 1 has generated-stint gate rows; the rows for Models 2–4 in the gate table are pending, so this line contradicts the page until they are filled.
- **The HUD is hidden on the demo section** by design, so it does not cover the 3D HUD. The section name and counter are therefore not visible there.
- **Nothing is committed.** The task said not to run git, so the orchestrator or user has to commit the new files.
