// 3D race view: judges' track.csv geometry dressed FS-style, EV1 active car + baseline ghost,
// chase / driver-POV cameras and a steering-wheel HUD. Reads the shared race state from index.html
// (S, raceT, carMeta, carState, idxAt are top-level bindings of the classic script).
import * as THREE from 'three';
import { GLTFLoader } from './vendor/jsm/loaders/GLTFLoader.js';
import { createRenderer, createStyle } from './style/index.js';   // all venue visuals live in web/style/
import { token, tokenColor, tokenNum } from './style/tokens.js';

const R = window.RACE, TK = R.track, N = TK.x.length, LAP = R.lapLength;
const ROAD_W = 4.5, CONE_OFF = 2.9, CAR_SCALE = 1.52, CAR_LIFT = 0.397 * CAR_SCALE;
const host = document.getElementById('view3d');
const $ = id => document.getElementById(id);

// ---------------- renderer / scene ----------------
const renderer = createRenderer();          // post-processing owns AA (SMAA), so no MSAA on the canvas
host.prepend(renderer.domElement);
renderer.domElement.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block;border-radius:8px';

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(62, 1, 0.1, 2000);

// ---------------- track geometry from track.csv ----------------
const cx = TK.x.reduce((a, b) => a + b) / N, cz = TK.z.reduce((a, b) => a + b) / N;
const P = TK.x.map((x, i) => new THREE.Vector3(x - cx, TK.y[i], -(TK.z[i] - cz)));   // world: z flipped so it matches the minimap
// track.csv's first two samples are a GPS-style glitch (0.3 m / 0.4 m apart, swinging 84° / 53° off line,
// after a 2.45 m jump from the last sample). Re-space them evenly on the straight from P[N-1] to P[2] so the
// road edges run flush through the start line. Presentation only; race data is untouched.
for (const k of [0, 1]) P[k] = P[N - 1].clone().lerp(P[2], (k + 1) / 3);
const F = P.map((_, i) => P[(i + 1) % N].clone().sub(P[(i - 1 + N) % N]).normalize());
const Lft = F.map(f => new THREE.Vector3(f.z, 0, -f.x).normalize());                   // left of travel
// track.csv is noisy right at the start line (sub-metre, zig-zagging samples), so the start/finish
// furniture uses one level direction averaged over ~6 m either side instead of the per-sample tangent
const START_F = P[6].clone().sub(P[N - 6]).setY(0).normalize();
const START_L = new THREE.Vector3(START_F.z, 0, -START_F.x);

