// Live 3D demo for presentation.html. view3d.js (unchanged) reads these top-level bindings of a classic script:
// S (current scenario), raceT (race clock, s), carMeta, carState(car, T), idxAt(car, T). They are declared here, with the
// same meaning as in index.html. view3d.js is imported only when the demo section is first shown, and S is set to null
// while the section is off screen, which makes view3d's render loop skip its frame (it returns early on !S).
let S = null, raceT = 0;
const carMeta = Object.fromEntries(window.RACE.cars.map(c => [c.id, c]));
function idxAt(c, T) { // last step whose cumulative time <= T (index.html)
  let lo = 0, hi = c.t.length - 1; if (T < c.t[0]) return 0;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (c.t[m] <= T) lo = m; else hi = m - 1; }
  return lo;
}
function carState(c, T) { // index.html, with the lap length read from RACE
  const sc = window.Demo ? window.Demo.scenario() : S;
  let i = idxAt(c, T), dnf = false, fin = false;
  if (c.dnf != null && i >= c.dnf) { i = c.dnf; dnf = T >= c.t[c.dnf]; }
  if (!dnf && i >= sc.n - 1) { i = sc.n - 1; fin = T >= c.t[sc.n - 1]; }
  return { i, dnf, fin, prog: (sc.lap[i] - 1) * window.RACE.lapLength + sc.ld[i] };
}

