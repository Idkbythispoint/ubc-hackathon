// Step 3: track details.
// - racing surface: Poly Haven asphalt_track (unchanged), plus a rubbered-in racing line: two dark tyre bands
//   that follow an estimated line (outside → apex → outside) derived from signed curvature
// - worn white edge lines (alpha-mapped speckle wear), striped kerbs with a slight crown
// - rounded FS cones (lathe profile) with a retro-reflective white band, instanced
// - soft blob contact shadows under every cone and under the active and ghost cars
// Braking-zone and lift-and-coast overlays are drawn by view3d.js and are not touched here.
import * as THREE from 'three';
import { mergeGeometries } from '../vendor/jsm/utils/BufferGeometryUtils.js';
import { pbrSet, canvasTex } from './assets.js';
import { PAL } from './palette.js';
import { hash2 } from './layout.js';

export function createTrackDecor({ scene }, T) {
  const { P, N, TK, Lft, F, ROAD_W, CONE_OFF, START_F, START_L, ribbon } = T;
  const wrap = s => ((s % N) + N) % N;

  // strip that follows the centreline with a per-sample lateral offset; u across (0..1), v = metres / vScale
  function band(from, to, offsetAt, halfW, yLift, vScale = 1) {
    const pos = [], uv = [], idx = []; let n = 0;
    for (let s = from; s <= to; s++) { const i = wrap(s), p = P[i], l = Lft[i], o = offsetAt(i);
      for (const [side, u] of [[halfW, 0], [-halfW, 1]]) { pos.push(p.x + l.x * (o + side), p.y + yLift, p.z + l.z * (o + side)); uv.push(u, s / vScale); }
      if (s > from) idx.push(n - 2, n - 1, n, n - 1, n + 1, n); n += 2; }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals(); return g;
  }

  // ---- racing surface
  const roadGeo = ribbon(0, N, ROAD_W / 2, -ROAD_W / 2, 0.02);
  { const uv = []; for (let s = 0; s <= N; s++) uv.push(0, s / ROAD_W, 1, s / ROAD_W); roadGeo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); }
  const road = new THREE.Mesh(roadGeo, new THREE.MeshStandardMaterial({ ...pbrSet('asphalt_track'), roughness: 1, side: THREE.DoubleSide }));
  road.receiveShadow = true; scene.add(road);

  // ---- rubbered-in racing line: signed curvature → apex offset, heavily smoothed
  const raw = new Float32Array(N), line = new Float32Array(N), LIM = ROAD_W / 2 - 0.85;
  for (let i = 0; i < N; i++) { const turn = Math.sign(F[wrap(i + 2)].clone().sub(F[wrap(i - 2)]).dot(Lft[i])) || 0;
    raw[i] = THREE.MathUtils.clamp(turn * 26 / Math.max(TK.radius[i], 8), -LIM, LIM); }
  for (let i = 0; i < N; i++) { let s = 0, w = 0; for (let k = -14; k <= 14; k++) { const g = Math.exp(-(k * k) / 60); s += raw[wrap(i + k)] * g; w += g; } line[i] = s / w; }
  const rubberTex = canvasTex(64, 512, (x, w, h) => {
    const img = x.createImageData(w, h);
    for (let v = 0; v < h; v++) for (let u = 0; u < w; u++) {
      const t = u / (w - 1), tyre = Math.max(Math.exp(-((t - 0.27) ** 2) / 0.006), Math.exp(-((t - 0.73) ** 2) / 0.006));
      const streak = 0.65 + 0.35 * hash2(u * 0.37, Math.floor(v / 3) * 0.11), a = Math.min(1, (0.25 + 0.75 * tyre) * streak * 0.9);
      const k = (v * w + u) * 4; img.data[k] = img.data[k + 1] = img.data[k + 2] = Math.round(a * 255); img.data[k + 3] = 255;
    }
    x.putImageData(img, 0, 0); }, { srgb: false, repeat: [1, 1] });
  const rubber = new THREE.Mesh(band(0, N, i => line[i], 0.95, 0.024, 9), new THREE.MeshStandardMaterial({
    color: PAL.rubber, alphaMap: rubberTex, transparent: true, opacity: 0.42, roughness: 0.6, depthWrite: false,
    polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }));
  rubber.receiveShadow = true; rubber.renderOrder = 1; scene.add(rubber);

  // ---- worn white edge lines
  const wearTex = canvasTex(32, 256, (x, w, h) => { const img = x.createImageData(w, h);
    for (let v = 0; v < h; v++) for (let u = 0; u < w; u++) { const k = (v * w + u) * 4;
      const big = hash2(Math.floor(u / 6), Math.floor(v / 10)), fine = hash2(u, v), a = (big < 0.12 ? 0.35 : 1) * (fine < 0.18 ? 0.45 : 1);
      img.data[k] = img.data[k + 1] = img.data[k + 2] = Math.round(a * 255); img.data[k + 3] = 255; }
    x.putImageData(img, 0, 0); }, { srgb: false, repeat: [1, 1] });
  const lineMat = new THREE.MeshStandardMaterial({ color: PAL.line, alphaMap: wearTex, transparent: true, roughness: 0.55, depthWrite: false,
    polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  for (const side of [1, -1]) { const m = new THREE.Mesh(band(0, N, () => side * (ROAD_W / 2 - 0.15), 0.075, 0.03, 4), lineMat); m.receiveShadow = true; m.renderOrder = 1; scene.add(m); }

  // ---- kerbs: 1 m red/white stripes, crowned profile (3 cm), on tight corners
  const kerbTex = canvasTex(8, 64, (x, w, h) => { for (let k = 0; k < 2; k++) { x.fillStyle = k ? PAL.kerbRed : PAL.kerbWhite; x.fillRect(0, k * h / 2, w, h / 2); } }, { repeat: [1, 1] });
  kerbTex.magFilter = THREE.NearestFilter;
  const kerbMat = new THREE.MeshStandardMaterial({ map: kerbTex, roughness: 0.55, side: THREE.DoubleSide });
  const kerb = (s, e, side) => {          // three lateral vertices: road edge, crown, outer edge
    const pos = [], uv = [], idx = []; let n = 0;
    for (let k = s; k <= e; k++) { const i = wrap(k), p = P[i], l = Lft[i];
      for (const [o, y, u] of [[ROAD_W / 2, 0.021, 0], [ROAD_W / 2 + 0.35, 0.055, 0.5], [ROAD_W / 2 + 0.75, 0.02, 1]]) {
        pos.push(p.x + l.x * side * o, p.y + y, p.z + l.z * side * o); uv.push(u, k / 2); }
      if (k > s) for (const c of [0, 1]) { const a = n - 3 + c, b = a + 1; idx.push(a, b, a + 3, b, b + 3, a + 3); } n += 3; }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals();
    const m = new THREE.Mesh(g, kerbMat); m.receiveShadow = true; scene.add(m); };
  for (let s = 5; s < N - 5; s++) if (TK.radius[s] < 30 && TK.radius[s - 1] >= 30) {
    let e = s; while (e < N - 5 && TK.radius[e + 1] < 30) e++;
    if (e - s >= 4) { kerb(s, e, 1); kerb(s, e, -1); }
  }

  // ---- cones: lathe profile (rounded tip, flared foot) with a separate reflective band group
  const coneGeo = (r, h) => {
    const prof = (a, b, steps = 3) => { const pts = []; for (let k = 0; k <= steps; k++) { const t = a + (b - a) * k / steps, y = t * h;
      const rr = r * (1 - t) * (t < 0.04 ? 1.18 : 1) + 0.012; pts.push(new THREE.Vector2(Math.max(rr, 0.001), y)); } return pts; };
    const tipPts = prof(0.62, 0.97); tipPts.push(new THREE.Vector2(0.018, h * 0.985), new THREE.Vector2(0.001, h));
    const clean = g => { const n = g.index ? g.toNonIndexed() : g; n.deleteAttribute('uv'); return n; };   // position + normal only
    // 10 sides, few rings: ~240 triangles per cone (400 cones are drawn twice: colour + shadow pass)
    const lower = clean(new THREE.LatheGeometry(prof(0, 0.42), 10)), bandG = clean(new THREE.LatheGeometry(prof(0.42, 0.62, 1), 10));
    const tip = clean(new THREE.LatheGeometry(tipPts, 10));
    const foot = new THREE.CylinderGeometry(r * 1.25, r * 1.3, 0.025, 4); foot.rotateY(Math.PI / 4); foot.translate(0, 0.0125, 0);
    // groups: 0 = coloured body, 1 = reflective band, 2 = black rubber foot
    return mergeGeometries([mergeGeometries([lower, tip]), bandG, clean(foot)], true);
  };
  const bandMat = new THREE.MeshStandardMaterial({ color: PAL.coneBand, roughness: 0.25, metalness: 0.15, emissive: PAL.neutral, emissiveIntensity: 0.08 });
  const footMat = new THREE.MeshStandardMaterial({ color: PAL.coneFoot, roughness: 0.9 });
  const blobs = [];
  function coneSet(color, offset, every, start, r, h) {
    const ids = []; for (let s = start; s < N; s += every) ids.push(s);
    const body = new THREE.MeshStandardMaterial({ color, roughness: 0.5 }); body.userData.grade = 'cones';
    const m = new THREE.InstancedMesh(coneGeo(r, h), [body, bandMat, footMat], ids.length);
    const M = new THREE.Matrix4(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0);
    ids.forEach((s, k) => { const p = P[s], l = Lft[s], pos = new THREE.Vector3(p.x + l.x * offset, p.y, p.z + l.z * offset);
      q.setFromAxisAngle(up, hash2(s, offset) * 6.28); M.compose(pos, q, new THREE.Vector3(1, 1, 1)); m.setMatrixAt(k, M); blobs.push([pos, r * 3.2]); });
    m.castShadow = true; m.receiveShadow = true; scene.add(m); return m;
  }
  coneSet(PAL.coneBlue, CONE_OFF, 5, 0, 0.115, 0.325); coneSet(PAL.coneYellow, -CONE_OFF, 5, 2, 0.115, 0.325);
  { const big = new THREE.InstancedMesh(coneGeo(0.16, 0.505), [new THREE.MeshStandardMaterial({ color: PAL.coneOrange, roughness: 0.5 }), bandMat, footMat], 4);
    const M = new THREE.Matrix4(); let k = 0;
    for (const o of [CONE_OFF, -CONE_OFF]) for (const d of [-1, 1]) { const p = P[0], pos = new THREE.Vector3(p.x + START_L.x * o + START_F.x * d, p.y, p.z + START_L.z * o + START_F.z * d);
      M.makeTranslation(pos.x, pos.y, pos.z); big.setMatrixAt(k++, M); blobs.push([pos, 0.55]); }
    big.castShadow = true; scene.add(big); }

  // ---- blob contact shadows
  const blobTex = canvasTex(128, 128, (x, w, h) => { const g = x.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
    g.addColorStop(0, PAL.shadowInk(0.75)); g.addColorStop(0.45, PAL.shadowInk(0.35)); g.addColorStop(1, PAL.shadowInk(0)); x.fillStyle = g; x.fillRect(0, 0, w, h); });
  const blobMat = new THREE.MeshBasicMaterial({ map: blobTex, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3, toneMapped: false });
  const quad = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
  { const im = new THREE.InstancedMesh(quad, blobMat, blobs.length), M = new THREE.Matrix4();
    blobs.forEach(([p, s], k) => { M.compose(new THREE.Vector3(p.x, p.y + 0.035, p.z), new THREE.Quaternion(), new THREE.Vector3(s, 1, s)); im.setMatrixAt(k, M); });
    im.renderOrder = 2; scene.add(im); }
  // cars: soft rounded-rectangle footprint that follows each car (the GLB is replaced on load, so it lives here)
  const carBlobTex = canvasTex(128, 256, (x, w, h) => { x.filter = 'blur(14px)'; x.fillStyle = PAL.shadowInk(0.8);
    x.beginPath(); x.roundRect(26, 26, w - 52, h - 52, 30); x.fill(); });
  const carBlob = (opacity) => { const m = new THREE.Mesh(quad, new THREE.MeshBasicMaterial({ map: carBlobTex, transparent: true, opacity, depthWrite: false,
    polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3, toneMapped: false })); m.scale.set(1.9, 1, 3.6); m.renderOrder = 2; scene.add(m); return m; };
  const activeBlob = carBlob(0.85), ghostBlob = carBlob(0.25);
  const place = (blob, pose) => { blob.visible = !!pose; if (!pose) return;
    blob.position.set(pose.pos.x, pose.pos.y + 0.03, pose.pos.z); blob.rotation.y = Math.atan2(pose.fwd.x, pose.fwd.z); };

  createStartFinish(scene, T);
  return { update({ active, ghost }) { place(activeBlob, active); place(ghostBlob, ghost); } };
}

export function createStartFinish(scene, T) {
  const { P, ROAD_W, START_F, START_L } = T;
  const chk = canvasTex(256, 64, (x, w, h) => { for (let i = 0; i < 16; i++) for (let j = 0; j < 4; j++) { x.fillStyle = (i + j) % 2 ? PAL.bg : PAL.ink; x.fillRect(i * 16, j * 16, 16, 16); } });
  const lg = new THREE.BufferGeometry(), lp = [], y0 = P[0].y + 0.07;
  for (const df of [-0.5, 0.5]) for (const o of [ROAD_W / 2, -ROAD_W / 2])
    lp.push(P[0].x + START_L.x * o + START_F.x * df, y0, P[0].z + START_L.z * o + START_F.z * df);
  lg.setAttribute('position', new THREE.Float32BufferAttribute(lp, 3));
  lg.setAttribute('uv', new THREE.Float32BufferAttribute([0, 0, 1, 0, 0, 1, 1, 1], 2));
  lg.setAttribute('normal', new THREE.Float32BufferAttribute([0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0], 3));
  lg.setIndex([0, 1, 2, 1, 3, 2]);
  const line = new THREE.Mesh(lg, new THREE.MeshStandardMaterial({ map: chk, roughness: 0.6, side: THREE.DoubleSide })); line.receiveShadow = true; scene.add(line);
  const banner = canvasTex(1024, 128, (x, w, h) => { x.fillStyle = PAL.bg; x.fillRect(0, 0, w, h); x.fillStyle = PAL.hairline; x.fillRect(0, h - 4, w, 4);
    x.fillStyle = PAL.ink; x.font = `56px ${PAL.fontDisplay}`; x.textAlign = 'center'; x.fillText('ENDURANCE · START / FINISH', w / 2, 82); });
  const g = new THREE.Group(), post = new THREE.BoxGeometry(.3, 5, .3), pm = new THREE.MeshStandardMaterial({ color: PAL.gantry, roughness: 0.4, metalness: 0.6 });
  const span = ROAD_W + 6.5;
  for (const sx of [-span / 2, span / 2]) { const m = new THREE.Mesh(post, pm); m.position.set(sx, 2.5, 0); m.castShadow = true; g.add(m); }
  const bm = new THREE.MeshStandardMaterial({ map: banner, roughness: 0.7 });
  const b = new THREE.Mesh(new THREE.BoxGeometry(span, 1.2, .25), [pm, pm, pm, pm, bm, bm]);
  b.position.y = 4.6; b.castShadow = true; g.add(b);
  g.position.copy(P[0]); g.lookAt(P[0].x + START_F.x, P[0].y, P[0].z + START_F.z); scene.add(g);
}
