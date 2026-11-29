# FILL_SPEC: from `results.json` to the page

The page takes its numbers from three places. Nothing is typed into `presentation.html`.

| Page data | Comes from | Written by |
|---|---|---|
| `presentation_data.js`: the block between `// BEGIN RESULTS` and `// END RESULTS`, plus the `updated:` line | `solution/runs_local/final/results.json` | `solution/pres_fill.py` (a copy; nothing is computed) |
| `timeline_data.js` (`window.TIMELINE`) | `human_sim.run(..., record=True)` on one public lap | `solution/pres_timeline.py` |
| live values (never-cue car, Model 1 cue and lamp) | `web/race_data.js` | the page itself |

## The fill step

From `solution/`:

```
../.venv/Scripts/python.exe pres_fill.py --check        # validate and print, changes nothing
../.venv/Scripts/python.exe pres_fill.py                # writes web/presentation/presentation_data.js
../.venv/Scripts/python.exe -W ignore pres_timeline.py --models=all --lap=10   # refresh the timelines for models built since
```

Then reload the page. The bottom-left counter should read `data: N final · 0 pending · K not built`. No `≠` should appear next to a weighted score (`≠` means the stored weighted score disagrees with the per-stint values and the stint weights).

`pres_fill.py` handles each of the 14 page ids as follows:

| Case | Written as | Shown as |
|---|---|---|
| id is in `results.json` | `{file, official, human_pub, gen}`, copied; a missing part becomes `null` | numbers; `pending` for a missing part |
| id is missing and its file does not exist in `solution/` | `{"notBuilt": true}` | "not built", greyed out, not counted as pending |
| id is missing but its file exists | `null` | pending |

The script also:
- refuses NaN and inf;
- warns when `official.weighted` does not match the per-stint values;
- reports ids in `results.json` that the page does not know, and skips them.

The `presentation.html?data=<file>.js` switch loads one extra data file. It exists only to test the filled state, and nothing loads it by default:
1. Run `pres_fill.py --results=FAKE.json --test-out=…/web/presentation/_test_data.js`.
2. Open the switch with `_test_data.js`.
3. Delete the file afterwards.

## Model ids → files

| id | file | | id | file |
|---|---|---|---|---|
| `m1s` | team_submission.py (the submission) | | `m3s` | driver_mode_v2.py |
| `m1n_bc` | nn_perfect_bc.py | | `m3n` | nn_m3.py (BC + ES) |
| `m1n` | nn_perfect.py | | `m3n_bc` | nn_m3_bc.py (BC + DAgger, before ES) |
| `m2s` | model2_human.py | | `m4s` | model4_human.py |
| `m2s_p` | model2_human_pedal.py (added input) | | `m4s_p` | model4_human_pedal.py (added input) |
| `m2n` | nn_m2.py (BC + DAgger; same network as nn_m2_bc.py) | | `m4n` | nn_m4.py (BC + DAgger; same network as nn_m4_bc.py) |
| `m2n_p` | nn_m2_pedal_bc.py (added input; BC only, nn_m2_pedal.py was never made) | | `m4n_p` | nn_m4_pedal_bc.py (added input; BC only, nn_m4_pedal.py was never made) |

`results.json` also has `m2n_bc` and `m4n_bc`. They are the same networks as `m2n` / `m4n` with identical scores, so the page does not show them and `pres_fill.py` reports and skips them.

The same list is kept in four places, and all four must agree:
- `presentation_data.js` `models[]`
- `pres_fill.py` `IDS`
- `pres_timeline.py` `MODELS`
- the table above

## Field map: every page value and the `results.json` field it comes from

Throughout, `R` = `results.json`, `id` = a page model id, `lv` ∈ `perfect, good, typical, tired` (the ids in `presentation_data.js` `human.levels`), and `ds` ∈ `ds1 … ds5`.