window.Demo = (() => {
  const R = window.RACE, $ = id => document.getElementById(id);
  const TK = n => getComputedStyle(document.documentElement).getPropertyValue('--' + n).trim();
  let cur = null, playing = false, last = 0, rtMode = false, savedSpeed = 20, maxT = 1, visible = false, loadState = 'idle';

  // HMI signals per car (index.html prepCar, unchanged logic): cue lamp, warning level, charge budget
  function prepCar(sc, c) {
    const n = sc.n, isNull = !carMeta[c.id].strategy || carMeta[c.id].strategy.startsWith('none');
    const hmiCue = new Uint8Array(n), warn = new Uint8Array(n), budget = new Float32Array(n);
    let vf = c.v[0], w = 0, hold = 0; const soc0 = c.soc[0];
    for (let i = 0; i < n; i++) {
      const raw = isNull ? sc.driverLift[i] : c.cue[i];
      hmiCue[i] = c.lamp ? c.lamp[i] : (raw && sc.brake[i] === 0 && sc.radius[i] >= 40 ? 1 : 0);
      vf += 0.15 * (c.v[i] - vf);
      const rate = (soc0 - c.soc[i]) / (i + 1), proj = c.soc[i] - rate * (n - 1 - i);
      budget[i] = proj - R.gates.soc;
      const r = (vf < 396 || c.soc[i] < 3) ? 2 : (vf < 402 || c.soc[i] < 5 || budget[i] < 0) ? 1 : 0;
      if (r >= w) { w = r; hold = 30; } else if (hold > 0) hold--; else w = r;
      warn[i] = w;
    }
    c.hmi = { cue: hmiCue, warn, budget, isNull };
    c.end = c.dnf != null ? c.t[c.dnf] : c.t[n - 1];
  }
  const fmt = t => { const m = Math.floor(t / 60), s = t - m * 60; return `${m}:${s.toFixed(1).padStart(4, '0')}`; };
  const activeCar = () => { const id = $('pickActive').value || R.cars[R.cars.length - 1].id; return cur.cars.find(c => c.id === id) || cur.cars[cur.cars.length - 1]; };

  function loadScenario() {
    cur = R.scenarios[+$('scenario').value];
    cur.cars.forEach(c => { if (!c.hmi) prepCar(cur, c); });
    if (visible) S = cur;
    maxT = Math.max(...cur.cars.map(c => c.end)) + 2; $('scrub').max = maxT; raceT = 0; setPlaying(false); drawStatic(); renderRes(); frame();
  }
  function renderRes() {
    const c = activeCar(), s = c.summary, m = carMeta[c.id];
    $('demoRes').innerHTML = `<div style="grid-column:1/-1;color:var(--ink-2)"><i class="cdot" style="background:${m.color}"></i>${m.name}</div>
      <div>Official points<b>${s.points} / 85</b></div><div>Stint time<b>${fmt(s.time)}</b></div>
      <div>End SoC<b>${s.endSoc} %</b></div><div>Lowest voltage<b style="${s.minV < R.gates.volt ? 'color:var(--accent)' : ''}">${s.minV} V</b></div>
      <div>Chatter events<b>${s.chatter}</b></div><div>${c.dnf != null ? `<b class="fail">DNF lap ${cur.lap[c.dnf]}</b><span>${c.dnfReason}</span>` : '<b>Finished</b>'}</div>`;
  }
  // ---- minimap (index.html drawStatic / drawTrack, smaller) ----
  let tf = null, trackImg = null;
  function drawStatic() {
    const cv = $('trackCv'), dpr = devicePixelRatio || 1, xs = R.track.x, zs = R.track.z, W = cv.clientWidth || 210, H = +(cv.dataset.h ||= cv.getAttribute('height'));   // data-h: view3d.js map swap
    const minx = Math.min(...xs), maxx = Math.max(...xs), minz = Math.min(...zs), maxz = Math.max(...zs);
    const s = Math.min((W - 20) / (maxx - minx), (H - 20) / (maxz - minz)), ox = (W - (maxx - minx) * s) / 2, oz = (H - (maxz - minz) * s) / 2;
    tf = { W, H, f: (x, z) => [ox + (x - minx) * s, H - (oz + (z - minz) * s)] };
    cv.width = W * dpr; cv.height = H * dpr;
    const off = document.createElement('canvas'); off.width = cv.width; off.height = cv.height; const x = off.getContext('2d'); x.scale(dpr, dpr);
    const pts = xs.map((v, i) => tf.f(v, zs[i])); x.lineCap = x.lineJoin = 'round';
    x.strokeStyle = TK('grey-3'); x.lineWidth = 2; x.beginPath(); pts.forEach((p, i) => i ? x.lineTo(...p) : x.moveTo(...p)); x.closePath(); x.stroke();
    x.strokeStyle = TK('accent'); x.lineWidth = 2.5; for (let i = 1; i < pts.length; i++) if (R.track.brake[i]) { x.beginPath(); x.moveTo(...pts[i - 1]); x.lineTo(...pts[i]); x.stroke(); }
    trackImg = off;
  }
  function drawTrack() {
    const cv = $('trackCv'), x = cv.getContext('2d'), dpr = devicePixelRatio || 1; if (!trackImg) return;
    x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, cv.width, cv.height); x.drawImage(trackImg, 0, 0); x.scale(dpr, dpr);
    const act = activeCar(), k = Math.max(1, Math.min(2, tf.W / 420));   // bigger dots on the full-size map
    cur.cars.forEach(c => { const st = carState(c, raceT), j = Math.min(R.track.x.length - 1, Math.max(0, Math.round(cur.ld[st.i]))), [px, py] = tf.f(R.track.x[j], R.track.z[j]);
      const cc = carMeta[c.id].color || TK('grey-2');
      if (c === act) { x.strokeStyle = cc; x.lineWidth = 2; x.beginPath(); x.arc(px, py, 7 * k, 0, 7); x.stroke();
        x.fillStyle = (c.hmi.cue[st.i] && !st.fin) || st.dnf ? TK('accent') : cc; x.beginPath(); x.arc(px, py, 4.5 * k, 0, 7); x.fill(); }
      else { x.fillStyle = cc; x.globalAlpha = .9; x.beginPath(); x.arc(px, py, 3.2 * k, 0, 7); x.fill(); x.globalAlpha = 1; }
      if (st.dnf) { x.strokeStyle = TK('accent'); x.lineWidth = 2; x.beginPath(); const d = 5 * k; x.moveTo(px - d, py - d); x.lineTo(px + d, py + d); x.moveTo(px + d, py - d); x.lineTo(px - d, py + d); x.stroke(); } });
  }
  window.addEventListener('minimapresize', () => { if (cur) { drawStatic(); frame(); } });
  function frame() { if (!cur) return; drawTrack(); $('clock').textContent = 'Race time ' + fmt(raceT); $('scrub').value = raceT; }
  function tick(now) {
    if (!playing) return; const dt = Math.min(0.1, (now - last) / 1000); last = now;
    raceT = Math.min(maxT, raceT + dt * +$('speed').value); if (raceT >= maxT) setPlaying(false);
    frame(); requestAnimationFrame(tick);
  }
  function setPlaying(p) { playing = p && visible; $('play').textContent = playing ? '❚❚ Pause' : '▶ Play'; if (playing) { last = performance.now(); requestAnimationFrame(tick); } }
  function setRT(on) {
    rtMode = on; $('rt').classList.toggle('on', on);
    if (on) { savedSpeed = +$('speed').value; $('speed').value = 1; setPlaying(true); } else $('speed').value = savedSpeed;
    $('speedV').textContent = $('speed').value + '×'; $('speed').disabled = on;
  }
  function load() {
    if (loadState !== 'idle') return; loadState = 'loading'; $('v3dLoading').textContent = 'Loading 3D view…';
    import(new URL('view3d.js?v=cam1', document.baseURI).href).then(() => { loadState = 'ready'; renderRes(); })
      .catch(err => { loadState = 'failed'; console.error(err); $('v3dLoading').style.display = 'flex';
        $('v3dLoading').textContent = '3D view failed to load (' + err.message + '). Serve the web folder with python -m http.server.'; });
  }
  function setVisible(v) {
    visible = v; S = v ? cur : null;
    if (v) { load(); drawStatic(); frame(); } else { setPlaying(false); if (rtMode) setRT(false); }
  }
  function init() {
    R.scenarios.forEach((s, i) => $('scenario').add(new Option(`${s.name}`, i)));
    const d = R.scenarios.findIndex(s => s.name.startsWith('ds5')); $('scenario').value = d >= 0 ? d : 0;
    $('play').onclick = () => setPlaying(!playing);
    $('restart').onclick = () => { raceT = 0; frame(); };
    $('speed').oninput = e => $('speedV').textContent = e.target.value + '×';
    $('scrub').oninput = e => { raceT = +e.target.value; frame(); };
    $('scenario').onchange = () => { setRT(false); loadScenario(); };
    $('rt').onclick = () => setRT(!rtMode);
    $('nextLift').onclick = () => { const c = activeCar(); let i = carState(c, raceT).i + 1;
      while (i < cur.n && !(c.hmi.cue[i] && !c.hmi.cue[i - 1] && c.t[i] - 3 > raceT)) i++;
      if (i < cur.n) { raceT = Math.max(0, c.t[i] - 3); frame(); } };
    $('pickActive').addEventListener('change', () => { renderRes(); frame(); });
    loadScenario();
  }
  function pick(id) { $('pickActive').dataset.want = id; $('pickActive').value = id;
    if ($('pickGhost').value === id) $('pickGhost').value = R.cars[0].id === id ? R.cars[R.cars.length - 1].id : R.cars[0].id;
    $('pickActive').dispatchEvent(new Event('change')); }
  return { init, setVisible, pick, scenario: () => cur, state: () => ({ loadState, visible, playing }) };
})();
window.Demo.init();
