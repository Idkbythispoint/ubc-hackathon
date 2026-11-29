// Presentation deck: section navigation, value binding, model cards, tables, charts and cue timelines.
// Numbers come only from window.PRESENTATION (presentation_data.js; its `results` block has the shape of
// solution/runs_local/final/results.json, see FILL_SPEC.md), window.TIMELINE (timeline_data.js, written by
// solution/pres_timeline.py) and window.RACE (race_data.js).
(() => {
  const P = window.PRESENTATION, R = window.RACE, C = window.PCharts, T = window.TIMELINE || null, isNum = C.isNum;
  const $ = id => document.getElementById(id);
  const css = n => getComputedStyle(document.documentElement).getPropertyValue('--' + n).trim();
  const col = n => { let v = css(n); for (let k = 0; k < 4; k++) { const m = /^var\(--([\w-]+)\)$/.exec(v); if (!m) break; v = css(m[1]); } return v; };
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const PEND = '<span class="pending">pending</span>';
  const isObj = v => v && typeof v === 'object' && !Array.isArray(v);
  const NA = reason => ({ na: reason });
  // ---- value → HTML (null = pending, {na}, {fail}, {notBuilt}, number, text) ----
  function vh(v, d = 2, unit = '') {
    if (v === null || v === undefined) return PEND;
    if (isObj(v) && v.notBuilt) return '<span class="na" title="the model file does not exist">not built</span>';
    if (isObj(v) && v.na) return `<span class="na" title="${esc(v.na)}">${v.na === 'not built' ? 'not built' : 'n/a'}</span>`;
    if (isObj(v) && v.fail) return `<span class="fail" title="${esc(v.fail)}">FAIL</span>`;
    if (isNum(v)) return v.toFixed(d) + unit;
    if (typeof v === 'boolean') return v ? 'pass' : '<span class="fail">FAIL</span>';
    if (typeof v === 'string') return esc(v);
    return PEND;
  }
  const get = (o, path) => path.split('.').reduce((a, k) => (a == null ? undefined : a[k]), o);
  const stints = P.stints, pub = stints.filter(s => s.public), stintById = id => stints.find(s => s.id === id);
  const sceneOf = sid => { const s = stintById(sid); return s && s.race ? R.scenarios.find(x => x.name === s.race) : null; };
  const levels = P.human.levels, LV = id => levels.find(l => l.id === id);

  // ---- models ----
  const models = P.models, M = id => models.find(m => m.id === id), FAM = g => P.families.find(f => f.group === g);
  const RES = (P.results && P.results.models) || {};
  const notBuilt = id => isObj(RES[id]) && !!RES[id].notBuilt;
  // result value at a path below results.models[id]: null = pending; {na:'not built'}; {na:'not run'} when the parent
  // object exists but has no such key (for example a driver level that was not evaluated)
  function res(id, path) {
    let o = RES[id]; if (o == null) return null; if (o.notBuilt) return NA('not built');
    for (const k of path.split('.')) { if (o === null) return null; if (!isObj(o)) return NA('not run'); if (!(k in o)) return NA('not run'); o = o[k]; }
    return o === undefined ? NA('not run') : o;
  }
  const colorOf = id => id === 'nocue' ? col('base') : col('m' + (M(id) || {}).group);
  const dashOf = id => { if (id === 'nocue') return '7 5'; const m = M(id) || {};
    return m.kind === 'neural' ? (m.pedal ? '9 3 2 3' : '7 5') : (m.pedal ? '2 4' : ''); };
  const sw = id => `<svg class="sw" width="26" height="8" aria-hidden="true"><line x1="1" y1="4" x2="25" y2="4" stroke="${colorOf(id)}" stroke-width="3" stroke-dasharray="${dashOf(id)}"/></svg>`;
  const short = id => id === 'nocue' ? 'Never cue' : M(id).abbr.replace('\n', ' ');
  const kindLbl = m => (m.kind === 'neural' ? 'Neural' : 'Structured') + (m.variant ? ' · ' + m.variant : '') + (m.pedal ? ' + pedal' : '');
  const PEDAL_TXT = 'added input · not in the official data · official scoring runs without it';
  const pedalBadge = (full = false) => `<span class="badge added" title="${PEDAL_TXT}">${full ? PEDAL_TXT : 'added input: pedal'}</span>`;
  const mName = id => id === 'nocue' ? `${sw(id)}Never cue` : `${sw(id)}<b>${esc(short(id))}</b>${M(id).pedal ? ' ' + pedalBadge() : ''}`;
  const builtIds = () => models.map(m => m.id).filter(id => !notBuilt(id));
  const fname = f => String(f || '').replace(/^solution\//, '');

  // ---- live values ----
  const lapRows = (sc, lap) => { let a = -1, b = -1; for (let i = 0; i < sc.n; i++) if (sc.lap[i] === lap) { if (a < 0) a = i; b = i; } return a < 0 ? null : [a, b]; };
  const lastRowOfLap = sc => { const out = []; for (let L = 1; L <= sc.laps; L++) { const r = lapRows(sc, L); out.push(r ? r[1] : null); } return out; };
  function blocks(arr, t, a = 0, b = arr.length - 1) {     // runs of 1 over rows [a, b]; durations from the clock t (or rows)
    const out = []; let s = -1;
    for (let i = a; i <= b + 1; i++) { const on = i <= b && +arr[i] === 1;
      if (on && s < 0) s = i;
      if (!on && s >= 0) { const e = i; const dur = t ? ((e < t.length ? t[e] : t[t.length - 1] + (t[t.length - 1] - t[t.length - 2])) - t[s]) : (e - s) / P.scoring.rowHz; out.push({ s, e, dur }); s = -1; } }
    return out;
  }
  const median = a => { if (!a.length) return null; const b = [...a].sort((x, y) => x - y); return b[b.length >> 1]; };
  const raceCar = (sc, id) => sc && sc.cars.find(c => c.id === id);
  const L = { gates: R.gates, modelCount: models.length, stint: {}, tl: {} };
  L.builtCount = P.results.meta ? models.filter(m => isObj(RES[m.id]) && !RES[m.id].notBuilt).length : null;   // known once the results are filled
  { const a = res('m1s', 'official.weighted'), b = P.baseline.official.weighted; L.ratio = isNum(a) && isNum(b) ? a / b : null; }
  for (const s of pub) {
    const sc = sceneOf(s.id); if (!sc) continue;
    const nc = raceCar(sc, 'nocue'), ml = raceCar(sc, 'ml'), ends = lastRowOfLap(sc);
    const o = L.stint[s.id] = { sc, ends, nocue: nc, ml };
    o.nocueEnd = nc.soc[sc.n - 1]; o.lowCharge = o.nocueEnd < P.scoring.energyFullGainPct;
    for (const [key, car, arr] of [['cue', ml, ml && ml.cue], ['lamp', ml, ml && ml.lamp]]) { if (!arr) continue;
      const bl = blocks(arr, car.t); o[key] = { n: bl.length, perLap: bl.length / sc.laps, med: median(bl.map(b => b.dur)), under: bl.filter(b => b.dur < 0.5).length,
        perLapArr: Array.from({ length: sc.laps }, (_, k) => bl.filter(b => sc.lap[b.s] === k + 1).length) }; }
  }
  if (T) L.tl = { source: `${T.generator} on ${T.harness}; stint ${T.stint}, lap ${T.lap}, human seed ${T.seed}; updated ${T.updated}`,
    stintLabel: (stintById(T.stint) || {}).label || T.stint, seed: T.seed, updated: T.updated };
  const TM = id => T && T.models[id];                       // timeline model entry or undefined
  const TL = (id, lv) => { const m = TM(id); return m && m.levels && m.levels[lv]; };

  // weighted-score check: the stored value is shown; a recomputation from the per-stint values warns on mismatch
  function checkWeighted(o, name) {
    if (!o || !isNum(o.weighted)) return '';
    let sw2 = 0, sv = 0; for (const s of pub) { const v = o[s.id]; if (isNum(v)) sv += v * s.weight; else if (isObj(v) && v.fail) sv += 0; else return ''; sw2 += s.weight; }
    const calc = sv / sw2; if (Math.abs(calc - o.weighted) > 0.006) { console.warn(`weighted mismatch ${name}: stored ${o.weighted}, per-stint ${calc.toFixed(3)}`);
      return ` <span class="fail" title="per-stint values give ${calc.toFixed(3)}">≠</span>`; }
    return '';
  }

  // ---- bindings ----
  document.querySelectorAll('[data-v]').forEach(e => {
    const path = e.dataset.v, src = path.startsWith('L.') ? L : P, v = get(src, path.slice(2)), d = e.dataset.d != null ? +e.dataset.d : 2;
    e.innerHTML = e.dataset.t ? (v == null ? PEND : esc(v)) : vh(v, d);
  });

  // ---- challenge ----
  { const s = P.scoring, parts = [['pace', 'pace'], ['energy', 'energy'], ['chatter', 'chatter'], ['f1', 'lift window'], ['hmi', 'driver display (judges)']];
    const tot = parts.reduce((a, [k]) => a + s[k], 0);
    $('scorebar').innerHTML = parts.map(([k, lbl]) => `<div class="${k === 'hmi' ? 'hmi' : ''}" style="flex:${s[k] / tot}"><b>${s[k]}</b><span>${lbl}</span></div>`).join('');
    $('scoreRules').innerHTML = [
      `<b>Pace ${s.pace}</b>: full marks up to +${s.paceFreeS} s against the never-cue run, zero at +${s.paceZeroS} s.`,
      `<b>Energy ${s.energy}</b>: full when the stint ends ${s.energyFullGainPct} charge points above never-cue, or when never-cue already ends above ${s.energyFullGainPct} %.`,
      `<b>Chatter ${s.chatter}</b>: cue switches on corner approaches; the budget is ${s.chatterPerLap} a lap.`,
      `<b>Lift window ${s.f1}</b>: F1 of cue rows against ${s.liftWindowM[0]}–${s.liftWindowM[1]} m before a braking zone, with the brake off.`,
      `<b>Driver display ${s.hmi}</b>: judged by people on clarity, stability and real time.`].map(x => `<li>${x}</li>`).join(''); }

  // ---- data ----
  { const rows = stints.map(s => { const o = L.stint[s.id];
      // end SoC and lowest voltage as test.py reports them for the unaltered run (normalised SoC); race_data.js only as fallback
      const end = o ? (s.tpSoc != null ? s.tpSoc : o.nocueEnd) : NA('hidden file not released'), minV = o ? (s.tpMinV != null ? s.tpMinV : o.nocue.summary.minV) : NA('hidden file not released');
      const gate = o ? (o.nocue.dnf != null ? `<span class="fail" title="${esc(o.nocue.dnfReason)}">FAIL</span>` : 'pass') : vh(NA('not released'));
      const type = o ? (o.lowCharge ? '<b>low-charge</b>' : 'finishes above 25 %') : vh(NA('unknown until judged'));
      return `<tr${o && o.lowCharge ? ' class="hl"' : ''}><td title="${esc(s.label)}">${esc(s.id)}</td><td>${s.weight.toFixed(1)}</td><td>×${s.irScale.toFixed(2)}</td><td>${vh(end, 2, ' %')}</td><td>${vh(minV, 2, ' V')}</td><td>${gate}</td><td>${type}</td></tr>`; });
    $('stintTable').innerHTML = `<thead><tr><th>Stint</th><th>Weight</th><th>Pack R</th><th>End SoC</th><th>Lowest V</th><th>Gates</th><th>Type</th></tr></thead><tbody>${rows.join('')}</tbody>`;
    const series = pub.map(s => { const o = L.stint[s.id]; if (!o) return null;
      return { label: s.id, endLabel: s.id, color: o.lowCharge ? col('ink') : col('grey-2'), dash: o.lowCharge ? '' : '6 4', width: o.lowCharge ? 2.8 : 2,
        values: [[0, o.nocue.soc[0]], ...o.ends.map((r, k) => [k + 1, r == null ? null : o.nocue.soc[r]])] }; }).filter(Boolean);
    C.line($('chSocNocue'), { xDomain: [0, P.scoring.laps], yDomain: [-5, 100], yTicks: [0, 25, 50, 75, 100], xLabel: 'Lap', yLabel: 'State of charge (%)', xName: 'Lap',
      fmtY: (v, tip) => tip ? v.toFixed(1) + ' %' : v + ' %', series,
      refs: [{ y: P.scoring.energyFullGainPct, label: '25 % line', color: col('grey-2'), dash: '3 4' }, { y: R.gates.soc, label: `${R.gates.soc} % gate`, color: col('accent') }],
      legendEl: null });
    $('lgSocNocue').innerHTML = `<span><i class="swatch" style="border-color:${col('ink')}"></i>low-charge stint where never-cue ends under 25 %</span><span><i class="swatch dash" style="border-color:${col('grey-2')}"></i>finishes above 25 % on its own</span><span><i class="swatch dash" style="border-color:${col('accent')}"></i>${R.gates.soc} % reserve gate</span>`; }

  // ---- model cards and the model map ----
  function statusChips(m) {
    const out = [];
    if (notBuilt(m.id)) out.push('<span class="badge nb" title="results file says this model file was not built">not built</span>');
    if (m.confirm) out.push('<span class="badge proto" title="card text written from the plan; check it against the file">description from the plan</span>');
    if (m.submission) out.push('<span class="badge final">submitted</span>');
    return out.join(' ');
  }
  const modelCard = m => {
    const f = FAM(m.group), teacher = m.teacher ? `teacher: <b>${esc(short(m.teacher))}</b> (<code>${esc(fname(M(m.teacher).file))}</code>)` : '';
    return `<div class="card mcard${notBuilt(m.id) ? ' nbuilt' : ''}" style="border-top:3px ${m.kind === 'neural' ? 'dashed' : 'solid'} ${colorOf(m.id)}">
      <h3>${sw(m.id)}${esc(f.tag)} · ${esc(kindLbl(m))}</h3>
      <div class="row">${m.pedal ? pedalBadge(true) : '<span class="badge">official inputs only</span>'} ${statusChips(m)}</div>
      <dl class="mdl"><dt>Trained / fitted for</dt><dd>${esc(m.fit)}</dd><dt>Hard rules</dt><dd>${esc(m.rules)}</dd><dt>Learns online</dt><dd>${esc(m.online)}</dd></dl>
      <div class="src"><code>${esc(fname((isObj(RES[m.id]) && RES[m.id].file) || m.file))}</code>${teacher ? ' · ' + teacher : ''}</div></div>`; };
  for (const g of [1, 2, 3, 4]) { const box = $('m' + g + 'Cards'); if (box) box.innerHTML = models.filter(m => m.group === g).map(modelCard).join(''); }

  { const chip = m => `<div class="mchip${notBuilt(m.id) ? ' nbuilt' : ''}">${sw(m.id)}<b>${esc(short(m.id))}</b> <code>${esc(fname((isObj(RES[m.id]) && RES[m.id].file) || m.file))}</code>${m.pedal ? ' ' + pedalBadge() : ''}
      <span class="kv"><small>official</small>${vh(res(m.id, 'official.weighted'))}</span><span class="kv"><small>typical driver</small>${vh(res(m.id, 'human_pub.typical.weighted'))}</span></div>`;
    $('modelMap').innerHTML = `<thead><tr><th>Model</th><th>Structured</th><th>Neural</th></tr></thead><tbody>` + P.families.map(f =>
      `<tr><td><b style="color:${col('m' + f.group)}">${esc(f.tag)}</b><br><span class="fname">${esc(f.name)}</span><br><span class="small mut">${esc(f.short)}</span></td>` +
      ['structured', 'neural'].map(k => `<td>${models.filter(m => m.group === f.group && m.kind === k).map(chip).join('')}</td>`).join('') + '</tr>').join('') + '</tbody>'; }

  // ---- the cars in the live demo (one card per RACE car, colour from race_data.js) ----
  { const ru = P.rules, STRAT = {
      ml: 'Prices every row: energy saved against seconds lost, at a price of energy re-fitted each lap. Plans for a perfect driver.',
      m1n: 'A network copied from Model 1, then tuned by evolution strategies on the perfect-driver score. Model 1\'s safety rules stay as code.',
      m2s: 'Plans for a late driver who misses cues. Learns the driver\'s delay from the energy counter and starts each lift that much earlier.',
      m2n: 'A network trained by behaviour cloning and DAgger to copy Model 2\'s cue. Model 2\'s block rules and voltage shield stay as code.',
      m3s: `Anti-flicker: at most ${ru.maxBlocksPerLap} lift blocks a lap, each at least ${ru.minBlockS.toFixed(2)} s, so a person can follow the light.`,
      m3n: 'Model 3\'s network, tuned by evolution strategies. Model 3\'s block limit and voltage shield stay as code.',
      m4s: 'Model 3\'s block limit plus Model 2\'s learned driver delay and late-driver margin.',
      m4n: 'A network copied from Model 4 by behaviour cloning and DAgger. Model 4\'s block rules stay as code.',
      nocue: 'Never cues. The baseline that pace and energy points are measured against.' };
    const first = ['ml', 'm1n', 'm2s', 'm2n', 'm3s', 'm3n', 'm4s', 'm4n'];   // Model 1 first, the baseline and any other car last
    const cars = [...first.map(id => R.cars.find(c => c.id === id)).filter(Boolean), ...R.cars.filter(c => !first.includes(c.id))];
    const card = c => { const m = models.find(x => x.id === c.id || x.raceCarId === c.id), pid = m ? m.id : null;
      const off = c.id === 'nocue' ? P.baseline.official.weighted : pid ? res(pid, 'official.weighted') : null;
      const typ = c.id === 'nocue' ? NA('not run with the simulated driver') : pid ? res(pid, 'human_pub.typical.weighted') : null;
      const tag = c.id === 'ml' ? '<span class="badge final">submitted</span>' : m ? `<span class="badge">${esc(m.kind === 'neural' ? 'neural' : 'structured')}</span>` : '<span class="badge">baseline</span>';
      return `<button class="carcard" data-car="${esc(c.id)}" style="--cc:${esc(c.color || col('grey-2'))}">
        <span class="cname"><i class="cdot"></i>${esc(c.name)} ${tag}</span>
        <span class="cnums"><span class="kv"><small>official</small><b>${vh(off)}</b></span><span class="kv"><small>typical driver (ours)</small><b>${vh(typ)}</b></span></span>
        <span class="cstrat">${esc(STRAT[c.id] || '')}</span></button>`; };
    const box = $('carCards');
    if (box) { box.innerHTML = cars.map(card).join('');
      box.querySelectorAll('.carcard').forEach(b => b.onclick = () => { if (window.Demo && window.Demo.pick) window.Demo.pick(b.dataset.car); $('s-demo').scrollIntoView({ behavior: 'smooth' }); }); } }

  // ---- score tables (model sections) ----
  const humCell = (id, lv) => { const v = res(id, `human_pub.${lv}.weighted`); if (!isNum(v)) return vh(v);
    const f = res(id, `human_pub.${lv}.fails`); return v.toFixed(2) + (isNum(f) && f > 0 ? ` <span class="fail" title="runs with a gate failure">✕${f}</span>` : ''); };
  const genCell = (id, lv) => { const m = res(id, `gen.${lv}.mean`); if (!isNum(m)) return vh(m);
    const se = res(id, `gen.${lv}.se`), f = res(id, `gen.${lv}.fails`);
    return `${m.toFixed(2)}${isNum(se) ? `<span class="mut small"> ±${se.toFixed(2)}</span>` : ''}<br><span class="small ${isNum(f) && f > 0 ? 'fail' : 'mut'}">${isNum(f) ? f + ' gate fails' : vh(f)}</span>`; };
  const gatesCell = id => { const g = res(id, 'official.gates_pass'); return g === true ? 'pass' : g === false ? '<span class="fail">FAIL</span>' : vh(g); };
  const scoreTable = ids => `<thead><tr><th>Model</th><th>Official</th><th>Gates</th>${levels.map(l => `<th>${esc(l.label)} driver</th>`).join('')}<th>Generated, typical</th></tr></thead><tbody>` +
    ids.map(id => `<tr><td>${mName(id)}</td><td class="w">${vh(res(id, 'official.weighted'))}</td><td>${gatesCell(id)}</td>${levels.map(l => `<td>${humCell(id, l.id)}</td>`).join('')}<td>${genCell(id, 'typical')}</td></tr>`).join('') + '</tbody>';
  const fam = g => models.filter(m => m.group === g).map(m => m.id);
  $('m2Scores').innerHTML = scoreTable(['m1s', ...fam(2)]);
  $('m3Scores').innerHTML = scoreTable(['m1s', ...fam(3)]);
  $('m4Scores').innerHTML = scoreTable(['m1s', 'm3s', ...fam(4)]);
  $('protoBox').innerHTML = P.prototypes.filter(p => p.model === 'm3s').map(p => `<div class="small ink2" style="margin-bottom:6px">${esc(p.label)}</div>
    <table><thead><tr><th>Stint</th><th>Score</th><th>Price used</th><th>With the other stint's price</th></tr></thead><tbody>${Object.keys(p.perStint).map(k =>
      `<tr><td>${k}</td><td>${vh(p.perStint[k])}</td><td>${vh(p.price[k])}</td><td>${vh(p.crossed[k])}</td></tr>`).join('')}</tbody></table>
    <p class="small mut" style="margin-top:6px">${esc(p.caveat)}. Not an official result; not in the results tables. Source: ${esc(p.source)}</p>`).join('') || PEND;

  // ---- M1 per stint ----
  { const ids = ['nocue', ...fam(1).filter(id => !notBuilt(id))];
    C.bars($('chM1Stints'), { cats: pub.map(s => ({ id: s.id, label: s.id })), groups: ids.map(id => ({ id, label: short(id), color: colorOf(id), dash: id !== 'm1s' })),
      value: (c, g) => g === 'nocue' ? P.baseline.official.perStint[c] : res(g, 'official.' + c), yMax: P.scoring.autoMax, yTicks: [0, 20, 40, 60, 80], yLabel: 'Points', legendEl: $('lgM1Stints') }); }

  // ---- generic cue-strip renderer ----
  // rows: [{label (html), arr | pending | error, color, outline: [[s,e]], meta (html), lamp: bool}]; axis: {ticks: [[frac, text]], meta}
  function drawTracks(box, rows, n, axis, hl) {
    box.innerHTML = ''; const out = [];
    rows.forEach(r => {
      const row = document.createElement('div'); row.className = 'tr';
      row.innerHTML = `<div class="lbl">${r.lamp ? '<i class="ldot"></i>' : ''}${r.label}</div><div class="strip${r.pending ? ' pend' : ''}">${r.pending ? PEND : ''}<div class="ph"></div></div><div class="meta">${r.pending ? PEND : r.meta || ''}</div>`;
      box.appendChild(row);
      const stripEl = row.querySelector('.strip');
      if (r.error) { stripEl.innerHTML = `<span class="err">data error: ${esc(r.error)}</span>`; out.push({ r }); return; }
      if (r.pending) { out.push({ r }); return; }
      const svg = C.strip(stripEl, r.arr, r.color, n);
      const rect = (x, w, attrs) => { const e = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        Object.entries({ x, y: .5, width: w, height: 9, ...attrs }).forEach(([k, v]) => e.setAttribute(k, v)); svg.appendChild(e); };
      for (const [s0, s1] of r.outline || []) rect(s0, s1 - s0 + 1, { fill: 'none', stroke: col('accent'), 'stroke-width': 1.5, 'stroke-dasharray': '3 2', 'vector-effect': 'non-scaling-stroke' });
      if (hl) rect(hl[0], hl[1] - hl[0] + 1, { y: 0, height: 10, fill: 'rgba(255,255,255,.06)', stroke: col('grey-2'), 'stroke-width': 1, 'vector-effect': 'non-scaling-stroke' });
      out.push({ r, stripEl, dot: row.querySelector('.ldot') });
    });
    if (axis) { const ax = document.createElement('div'); ax.className = 'tr';
      ax.innerHTML = `<div class="lbl mut">${axis.label || 'lap distance'}</div><div class="axis">${axis.ticks.map(([f, s]) => `<span style="position:absolute;left:${f * 100}%;transform:translateX(${f === 0 ? 0 : f === 1 ? -100 : -50}%)">${s}</span>`).join('')}</div><div class="meta mut">${axis.meta || ''}</div>`;
      box.appendChild(ax); }
    return out;
  }
  const bits = s => [...String(s)].map(Number);
  const ticks5 = (n, f) => [0, .25, .5, .75, 1].map(x => [x, f(Math.min(n - 1, Math.round(x * (n - 1))))]);
  const blkMeta = (arr, t) => { const bl = blocks(arr, t); return `${bl.length} blocks · median ${bl.length ? median(bl.map(x => x.dur)).toFixed(2) + ' s' : '–'} · ${bl.filter(x => x.dur < 0.5).length} under 0.5 s`; };
  // playback: moves the playhead over [a, b] of the given strips at 1×, lights each row's dot when its array is on
  function player(btn, clock, getState) {
    let playing = false, raf = 0, t0 = 0;
    const label = btn.textContent;
    const stop = () => { playing = false; cancelAnimationFrame(raf); btn.textContent = label; const s = getState(); if (s) s.out.forEach(o => { if (o.dot) o.dot.classList.remove('on'); if (o.r && o.r.onStop) o.r.onStop(); }); };
    const frame = now => { if (!playing) return; const s = getState(); if (!s) return stop();
      const el = (now - t0) / 1000, dur = s.t[s.n] - s.t[0];
      let k = 0; while (k < s.n - 1 && s.t[k + 1] - s.t[0] <= el) k++;
      s.out.forEach(o => { if (o.r && o.r.arr) { if (o.dot) o.dot.classList.toggle('on', +o.r.arr[k] === 1); if (o.r.onRow) o.r.onRow(k); }
        const ph = o.stripEl && o.stripEl.querySelector('.ph'); if (ph) { ph.style.display = 'block'; ph.style.left = (k / s.n * 100) + '%'; } });
      clock.textContent = `${el.toFixed(1)} s / ${dur.toFixed(1)} s`;
      if (el >= dur) return stop(); raf = requestAnimationFrame(frame); };
    btn.onclick = () => { if (playing) return stop(); const s = getState(); if (!s) return; s.out.forEach(o => o.r && o.r.onStart && o.r.onStart());
      playing = true; t0 = performance.now(); btn.textContent = '❚❚ Stop'; raf = requestAnimationFrame(frame); };
    document.addEventListener('deck:leave', stop);
    return stop;
  }

  // ---- flicker: Model 1 cue vs lamp on one lap (race_data.js) ----
  let flick = null;
  { const F = P.flicker || {}, sc = sceneOf(F.stint), rr = sc && F.lap != null ? lapRows(sc, F.lap) : null, ml = raceCar(sc, 'ml');
    $('tlFlickerTitle').textContent = `Model 1 on ${(stintById(F.stint) || {}).label || F.stint}, lap ${F.lap}: what test.py scores and what the driver would see`;
    if (!rr || !ml) $('tlFlicker').innerHTML = `<div class="small mut">${PEND} lap or car not found in race_data.js</div>`;
    else { const [a, b] = rr, n = b - a + 1, t = ml.t.slice(a, b + 2);
      const rows = [{ label: `<i class="swatch" style="border-color:${col('accent')}"></i>Driver braking (log)`, arr: sc.brake.slice(a, b + 1).map(v => v > 0 ? 1 : 0), color: col('accent') }];
      rows[0].meta = `<span class="mut">${blocks(rows[0].arr, t).length} brake applications</span>`;
      for (const [key, lbl, c] of [['cue', 'Model 1 cue (scored)', colorOf('m1s')], ['lamp', 'Model 1 lamp (hmi filter)', col('grey-2')]]) {
        const arr = ml[key] ? ml[key].slice(a, b + 1) : null; rows.push(arr ? { label: `${sw('m1s')}${lbl}`, arr, color: c, meta: blkMeta(arr, t), lamp: true } : { label: lbl, pending: true }); }
      const out = drawTracks($('tlFlicker'), rows, n, { ticks: ticks5(n, k => Math.round(sc.ld[a + k]) + ' m'), meta: `${n} rows, ${(t[n] - t[0]).toFixed(1)} s` });
      flick = { out, n, t };
      const lampRows = out.filter(o => o.r.lamp);
      $('lampsFlicker').innerHTML = lampRows.map((o, k) => `<div class="lamp"><i id="lamp${k}"></i><span>${o.r.label}</span><em id="lampN${k}"></em></div>`).join('');
      lampRows.forEach((o, k) => { let c = 0, last = -1; o.r.onStart = () => { c = 0; last = -1; $('lampN' + k).textContent = '0 flashes'; };
        o.r.onRow = j => { for (let r = last + 1; r <= j; r++) if (+o.r.arr[r] === 1 && (r === 0 || +o.r.arr[r - 1] !== 1)) c++; last = j;
          $('lampN' + k).textContent = c + ' flashes'; $('lamp' + k).classList.toggle('on', +o.r.arr[j] === 1); };
        o.r.onStop = () => $('lamp' + k).classList.remove('on'); });
      player($('lampPlay'), $('lampClock'), () => flick); }
    // whole-stint block stats: Model 1 from race_data.js, others from timeline_data.js (perfect driver = test.py)
    const o = L.stint[F.stint];
    const rows = [['cue (scored)', o && o.cue], ['lamp (filtered)', o && o.lamp]].map(([lbl, s]) =>
      `<tr><td>${mName('m1s')} ${lbl}</td><td>${s ? s.perLap.toFixed(1) : PEND}</td><td>${s ? s.med.toFixed(2) + ' s' : PEND}</td><td>${s ? s.under : PEND}</td></tr>`);
    for (const id of ['m3s', 'm4s']) { const x = T && T.stint === F.stint ? TL(id, 'perfect') : null, s = x && x.stint;
      const bpl = s ? s.blocksPerLap.reduce((p, q) => p + q, 0) / s.blocksPerLap.length : null;
      rows.push(`<tr><td>${mName(id)} cue</td><td>${vh(bpl, 1)}</td><td>${vh(s && s.medianBlockS, 2, ' s')}</td><td>${vh(s && s.blocksUnder05, 0)}</td></tr>`); }
    $('flickerStats').innerHTML = `<thead><tr><th>${esc((stintById(F.stint) || {}).label || F.stint)}</th><th>Blocks a lap</th><th>Median block</th><th>Blocks under 0.5 s</th></tr></thead><tbody>${rows.join('')}</tbody>`; }

  // ---- human model ----
  { const H = P.human, fmtP = (l, p) => { const v = l.params[p.key], s = p.sd ? l.params[p.sd] : null, k = p.scale || 1, d = p.unit === '%' ? 0 : 2;
      if (!isNum(v)) return vh(v); return (v * k).toFixed(d) + (isNum(s) && s > 0 ? `<span class="mut"> ±${(s * k).toFixed(d)}</span>` : ''); };
    const tbl = lvls => `<thead><tr><th>Parameter</th>${lvls.map(l => `<th>${esc(l.label)}</th>`).join('')}</tr></thead><tbody>` +
      H.paramDefs.map(p => `<tr><td>${esc(p.label)} (${p.unit})</td>${lvls.map(l => `<td>${fmtP(l, p)}</td>`).join('')}</tr>`).join('') + '</tbody>';
    $('levelTable').innerHTML = tbl(H.levels);
    $('levelMini').innerHTML = tbl(H.levels.filter(l => l.id !== 'perfect'));
    $('researchTable').innerHTML = `<thead><tr><th>Parameter</th><th>Basis</th><th style="text-align:left">Why these values</th><th style="text-align:left">Sources</th></tr></thead><tbody>` +
      P.research.rows.map(r => `<tr><td>${esc(r.param)}</td><td style="font-family:var(--font-ui)">${esc(r.basis)}</td><td class="wrap">${esc(r.why)}</td><td class="wrap">${r.refs.map(esc).join('<br>')}</td></tr>`).join('') + '</tbody>';
    $('levelRefs').innerHTML = 'Sources: ' + [...new Set(P.research.rows.flatMap(r => r.refs))].map(esc).join('; ') + '. Report: <code>' + esc(P.research.report) + '</code>'; }

  // ---- the driver, made visible (timeline_data.js) ----
  { const box = $('tlDriver'), zbox = $('tlZoom'), want = ['m1s', 'm3s', 'm4s'];
    if (!T) { box.innerHTML = `<div class="small mut">${PEND} timeline_data.js not found. Run solution/pres_timeline.py.</div>`; zbox.innerHTML = ''; $('driverStats').innerHTML = ''; $('tlDriverTitle').textContent = 'Light and foot';
      ['zPrev', 'zNext', 'zPlay'].forEach(id => $(id).disabled = true); }
    else {
      const lv = T.levelParams.typical ? 'typical' : Object.keys(T.levelParams).find(k => k !== 'perfect') || 'perfect', lvl = LV(lv) || { label: lv };
      const n = T.rows, t = T.lapTime.concat([T.lapTime[n - 1] + T.rowS]), brake = bits(T.brake);
      $('tlDriverTitle').textContent = `${L.tl.stintLabel}, lap ${T.lap}: the light each model shows and what a simulated ${lvl.label.toLowerCase()} driver does (seed ${T.seed})`;
      const extraSel = $('tlExtra'), extras = Object.keys(T.models).filter(id => !want.includes(id) && M(id));
      extraSel.innerHTML = '<option value="">none</option>' + extras.map(id => `<option value="${id}">${esc(short(id))}</option>`).join('');
      const pick = () => [...want, extraSel.value].filter(Boolean);
      // braking approaches = brake onsets in the lap; zoom window 7 s before to 1 s after
      const onsets = []; for (let i = 1; i < n; i++) if (brake[i] && !brake[i - 1]) onsets.push(i);
      const wins = onsets.map(i => [Math.max(0, i - 70), Math.min(n - 1, i + 10)]);
      const m4 = TL('m4s', lv);
      let zi = Math.max(0, wins.findIndex(([a, b]) => m4 && m4.lap.missed.some(([s]) => s >= a && s <= b)));
      if (m4 && !(m4.lap.missed.length)) zi = Math.max(0, wins.findIndex(([a, b]) => bits(m4.lap.cue).slice(a, b + 1).some(Boolean)));
      const rowsFor = (ids, a, b, zoom) => {
        const rows = [{ label: `<i class="swatch" style="border-color:${col('accent')}"></i>Driver braking (log)`, arr: brake.slice(a, b + 1), color: col('accent'),
          meta: zoom ? '' : `<span class="mut">${blocks(brake, t).length} brake applications</span>` }];
        for (const id of ids) { const x = TL(id, lv);
          if (!x) { rows.push({ label: `${sw(id)}${esc(short(id))} light`, pending: true }, { label: `${esc(short(id))} driver`, pending: true }); continue; }
          const cue = bits(x.lap.cue).slice(a, b + 1), app = bits(x.lap.app).slice(a, b + 1);
          const miss = x.lap.missed.filter(([s, e]) => e >= a && s <= b).map(([s, e]) => [Math.max(s, a) - a, Math.min(e, b) - a]);
          let mc = '';
          if (zoom) { // measured delays of the blocks in this window: first applied row after a cue start, last applied row after a cue end
            const cb = blocks(cue, null), ab = blocks(app, null), d = [];
            for (const c of cb) { const hit = ab.find(q => q.s >= c.s && q.s <= c.e + 12); if (hit) d.push([(hit.s - c.s) * T.rowS, (hit.e - c.e) * T.rowS]); }
            const md = k => median(d.map(x => x[k]));
            mc = (d.length ? `${d.length} block${d.length > 1 ? 's' : ''} followed: lift +${md(0).toFixed(1)} s, release +${md(1).toFixed(1)} s${d.length > 1 ? ' (median)' : ''}` : '')
              + (miss.length ? `${d.length ? '<br>' : ''}<span class="fail">${miss.length} missed</span>` : '') || '<span class="mut">no cue here</span>';
          }
          rows.push({ label: `${sw(id)}<b>${esc(short(id))}</b> light`, arr: cue, color: colorOf(id), lamp: true,
            meta: zoom ? '' : `${x.lap.shown} blocks shown · ${(x.lap.cueRows * T.rowS).toFixed(1)} s lit` });
          rows.push({ label: `<span class="mut">${esc(short(id))} driver's foot</span>`, arr: app, color: col('grey-1'), outline: miss, lamp: true,
            meta: zoom ? mc : `${x.lap.missedN ? `<span class="fail">${x.lap.missedN} missed</span>` : '0 missed'} · ${(x.lap.appRows * T.rowS).toFixed(1)} s lifted` }); }
        return rows; };
      let zoomState = null;
      const draw = () => {
        const ids = pick(), [a, b] = wins[zi] || [0, n - 1];
        drawTracks(box, rowsFor(ids, 0, n - 1, false), n, { ticks: ticks5(n, k => Math.round(T.lapDistance[k]) + ' m'), meta: `${n} rows, ${(t[n] - t[0]).toFixed(1)} s` }, [a, b]);
        const zn = b - a + 1, zt = t.slice(a, b + 2);
        const zout = drawTracks(zbox, rowsFor(ids, a, b, true), zn, { label: 'time to braking', ticks: ticks5(zn, k => (T.lapTime[a + k] - T.lapTime[onsets[zi]]).toFixed(1) + ' s') });
        zoomState = { out: zout, n: zn, t: zt };
        $('tlZoomTitle').textContent = `Braking approach ${zi + 1} of ${wins.length}, close up (${Math.round(T.lapDistance[a])}–${Math.round(T.lapDistance[b])} m)`;
        $('lgDriver').innerHTML = `<span><i class="swatch" style="border-color:${col('grey-1')}"></i>driver's foot off the throttle (applied)</span><span><i class="swatch dash" style="border-color:${col('accent')}"></i>cue block the driver missed</span><span class="mut">the highlight marks the approach shown close up</span>`;
        const stat = id => { const x = TL(id, lv); if (!x) return `<tr><td>${mName(id)}</td><td colspan="6">${PEND}</td></tr>`;
          const s = x.stint, sc = x.score;
          return `<tr><td>${mName(id)}</td><td>${s.blocks}</td><td>${s.missed ? `<span class="fail">${s.missed}</span>` : 0}</td><td>${vh(sc.total)}</td><td>${vh(sc.dt, 2, ' s')}</td><td>${vh(sc.minV, 1, ' V')}</td><td>${sc.fails && sc.fails.length ? `<span class="fail">${esc(sc.fails.join(', '))}</span>` : 'pass'}</td></tr>`; };
        $('driverStats').innerHTML = `<thead><tr><th>${esc(lvl.label)} driver</th><th>Blocks shown</th><th>Missed</th><th>Score (ours)</th><th>Behind never-cue</th><th>Lowest V</th><th>Gates</th></tr></thead><tbody>${ids.map(stat).join('')}</tbody>`;
      };
      draw();
      extraSel.onchange = draw;
      $('zPrev').onclick = () => { zi = (zi - 1 + wins.length) % wins.length; stopZ(); draw(); };
      $('zNext').onclick = () => { zi = (zi + 1) % wins.length; stopZ(); draw(); };
      const stopZ = player($('zPlay'), $('zClock'), () => zoomState);
    } }

  // ---- M3: blocks per lap (timeline_data.js, perfect driver) ----
  { const laps = P.scoring.laps, ids = T ? Object.keys(T.models).filter(id => M(id) && TL(id, 'perfect')) : [];
    const series = ids.map(id => ({ label: short(id), color: colorOf(id), dash: dashOf(id), values: TL(id, 'perfect').stint.blocksPerLap.map((v, k) => [k + 1, v]) }));
    if (!series.length) series.push({ label: 'timeline_data.js', color: col('grey-2'), values: null });
    const mx = Math.max(15, ...series.flatMap(s => (s.values || []).map(p => p[1] || 0)));
    C.line($('chBlocks'), { xDomain: [1, laps], yDomain: [0, Math.ceil(mx / 10) * 10], xLabel: 'Lap', yLabel: 'Cue blocks in the lap', xName: 'Lap', series,
      refs: [{ y: P.rules.maxBlocksPerLap, label: `cap of ${P.rules.maxBlocksPerLap} a lap`, color: col('m3'), dash: '4 4' }], legendEl: $('lgBlocks') }); }

  // ---- official results ----
  { const ids = ['nocue', ...models.map(m => m.id)];
    const row = id => { const o = id === 'nocue' ? { ...P.baseline.official.perStint, weighted: P.baseline.official.weighted, gates_pass: P.baseline.official.gates_pass } : null;
      const v = k => o ? o[k] : res(id, 'official.' + k);
      const ow = id === 'nocue' ? o : (isObj(RES[id]) && RES[id].official) || null;
      return `<tr${id === 'm1s' ? ' class="hl"' : ''}${notBuilt(id) ? ' class="nbuilt"' : ''}><td>${mName(id)}</td>${pub.map(s => `<td>${vh(v(s.id))}</td>`).join('')}<td class="w">${vh(v('weighted'))}${checkWeighted(ow, id)}</td><td>${id === 'nocue' ? vh(o.gates_pass) : gatesCell(id)}</td></tr>`; };
    $('offTable').innerHTML = `<thead><tr><th>Model</th>${pub.map(s => `<th>${s.id}</th>`).join('')}<th>Weighted</th><th>Gates</th></tr></thead><tbody>${ids.map(row).join('')}</tbody>`;
    $('wList').textContent = pub.map(s => `${s.id} ${s.weight.toFixed(1)}`).join(', ');
    $('offSrc').innerHTML = `official test.py; never cue: ${esc(P.baseline.official.source)}; models: results.models.*.official${P.results.meta ? ' (' + metaLine(P.results.meta, 'off') + ')' : ''}${P.resultsSource && !P.results.meta ? '. Before the fill: ' + Object.entries(P.resultsSource).map(([k, v]) => esc(short(k) + ': ' + v)).join('; ') : ''}`;
    const gids = ids.filter(id => id === 'nocue' || !notBuilt(id));
    C.bars($('chOffW'), { cats: [{ id: 'w', label: 'Weighted, 5 public stints' }], groups: gids.map(id => ({ id, label: short(id), color: colorOf(id), dash: id === 'nocue' || M(id).kind === 'neural' || M(id).pedal })),
      value: (c, g) => g === 'nocue' ? P.baseline.official.weighted : res(g, 'official.weighted'), yMax: P.scoring.autoMax, yTicks: [0, 20, 40, 60, 80], yLabel: 'Points', legendEl: $('lgOffW') }); }
  // source lines print only the short scalar keys of results.meta that belong to that section (the long protocol text
  // stays in results.json); with no key list, every scalar is printed
  function metaLine(meta, which) {
    const keys = { off: ['date'], hum: ['date', 'pub_seeds', 'harness'], gen: ['date', 'gen_stints', 'gen_human_seeds', 'harness'] }[which];
    return Object.entries(meta).filter(([k, v]) => v != null && typeof v !== 'object' && (!keys || keys.includes(k))).map(([k, v]) => `${esc(k)}: ${esc(v)}`).join(', '); }

  // ---- human-in-the-loop results ----
  { const ids = models.map(m => m.id);
    const nSeeds = id => { const ns = levels.map(l => res(id, `human_pub.${l.id}.n_seeds`)).filter(isNum); return ns.length ? Math.max(...ns) : res(id, 'human_pub.typical.n_seeds'); };
    $('humTable').innerHTML = `<thead><tr><th>Model</th>${levels.map(l => `<th>${esc(l.label)}</th>`).join('')}<th>Human seeds</th></tr></thead><tbody>` +
      ids.map(id => `<tr${notBuilt(id) ? ' class="nbuilt"' : ''}><td>${mName(id)}</td>${levels.map(l => `<td>${humCell(id, l.id)}</td>`).join('')}<td>${vh(nSeeds(id), 0)}</td></tr>`).join('') + '</tbody>';
    $('humNote').innerHTML = `Our simulated driver (<code>${esc(P.human.harness)}</code>), not the official score. ✕N counts runs with a gate failure. Pedal variants get the added <code>driver_lift</code> key here. Every model gets the same stints and the same driver random draws.${P.results.meta ? ' ' + metaLine(P.results.meta, 'hum') : ''}`;
    const series = ids.filter(id => !notBuilt(id)).map(id => { const pts = levels.map((l, k) => [k, res(id, `human_pub.${l.id}.weighted`)]);
      return { label: short(id), color: colorOf(id), dash: dashOf(id), values: pts.some(p => isNum(p[1])) ? pts : null }; });
    const hv = series.flatMap(s => (s.values || []).map(p => p[1]).filter(isNum)), y0 = hv.length ? Math.max(0, Math.floor((Math.min(...hv) - 5) / 10) * 10) : 0;
    C.line($('chHum'), { xDomain: [-.2, levels.length - .8], xCats: levels.map(l => l.label), xTicks: levels.map((_, k) => k), yDomain: [y0, P.scoring.autoMax], yTicks: [0, 10, 20, 30, 40, 50, 60, 70, 80].filter(v => v >= y0),
      xLabel: 'Simulated driver level (ours)', yLabel: 'Weighted points', xName: 'Driver', series, legendEl: $('lgHum') });
    const sel = $('humPick'); sel.innerHTML = ids.filter(id => !notBuilt(id)).map(id => `<option value="${id}">${esc(short(id))} · ${esc(fname(M(id).file))}</option>`).join('');
    const drawStint = () => { const id = sel.value;
      $('humStint').innerHTML = `<thead><tr><th>Driver</th>${pub.map(s => `<th>${s.id}</th>`).join('')}<th>Weighted</th><th>Gate-fail runs</th><th>Seeds</th></tr></thead><tbody>` +
        levels.map(l => { const ps = res(id, `human_pub.${l.id}.per_stint`), f = res(id, `human_pub.${l.id}.fails`);
          return `<tr><td>${esc(l.label)}</td>${pub.map(s => `<td>${vh(isObj(ps) && !ps.na ? (s.id in ps ? ps[s.id] : NA('not run')) : ps)}</td>`).join('')}<td class="w">${vh(res(id, `human_pub.${l.id}.weighted`))}</td>` +
            `<td>${isNum(f) && f > 0 ? `<span class="fail">${f}</span>` : vh(f, 0)}</td><td>${vh(res(id, `human_pub.${l.id}.n_seeds`), 0)}</td></tr>`; }).join('') + '</tbody>'; };
    sel.onchange = drawStint; drawStint(); }

  // ---- generated stints ----
  { const ids = models.map(m => m.id);
    const nOf = id => { for (const l of levels) { const v = res(id, `gen.${l.id}.n`); if (isNum(v)) return v; } return res(id, 'gen.typical.n'); };
    const minV = id => { const vs = levels.map(l => [l.label, res(id, `gen.${l.id}.min_v`)]).filter(p => isNum(p[1]));
      if (!vs.length) return vh(res(id, 'gen.typical.min_v'), 1, ' V'); const w = vs.reduce((a, b) => b[1] < a[1] ? b : a);
      return `<span class="${w[1] < R.gates.volt ? 'fail' : ''}" title="lowest over the levels run: ${esc(w[0])}">${w[1].toFixed(1)} V</span><br><span class="small mut">${esc(w[0])}</span>`; };
    $('genTable').innerHTML = `<thead><tr><th>Model</th><th>Stints</th>${levels.map(l => `<th>${esc(l.label)} driver</th>`).join('')}<th>Lowest V</th></tr></thead><tbody>` +
      ids.map(id => `<tr${notBuilt(id) ? ' class="nbuilt"' : ''}><td>${mName(id)}</td><td>${vh(nOf(id), 0)}</td>${levels.map(l => `<td>${genCell(id, l.id)}</td>`).join('')}<td>${minV(id)}</td></tr>`).join('') + '</tbody>';
    $('genSrc').innerHTML = `results.models.*.gen: generated stints (gen.random_scenario), mean of per-stint totals ± standard error; gate fails = runs that broke a gate (score 0, kept in the mean). Perfect = test.py physics; other levels = our simulated driver. Pedal variants (·P) get the added driver_lift key in these runs.${P.results.meta ? ' ' + metaLine(P.results.meta, 'gen') : ''}`;
    const f = (id, lv) => res(id, `gen.${lv}.fails`), v = (id, lv) => res(id, `gen.${lv}.min_v`);
    const XM = (P.results.meta && P.results.meta.extra_per_model) || {}, runs = (id, lv) => { const x = get(XM, `${id}.gen.${lv}.n_runs`); return isNum(x) ? x : null; };
    const gtt = id => ['good', 'typical', 'tired'].map(lv => vh(f(id, lv), 0)).join(' / ');
    const pedalPerf = models.filter(m => m.pedal && isNum(f(m.id, 'perfect')) && f(m.id, 'perfect') > 0);
    const partner = id => models.find(m => !m.pedal && m.group === M(id).group && m.kind === M(id).kind && !m.variant === !M(id).variant) || null;
    $('safetyText').innerHTML = `<p>${esc(P.safetyFinding.mechanism)}</p>
      <p>Typical driver on generated stints: Model 1 had <b>${vh(f('m1s', 'typical'), 0)}</b> of ${vh(runs('m1s', 'typical'), 0)} runs with a gate failure, lowest ${vh(v('m1s', 'typical'), 1, ' V')}, against ${vh(f('m1s', 'perfect'), 0)} of ${vh(runs('m1s', 'perfect'), 0)} with the perfect driver, lowest ${vh(v('m1s', 'perfect'), 1, ' V')}. Model 3 had <b>${vh(f('m3s', 'typical'), 0)}</b>, lowest ${vh(v('m3s', 'typical'), 1, ' V')}. The voltage gate is ${R.gates.volt} V.</p>
      <p>With the late-driver margin, failed runs out of ${vh(runs('m2s', 'typical'), 0)} each at good / typical / tired: Model 2 <b>${gtt('m2s')}</b>, Model 4 <b>${gtt('m4s')}</b>. Model 3, without it, had ${gtt('m3s')}.</p>
      ${pedalPerf.length ? `<p>With the pedal key present, ${pedalPerf.map(m => esc(short(m.id))).join(', ')} also failed ${pedalPerf.map(m => vh(f(m.id, 'perfect'), 0)).join(' / ')} of ${vh(runs(pedalPerf[0].id, 'perfect'), 0)} runs with the <i>perfect</i> driver, lowest ${pedalPerf.map(m => vh(v(m.id, 'perfect'), 1, ' V')).join(' / ')}. Their no-pedal partners: ${pedalPerf.map(m => { const p = partner(m.id); return p ? esc(short(p.id)) + ' ' + vh(f(p.id, 'perfect'), 0) : ''; }).join(', ')}.</p>` : ''}
      <p>${esc(P.safetyFinding.bar)}</p>`;
    $('extraGates').innerHTML = `<thead><tr><th>Model</th><th style="text-align:left">Sample</th><th>Stints</th><th>Gate failures</th><th>Lowest V</th></tr></thead><tbody>` +
      Object.entries(P.extraGates).flatMap(([id, list]) => list.map(g => `<tr><td>${mName(id)}</td><td style="text-align:left;font-family:var(--font-ui)" title="${esc(g.source)}">${esc(g.sample)}</td><td>${vh(g.n, 0)}</td><td>${g.fails > 0 ? `<span class="fail">${g.fails}</span>` : vh(g.fails, 0)}</td><td>${vh(g.minV, 1, ' V')}</td></tr>`)).join('') + '</tbody>'; }

  // ---- lap by lap (timeline_data.js) ----
  { const laps = P.scoring.laps, lvs = T ? Object.keys(T.levelParams) : [], btns = $('lapLevelBtns');
    let cur = lvs.includes('typical') ? 'typical' : lvs[0];
    const draw = () => {
      btns.innerHTML = lvs.map(l => `<button data-l="${l}" class="${l === cur ? 'on' : ''}">${esc((LV(l) || { label: l }).label)}</button>`).join('') || PEND;
      btns.querySelectorAll('button').forEach(b => b.onclick = () => { cur = b.dataset.l; draw(); });
      const ids = T ? Object.keys(T.models).filter(id => M(id) && TL(id, cur)) : [];
      const mk = key => ids.map(id => ({ label: short(id), color: colorOf(id), dash: dashOf(id), values: TL(id, cur).stint[key].map((v, k) => [k + 1, v]) }));
      const soc = [{ label: 'Never cue', color: colorOf('nocue'), dash: dashOf('nocue'), values: T ? T.nocue.socEndOfLap.map((v, k) => [k + 1, v]) : null }, ...mk('socEndOfLap')];
      C.line($('chSoc'), { xDomain: [1, laps], yDomain: [-5, 100], yTicks: [0, 25, 50, 75, 100], xLabel: 'Lap', yLabel: 'State of charge (%)', xName: 'Lap', fmtY: (v, tip) => tip ? v.toFixed(1) + ' %' : v + ' %',
        series: soc, refs: [{ y: R.gates.soc, label: `${R.gates.soc} % gate`, color: col('accent') }], legendEl: $('lgSoc') });
      const lost = mk('timeLostEndOfLap'); if (!lost.length) lost.push({ label: 'timeline_data.js', color: col('grey-2'), values: null });
      const all = lost.flatMap(s => (s.values || []).map(p => p[1] || 0)), lmax = Math.max(4, ...all);
      C.line($('chLost'), { xDomain: [1, laps], yDomain: [Math.min(0, ...all), Math.ceil(lmax)], xLabel: 'Lap', yLabel: 'Seconds behind never-cue', xName: 'Lap',
        fmtY: (v, tip) => tip ? v.toFixed(2) + ' s' : v + ' s', series: lost, refs: [{ y: P.scoring.paceFreeS, label: `pace points start to drop at +${P.scoring.paceFreeS} s`, color: col('grey-2') }], legendEl: $('lgLost') }); };
    draw(); }

  // ---- neural vs teacher ----
  { const nn = models.filter(m => m.kind === 'neural');
    const dcell = (id, tid, path, d = 2) => { const a = res(id, path), b = res(tid, path);
      if (!isNum(a) || !isNum(b)) return `${vh(a, d)}<br><span class="small mut">teacher ${vh(b, d)}</span>`;
      const x = a - b; return `${a.toFixed(d)}<br><span class="small ${x < 0 ? 'neg' : 'pos'}">${x >= 0 ? '+' : '−'}${Math.abs(x).toFixed(d)}</span>`; };
    const fcell = (id, tid) => { const a = res(id, 'gen.typical.fails'), b = res(tid, 'gen.typical.fails');
      return `${isNum(a) && a > 0 ? `<span class="fail">${a}</span>` : vh(a, 0)}<br><span class="small mut">teacher ${vh(b, 0)}</span>`; };
    $('nnTable').innerHTML = `<thead><tr><th>Neural version</th><th>Teacher</th><th>Official weighted</th><th>Typical driver, weighted</th><th>Tired driver, weighted</th><th>Generated, typical: mean</th><th>Generated, typical: gate fails</th></tr></thead><tbody>` +
      nn.map(m => `<tr${notBuilt(m.id) ? ' class="nbuilt"' : ''}><td>${mName(m.id)}<br><span class="small mut">${esc(m.variant || '')}</span></td><td>${mName(m.teacher)}</td>` + (notBuilt(m.id) ? `<td colspan="5" style="text-align:center">${vh({ notBuilt: true })}</td></tr>` : `<td>${dcell(m.id, m.teacher, 'official.weighted')}</td>` +
        `<td>${dcell(m.id, m.teacher, 'human_pub.typical.weighted')}</td><td>${dcell(m.id, m.teacher, 'human_pub.tired.weighted')}</td><td>${dcell(m.id, m.teacher, 'gen.typical.mean')}</td><td>${fcell(m.id, m.teacher)}</td></tr>`)).join('') + '</tbody>';
    const pairs = T ? nn.filter(m => TM(m.id) && TM(m.teacher)) : [];
    $('nnTl').innerHTML = !T ? `<tbody><tr><td>${PEND}</td></tr></tbody>` : `<thead><tr><th>Model</th><th>Driver</th><th>Score (ours)</th><th>Blocks shown</th><th>Missed</th><th>Behind never-cue</th></tr></thead><tbody>` +
      (pairs.length ? pairs.flatMap(m => Object.keys(T.levelParams).flatMap(lv => [m.teacher, m.id].map(id => { const x = TL(id, lv); return x ? `<tr${id === m.id ? '' : ' class="sub"'}><td>${mName(id)}</td><td>${esc((LV(lv) || { label: lv }).label)}</td><td>${vh(x.score.total)}</td><td>${x.stint.blocks}</td><td>${x.stint.missed}</td><td>${vh(x.score.dt, 2, ' s')}</td></tr>` : ''; }))).join('')
        : `<tr><td colspan="6">${PEND} no neural version and its teacher in timeline_data.js yet</td></tr>`) + '</tbody>';
    $('nnNotes').innerHTML = nn.map(m => { const note = { ...(P.neuralNotes || {}), ...((P.results.meta && P.results.meta.neural_notes) || {}) }[m.id];
      return `<p>${mName(m.id)}: ${notBuilt(m.id) ? vh({ notBuilt: true }) : note ? esc(note) : PEND}</p>`; }).join(''); }

  // ---- HMI ----
  $('hmiLeds').innerHTML = '<i class="wled on"></i>'.repeat(8);
  $('hmiTable').innerHTML = `<thead><tr><th>Stint</th><th>Cue blocks a lap</th><th>Cue blocks under 0.5 s (stint)</th><th>Lamp flashes a lap</th><th>Flashes under 0.5 s (stint)</th></tr></thead><tbody>` +
    pub.map(s => { const o = L.stint[s.id]; return o && o.cue && o.lamp ? `<tr${o.lowCharge ? ' class="hl"' : ''}><td>${esc(s.label)}</td><td>${o.cue.perLap.toFixed(1)}</td><td>${o.cue.under}</td><td>${o.lamp.perLap.toFixed(1)}</td><td>${o.lamp.under}</td></tr>` : ''; }).join('') + '</tbody>';

  // ---- step-time limit (results.meta timing; Lessons section) ----
  { const el = $('limStep'), meta = P.results.meta;
    const st = meta && meta.step_timing_single_process, om = meta && meta.official_avg_step_ms_max_over_stints;
    if (el && isObj(st) && isObj(om)) {
      const fileOf = id => (isObj(RES[id]) && RES[id].file) || fname(M(id).file);
      const ids = models.map(m => m.id).filter(id => isObj(st[fileOf(id)]) && isNum(st[fileOf(id)].max_ms));
      const over = ids.filter(id => st[fileOf(id)].max_ms > 100), under = ids.filter(id => st[fileOf(id)].max_ms <= 100);
      const rng = list => { const xs = list.map(id => st[fileOf(id)].max_ms); return xs.length ? `${Math.min(...xs).toFixed(0)}–${Math.max(...xs).toFixed(0)} ms` : ''; };
      const omax = Math.max(...models.map(m => om[m.id]).filter(isNum));
      el.innerHTML = over.length
        ? `The slowest single step is a lap-start planning step. Measured one file at a time on the public stints, it is over the 100 ms rule for ${over.map(id => esc(short(id))).join(', ')} (${rng(over)}). The others peak at ${rng(under)}. test.py records only the mean step time, at most ${omax.toFixed(2)} ms.`
        : `Every model's slowest single step is under 100 ms (${rng(under)}). The test.py mean is at most ${omax.toFixed(2)} ms.`;
    } else if (el) el.innerHTML = `Run time: ${PEND}`; }

  // ---- closing summary ----
  $('endTable').innerHTML = `<thead><tr><th>Model</th><th>Official</th><th>Typical driver (ours)</th><th>Generated, typical: gate fails</th><th>Inputs</th></tr></thead><tbody>` +
    models.map(m => { const f = res(m.id, 'gen.typical.fails');
      return `<tr${notBuilt(m.id) ? ' class="nbuilt"' : ''}><td>${mName(m.id)} <span class="small ink2">${esc(FAM(m.group).name)} · ${esc(kindLbl(m))}</span></td><td>${vh(res(m.id, 'official.weighted'))}</td><td>${humCell(m.id, 'typical')}</td>` +
        `<td>${isNum(f) && f > 0 ? `<span class="fail">${f}</span>` : vh(f, 0)}</td><td style="font-family:var(--font-ui)">${m.pedal ? pedalBadge() : 'official'}</td></tr>`; }).join('') + '</tbody>';

  // ---- data state: final values, placeholders, models not built ----
  { let fin = 0, pen = 0, nb = 0;
    const walk = v => { if (v === null || v === undefined) pen++; else if (isNum(v) || typeof v === 'boolean') fin++; else if (Array.isArray(v)) v.forEach(walk);
      else if (isObj(v) && !v.na && !v.fail && !v.notBuilt) Object.entries(v).forEach(([k, x]) => { if (k !== 'file') walk(x); }); else if (isObj(v) && v.fail) fin++; };
    for (const m of models) { const r = RES[m.id]; if (isObj(r) && r.notBuilt) nb++; else walk(r); }
    if (!T) pen++;
    const conf = models.filter(m => m.confirm && !notBuilt(m.id)).length;
    $('dataState').textContent = `data: ${fin} final · ${pen} pending · ${nb} not built${conf ? ` · ${conf} cards to confirm` : ''}`;
    window.__deckData = { final: fin, pending: pen, notBuilt: nb, cardsToConfirm: conf }; }

  // ---- navigation ----
  const secs = [...document.querySelectorAll('section.slide')];
  secs.forEach((s, k) => { const n = s.querySelector('.kicker .n'); if (n) n.textContent = String(k + 1).padStart(2, '0'); });
  $('idx').innerHTML = secs.map((s, k) => `<a href="#${s.id}" data-k="${k}"><span>${String(k + 1).padStart(2, '0')} ${esc(s.dataset.title)}</span><i></i></a>`).join('');
  let curK = 0;
  const setCur = k => { if (k === curK && $('secName').textContent) return; const prev = curK; curK = k;
    $('secNo').textContent = `${String(k + 1).padStart(2, '0')} / ${secs.length}`; $('secName').textContent = secs[k].dataset.title;
    document.querySelectorAll('#idx a').forEach((a, j) => a.classList.toggle('on', j === k));
    $('hud2').style.visibility = secs[k].id === 's-demo' ? 'hidden' : 'visible';   // keeps the 3D legend clear
    if (prev !== k) document.dispatchEvent(new CustomEvent('deck:leave', { detail: prev }));
    try { history.replaceState(null, '', location.search + '#' + secs[k].id); } catch (e) {} };
  const io = new IntersectionObserver(es => { let best = null; for (const e of es) if (e.isIntersecting && (!best || e.intersectionRatio > best.intersectionRatio)) best = e;
    if (best && best.intersectionRatio > 0.5 && !navLock) setCur(secs.indexOf(best.target)); }, { threshold: [0.5, 0.75] });
  secs.forEach(s => io.observe(s));
  // while a keyboard jump is scrolling, the observer must not pull the index back to the section being left
  let navLock = 0; const unlock = () => { clearTimeout(navLock); navLock = 0; };
  window.addEventListener('scrollend', () => { if (navLock) unlock(); });
  const go = k => { k = Math.max(0, Math.min(secs.length - 1, k)); clearTimeout(navLock); navLock = setTimeout(unlock, 2500);
    secs[k].scrollIntoView({ behavior: 'smooth', block: 'start' }); setCur(k); };
  window.addEventListener('keydown', e => {
    if (e.altKey || e.ctrlKey || e.metaKey) return;
    const tag = (document.activeElement && document.activeElement.tagName) || '', inField = /INPUT|SELECT|TEXTAREA/.test(tag);
    const next = e.key === 'PageDown' || (!inField && (e.key === 'ArrowDown' || e.key === 'ArrowRight'));
    const prev = e.key === 'PageUp' || (!inField && (e.key === 'ArrowUp' || e.key === 'ArrowLeft'));
    if (next || prev || (!inField && (e.key === 'Home' || e.key === 'End'))) {
      e.preventDefault(); e.stopPropagation(); if (inField) document.activeElement.blur();
      go(e.key === 'Home' ? 0 : e.key === 'End' ? secs.length - 1 : curK + (next ? 1 : -1)); }
  }, true);
  // 3D demo only renders while its section is on screen
  const demo = $('s-demo');
  new IntersectionObserver(es => es.forEach(e => window.Demo && window.Demo.setVisible(e.isIntersecting && e.intersectionRatio > 0.3)), { threshold: [0, 0.3, 0.6] }).observe(demo);
  const h = location.hash && secs.findIndex(s => '#' + s.id === location.hash); if (h > 0) setTimeout(() => go(h), 60); else setCur(0);
})();