function pointAt(ld) {                       // fractional metre along the lap
  ld = ((ld % N) + N) % N; const k = Math.floor(ld), u = ld - k;
  return P[k].clone().lerp(P[(k + 1) % N], u);
}
function ribbon(from, to, off0, off1, yLift, colorFn) { // strip between lateral offsets, metres [from,to)
  const pos = [], col = [], idx = []; let n = 0;
  for (let s = from; s <= to; s++) {
    const i = ((s % N) + N) % N, p = P[i], l = Lft[i];
    for (const o of [off0, off1]) { pos.push(p.x + l.x * o, p.y + yLift, p.z + l.z * o); const c = colorFn ? colorFn(s) : [1, 1, 1]; col.push(...c); }
    if (s > from) { const a = n - 2, b = n - 1, c = n, d = n + 1; idx.push(a, b, c, b, d, c); }
    n += 2;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(idx); g.computeVertexNormals(); return g;
}
// braking zones: red painted boards across the road (static, from track.csv)
// HDR red (> 1) so the bloom pass makes braking zones the brightest thing in frame
const brakeCol = tokenColor('brake'); brakeCol.r *= tokenNum('brake-glow');
const brakeMat = new THREE.MeshBasicMaterial({ color: brakeCol, transparent: true, opacity: .85, depthWrite: false, side: THREE.DoubleSide });
brakeMat.userData.grade = 'none';
for (let s = 0; s < N; s++) if (TK.brake[s] && !TK.brake[(s - 1 + N) % N]) {
  let e = s; while (TK.brake[(e + 1) % N] && e - s < 200) e++;
  scene.add(new THREE.Mesh(ribbon(s, e, ROAD_W / 2 - .15, -ROAD_W / 2 + .15, 0.045), brakeMat));
}
// track furniture, ground and venue dressing (all visual only)
await document.fonts.load(`32px ${token('font-display')}`).catch(() => {});   // canvas textures use the pixel font
const style = createStyle({ renderer, scene, camera, host },
  { P, F, Lft, N, TK, ROAD_W, CONE_OFF, START_F, START_L, ribbon, pointAt });

// ---------------- dynamic coast-zone strip: where the ACTIVE car lifts on its current lap ----------------
const coastMat = new THREE.MeshBasicMaterial({ color: tokenColor('lift'), transparent: true, opacity: tokenNum('lift-alpha'), depthWrite: false, side: THREE.DoubleSide });
coastMat.userData.grade = 'none';
let coastGroup = new THREE.Group(); scene.add(coastGroup); let coastKey = '';
function rebuildCoast(car, lap) {
  const key = `${S.name}|${car.id}|${lap}`; if (key === coastKey) return; coastKey = key;
  scene.remove(coastGroup); coastGroup.traverse(o => o.geometry && o.geometry.dispose()); coastGroup = new THREE.Group();
  let s0 = null, prev = null;
  const flush = () => { if (s0 != null && prev - s0 >= 1) coastGroup.add(new THREE.Mesh(ribbon(Math.floor(s0), Math.ceil(prev), .55, -.55, 0.09), coastMat)); s0 = null; };
  for (let i = 0; i < S.n; i++) {
    if (S.lap[i] !== lap) { if (S.lap[i] > lap) break; continue; }
    if (car.hmi.cue[i]) { const ld = S.ld[i]; if (s0 == null) s0 = ld; else if (ld - prev > 6) { flush(); s0 = ld; } prev = ld; } else flush();
  }
  flush(); scene.add(coastGroup);
}

// ---------------- cars ----------------
const placeholder = () => { const g = new THREE.Group(); const m = new THREE.Mesh(new THREE.BoxGeometry(2.9, .8, 1.4), new THREE.MeshStandardMaterial({ color: tokenColor('m-placeholder') })); m.position.y = .4; g.add(m); return g; };
const activeCar = new THREE.Group(), ghostCar = new THREE.Group(); scene.add(activeCar, ghostCar);
activeCar.add(placeholder()); ghostCar.add(placeholder());
// ghost tint: each car's colour from RACE.cars (falls back to the grey ghost token when a car has none)
const ghostMats = []; let ghostTintId = null;
function tintGhost(id) {
  if (id === ghostTintId && ghostMats.length) return; ghostTintId = id;
  const hex = carMeta[id] && carMeta[id].color, c = hex ? new THREE.Color(hex) : tokenColor('ghost'), r = hex ? new THREE.Color(hex).multiplyScalar(.6) : tokenColor('ghost-rim');
  ghostMats.forEach(g => { g.mat.color.copy(c); g.rim.value.copy(r); });
}
function mountModel(group, model, ghost) {
  group.clear(); const inner = model; inner.scale.setScalar(CAR_SCALE); inner.rotation.y = Math.PI / 2; inner.position.y = CAR_LIFT;
  inner.traverse(o => { if (!o.isMesh) return;
    if (ghost) { o.material = o.material.clone(); Object.assign(o.material, { transparent: true, opacity: tokenNum('ghost-alpha'), depthWrite: false });
      o.material.color = tokenColor('ghost'); o.material.emissive = new THREE.Color(0); o.material.userData.grade = 'none';
      // faint fresnel rim: brighter where the surface turns away from the camera
      const rim = { value: tokenColor('ghost-rim') }; ghostMats.push({ mat: o.material, rim });
      o.material.onBeforeCompile = sh => { sh.uniforms.uRim = rim;
        sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nuniform vec3 uRim;')
          .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += uRim * pow(1.0 - abs(dot(normalize(normal), normalize(vViewPosition))), 2.5) * 0.9;'); };
      o.material.customProgramCacheKey = () => 'ghost-fresnel'; o.castShadow = false; o.renderOrder = 2; }
    else { o.castShadow = true; o.material.userData.grade = 'car'; } });
  group.add(inner);
}
const loadEl = $('v3dLoading');
new GLTFLoader().load('assets/ev1.glb', g => {
  mountModel(activeCar, g.scene.clone(true), false); mountModel(ghostCar, g.scene.clone(true), true); ghostTintId = null;
  loadEl.style.display = 'none';
}, ev => { if (ev.total) loadEl.textContent = `Loading EV1 model… ${Math.round(ev.loaded / ev.total * 100)}%`; },
   err => { loadEl.textContent = 'EV1 model failed to load (showing placeholder). Serve the folder with python -m http.server.'; console.error(err); });
// floating label over the ghost
const lblCanvas = document.createElement('canvas'); lblCanvas.width = 512; lblCanvas.height = 128;
const lblTex = new THREE.CanvasTexture(lblCanvas); lblTex.colorSpace = THREE.SRGBColorSpace;
const ghostLabel = new THREE.Sprite(new THREE.SpriteMaterial({ map: lblTex, depthTest: false, transparent: true }));
ghostLabel.scale.set(3.4, 0.85, 1); ghostLabel.renderOrder = 5; scene.add(ghostLabel);
let lastLbl = '';
function setLabel(text, alert, color) {
  const key = text + (alert ? '!' : '') + (color || ''); if (key === lastLbl) return; lastLbl = key; const x = lblCanvas.getContext('2d'); x.clearRect(0, 0, 512, 128);
  x.font = `38px ${token('font-display')}`; const w = Math.min(496, x.measureText(text).width + 56);
  x.fillStyle = token('glass-strong'); x.beginPath(); x.roundRect(256 - w / 2, 30, w, 68, 10); x.fill();
  x.strokeStyle = alert ? token('accent') : (color || token('hairline')); x.lineWidth = color ? 4 : 2; x.stroke();
  x.fillStyle = alert ? token('accent') : token('ink'); x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(text, 256, 66); lblTex.needsUpdate = true;
}
document.fonts.load(`38px ${token('font-display')}`).then(() => { lastLbl = ''; });   // redraw once the pixel font is in
// ---------------- pose from the shared race clock ----------------
function poseOf(car, T) {
  const st = carState(car, T); let ld = S.ld[st.i];
  if (!st.dnf && !st.fin && st.i < S.n - 1) {
    const t0 = car.t[st.i], t1 = car.t[st.i + 1], u = Math.min(1, Math.max(0, (T - t0) / Math.max(1e-3, t1 - t0)));
    let ld1 = S.ld[st.i + 1]; if (ld1 < ld - 300) ld1 += LAP; ld = ld + u * (ld1 - ld);
  }
  const pos = pointAt(ld), fwd = pointAt(ld + 2).sub(pointAt(ld - 2)).normalize();
  return { st, ld, pos, fwd };
}
function placeCar(group, pose) { group.position.copy(pose.pos); group.lookAt(pose.pos.clone().add(pose.fwd)); }

// ---------------- cameras ----------------
let camMode = 'chase'; const camPos = new THREE.Vector3(), camLook = new THREE.Vector3(); let camInit = false;
function setCam(m) { camMode = m; camInit = false; $('camChase').classList.toggle('on', m === 'chase'); $('camPov').classList.toggle('on', m === 'pov');
  $('wheelHud').style.display = m === 'pov' ? 'block' : 'none'; $('legend3d').style.display = m === 'pov' ? 'none' : 'flex'; camera.fov = m === 'pov' ? 78 : 62; camera.updateProjectionMatrix(); }
$('camChase').onclick = () => setCam('chase'); $('camPov').onclick = () => setCam('pov');
window.addEventListener('keydown', e => { if (e.key === 'c' || e.key === 'C') setCam(camMode === 'chase' ? 'pov' : 'chase'); });

// ---------------- map swap: [M], the Map view button or a click puts the minimap full size and the 3D view in the corner ----------------
// The page draws the minimap at the canvas's data-h height; it redraws on the 'minimapresize' event.
const mapCv = $('trackCv');
if (mapCv) {
  const css = document.createElement('style');
  css.textContent = `#trackCv{cursor:zoom-in}
#view3d.mapBig #trackCv{left:0;top:0;right:auto;bottom:auto;width:100%!important;height:100%!important;border:0;border-radius:0;z-index:0;cursor:zoom-out}
#view3d.mapBig>*:not(#trackCv):not(canvas){z-index:2}
#view3d.mapBig>canvas:not(#trackCv){inset:auto 10px 10px auto!important;width:32%!important;height:32%!important;z-index:3;cursor:zoom-in;
  border:1px solid var(--hairline);border-radius:var(--radius)!important;box-shadow:0 6px 24px rgba(0,0,0,.45)}
#view3d.mapBig #wheelHud{display:none!important}`;
  document.head.appendChild(css);
  const btn = document.createElement('button'); btn.id = 'camMap'; btn.textContent = 'Map view';
  const hint = $('camBtns').querySelector('span'); $('camBtns').insertBefore(btn, hint); if (hint) hint.textContent = '[C] [M]';
  let big = false;
  const sync = () => { mapCv.dataset.h = big ? host.clientHeight : mapCv.dataset.h0; window.dispatchEvent(new Event('minimapresize')); };
  const setMapBig = on => {
    if (!mapCv.dataset.h0) mapCv.dataset.h0 = mapCv.dataset.h || mapCv.getAttribute('height');
    big = on; host.classList.toggle('mapBig', on); btn.classList.toggle('on', on); sync();
  };
  btn.onclick = () => setMapBig(!big);
  mapCv.addEventListener('click', () => setMapBig(!big));
  renderer.domElement.addEventListener('click', () => { if (big) setMapBig(false); });
  window.addEventListener('keydown', e => {
    const tag = (document.activeElement && document.activeElement.tagName) || '';
    if ((e.key === 'm' || e.key === 'M') && !e.ctrlKey && !e.metaKey && !e.altKey && !/INPUT|SELECT|TEXTAREA/.test(tag)) setMapBig(!big);
  });
  let lastSz = ''; new ResizeObserver(() => { const sz = host.clientWidth + 'x' + host.clientHeight; if (big && sz !== lastSz) { lastSz = sz; sync(); } }).observe(host);
}

// active / ghost selectors (defaults: last car active, first car ghost)
function fillPickers() {
  const a = $('pickActive'), g = $('pickGhost'); a.innerHTML = g.innerHTML = '';
  R.cars.forEach(c => { a.add(new Option(c.name, c.id)); g.add(new Option(c.name, c.id)); }); g.add(new Option('— none —', ''));
  a.value = R.cars[R.cars.length - 1].id; g.value = R.cars.length > 1 ? R.cars[0].id : '';
  // a car picked before the 3D view loaded (presentation "cars" cards) is kept in data-want
  if (a.dataset.want && carMeta[a.dataset.want]) { a.value = a.dataset.want; if (g.value === a.value) g.value = R.cars[R.cars.length - 1].id; }
}
fillPickers();

// ---------------- HUD ----------------
const DELTA_ALERT_S = 0.5;   // the Δ-vs-ghost readout turns red once the active car is losing more than this
const wheelLeds = [...document.querySelectorAll('#wheelHud .wled')];
function hud(active, aPose, ghost, gPose) {
  const i = aPose.st.i, m = carMeta[active.id];
  const cue = !aPose.st.dnf && !aPose.st.fin && raceT > 0 ? active.hmi.cue[i] : 0, warn = aPose.st.dnf ? 2 : active.hmi.warn[i];
  let gap = '', gapLbl = 'Δ baseline', losing = false;
  if (ghost && gPose) {
    gapLbl = 'Δ ' + carMeta[ghost.id].name;
    if (gPose.st.dnf) gap = 'DNF';
    else { const ga = gPose.st.prog, aa = aPose.st.prog;
      const dt = ga <= aa ? ghost.t[Math.min(i, S.n - 1)] - raceT : -(active.t[Math.min(gPose.st.i, S.n - 1)] - raceT);
      gap = `${dt >= 0 ? '+' : '−'}${Math.abs(dt).toFixed(1)} s`; losing = dt < -DELTA_ALERT_S; }
  }
  $('hudCar').innerHTML = `<span class="dot"${m.color ? ` style="background:${m.color};box-shadow:0 0 8px ${m.color}"` : ''}></span>${m.name}`;
  $('hudLap').textContent = `${S.lap[i]}/${S.laps}`;
  $('hudSpd').textContent = active.spd[i].toFixed(0);
  $('hudSoc').textContent = `${active.soc[i].toFixed(1)}%`;
  $('hudV').textContent = active.v[i].toFixed(0); $('hudV').className = active.v[i] < 392 ? 'alert' : active.v[i] < 402 ? 'warn' : '';
  $('hudSoc').className = active.soc[i] < 2 ? 'alert' : active.soc[i] < 5 ? 'warn' : '';
  $('hudGap').textContent = gap; $('hudGap').className = losing ? 'loss' : ''; $('hudGapLbl').textContent = gapLbl;
  $('hudCue').className = 'cuechip ' + (aPose.st.dnf ? 'dnf' : cue ? 'lift' : 'push');
  $('hudCue').textContent = aPose.st.dnf ? 'DNF' : cue ? 'LIFT & COAST' : 'PUSH';
  // driver-POV steering wheel mirrors the physical HID
  wheelLeds.forEach(e => e.classList.toggle('on', !!cue));
  const lamp = $('wLamp'); lamp.className = 'wlamp w' + warn;
  $('wSpd').textContent = active.spd[i].toFixed(0); $('wLap').textContent = `${S.lap[i]}/${S.laps}`; $('wSoc').textContent = active.soc[i].toFixed(1) + '%';
  $('wMsg').textContent = aPose.st.dnf ? 'BMS CUTOFF' : cue ? 'LIFT' : warn === 2 ? 'BATTERY CRIT' : warn === 1 ? 'BATTERY LOW' : 'PUSH';
  $('wMsg').style.color = token(aPose.st.dnf || warn >= 1 || cue ? 'accent' : 'ink');
}

// ---------------- loop ----------------
const clock = new THREE.Clock();
function resize() { const w = host.clientWidth, h = host.clientHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); }
new ResizeObserver(resize).observe(host); resize();
function loop() {
  requestAnimationFrame(loop);
  if (!S || !S.cars[0].hmi) return;
  const dt = Math.min(.1, clock.getDelta());
  const active = S.cars.find(c => c.id === $('pickActive').value) || S.cars[S.cars.length - 1];
  const ghost = S.cars.find(c => c.id === $('pickGhost').value && c.id !== active.id) || null;
  const aPose = poseOf(active, raceT); placeCar(activeCar, aPose);
  let gPose = null; ghostCar.visible = !!ghost; ghostLabel.visible = !!ghost;
  if (ghost) { gPose = poseOf(ghost, raceT); placeCar(ghostCar, gPose); ghostLabel.position.copy(gPose.pos).add(new THREE.Vector3(0, 2.6, 0)); tintGhost(ghost.id);
    const gm = carMeta[ghost.id], gName = (ghost.id === 'nocue' ? 'Baseline' : gm.name.split(':')[0]).toUpperCase();
    setLabel(gPose.st.dnf ? gName + ' · BMS CUTOFF' : (ghost.id === 'nocue' ? gm.name : gName).toUpperCase(), gPose.st.dnf, gm.color); }
  rebuildCoast(active, S.lap[aPose.st.i]);
  // camera
  const up = new THREE.Vector3(0, 1, 0), f = aPose.fwd;
  let wantPos, wantLook;
  if (camMode === 'chase') { wantPos = aPose.pos.clone().addScaledVector(f, -7.5).addScaledVector(up, 2.9); wantLook = aPose.pos.clone().addScaledVector(f, 5).addScaledVector(up, .9); activeCar.visible = true; }
  else { wantPos = aPose.pos.clone().addScaledVector(f, -.15).addScaledVector(up, 1.05); wantLook = pointAt(aPose.ld + 22).addScaledVector(up, .7); activeCar.visible = false; }
  // Smooth only the camera's offset from the car (its swing through corners), never its travel along the
  // track: the camera stays locked to the car at any speed or playback rate, and a scrub never makes it fly.
  const k = camInit ? 1 - Math.exp(-dt * (camMode === 'chase' ? 5 : 14)) : 1; camInit = true;
  camPos.lerp(wantPos.sub(aPose.pos), k); camLook.lerp(wantLook.sub(aPose.pos), k);
  camera.position.copy(aPose.pos).add(camPos); camera.lookAt(aPose.pos.clone().add(camLook));
  style.update({ camera, focus: aPose.pos, dt, active: aPose, ghost: gPose, camMode, activeCar, ghostCar });
  hud(active, aPose, ghost, gPose);
  style.render();
}
setCam('chase'); loop();
window.V3D = { setCam, renderer, scene, camera, style };   // scene/camera exposed for perf + audit tooling