| Page place (section · element) | Page reads | Field in `R` | Unit and decimals shown |
|---|---|---|---|
| Title · "Official score, Model 1" | `results.models.m1s.official.weighted` | `R.models.m1s.official.weighted` | points, 2 |
| Title · "Model versions built" | count of model entries that are not `notBuilt` (shown once `results.meta` is set) | presence of `R.models[id]` / file | integer |
| Title · "Ratio to baseline" | computed: the value above ÷ `baseline.official.weighted` | (none; baseline from DIARY 1) | 2 |
| Four models · map cell "official" | `…[id].official.weighted` | `R.models[id].official.weighted` | 2 |
| Four models · map cell "typical driver" | `…[id].human_pub.typical.weighted` | `R.models[id].human_pub.typical.weighted` | 2 |
| Model 1 · per-stint bars | `…[id].official[ds]` for m1s, m1n_bc, m1n | `R.models[id].official[ds]` | 2 |
| Models 2, 3, 4 · score table "Official" | `…[id].official.weighted` | same | 2 |
| Models 2, 3, 4 · "Gates" | `…[id].official.gates_pass` | `R.models[id].official.gates_pass` (true / false) | pass / FAIL |
| Models 2, 3, 4 · "<level> driver" | `…[id].human_pub[lv].weighted`, plus `✕N` when `fails` > 0 | `R.models[id].human_pub[lv].weighted`, `.fails` | 2; integer |
| Models 2, 3, 4 · "Generated, typical" | `…[id].gen.typical.mean ± se`, `fails` | `R.models[id].gen.typical.{mean,se,fails}` | 2 ± 2; integer |
| Results: official · table | `…[id].official.{ds1..ds5, weighted, gates_pass}` | `R.models[id].official.*` | 2 |
| Results: official · bar chart | `…[id].official.weighted` (not-built models left out) | same | 2 |
| Results: human · table | `…[id].human_pub[lv].weighted`, `✕fails`, "Human seeds" = max over lv of `n_seeds` | `R.models[id].human_pub[lv].{weighted,fails,n_seeds}` | 2; integer |
| Results: human · chart (score against level) | `…[id].human_pub[lv].weighted` | same | 2 |
| Results: human · per-stint table (model picker) | `…[id].human_pub[lv].per_stint[ds]`, `.weighted`, `.fails`, `.n_seeds` | `R.models[id].human_pub[lv].per_stint[ds]`, etc. | 2 |
| Results: generated · "Stints" | `…[id].gen[lv].n` (first level that has it) | `R.models[id].gen[lv].n` | integer |
| Results: generated · "<level> driver" | `…[id].gen[lv].mean ± se`, `fails` | `R.models[id].gen[lv].{mean,se,fails}` | 2 ± 2; integer |
| Results: generated · "Lowest V" | min over lv of `…[id].gen[lv].min_v` (red when < 392 V) | `R.models[id].gen[lv].min_v` | V, 1 |
| Results: generated · safety text | `m1s` and `m3s`: `gen.typical.fails`, `gen.typical.min_v`, `gen.perfect.fails`, `gen.perfect.min_v` | same fields | integer; V, 1 |
| Neural vs teacher · table | for each neural id and its `teacher` (in `models[]`): `official.weighted`, `human_pub.typical.weighted`, `human_pub.tired.weighted`, `gen.typical.mean`, `gen.typical.fails`; the page computes neural − teacher | same fields for both ids | 2 |
| Neural vs teacher · notes | `results.meta.neural_notes[id]` (plain text), otherwise `neuralNotes[id]` | `R.meta.neural_notes` (optional `{id: "text"}`) | text |
| Thanks · summary | `official.weighted`, `human_pub.typical.weighted`, `gen.typical.fails` | same | 2; integer |
| Source lines (official, human, generated) | scalar entries of `results.meta`, printed as `key: value` | `R.meta` (for example `date`, `pub_seeds`, `gen_stints`, `gen_seed0`, `gen_human_seeds`) | text |

### Conventions in `results.json` that the page understands

- **`null`:** not run yet (pending).
- **A missing level** inside `human_pub` or `gen`, when the parent object exists: shown as "n/a" (not run). Example: `gen` has only `perfect` and `typical`.
- **Failed stint:** a per-stint official value may be `{"fail": "reason"}`. It shows as FAIL and counts as 0 in the weighted check. A plain `0` with `gates_pass: false` also works, but the table then shows 0.00.
- **`human_pub.perfect`:** human_sim with the perfect driver reproduces test.py, so for models without the pedal input it equals `official`. For the pedal variants (`*_p`) it is run with the pedal key on and can differ from `official`. It is shown as the first point of the human chart.
- **`gen[lv].fails`:** counts runs that broke a gate. **`gen[lv].n`:** counts generated stints. When several human seeds were run per stint, put the number of seeds in `meta` (for example `gen_human_seeds`) so the source line states it.
- **Pedal variants (`*_p`):**
  - `official` is the official test.py run, which has no `driver_lift` key, so the variant plays its no-pedal fallback.
  - `human_pub` and `gen` are runs with the pedal key on (`ha_eval.py` `"pedal": 1`).

## Values that are not in `results.json`

| Page value | Source | How to update |
|---|---|---|
| Never-cue official scores (`baseline.official`) | DIARY 1, official test.py | fixed |
| Driver levels (`human.levels`) | `human_sim.LEVELS` | copy if LEVELS changes |
| Research rows | `runs_local/agent_research_human.md` | text |
| Earlier Model 1 gate checks (`extraGates.m1s`) | DIARY 4.62 | fixed |
| Earlier prototype (`prototypes`) | `runs_local/agent_edges.md` | fixed |
| Driver demo, Model 3 blocks-per-lap chart, lap-by-lap charts, "same stint, same seed" neural table | `timeline_data.js` | rerun `pres_timeline.py` (stint ds1, lap 10, seed 0; the levels are perfect and typical) |
| Model card text (`models[].fit / rules / online`) | written by hand | cards with `confirm: true` show "description from the plan". Check each against its file once it exists, then delete `confirm` |
