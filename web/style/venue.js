// Step 4: venue dressing along the longest straight (stands one side, paddock + pits the other) and forest
// belts around the circuit. Models: Kenney Racing Kit (CC0), Draco-compressed, recoloured through PAL so the
// whole venue reads as one palette. Everything repeated is an InstancedMesh (one draw call per material).
// Trees use a two-level LOD: Kenney trees near the camera, a single-draw low-poly cone far away; the split
// is recomputed only when the camera has moved 25 m.
import * as THREE from 'three';
import { loadKenney, canvasTex } from './assets.js';
import { PAL } from './palette.js';
import { fbm, hash2, smooth } from './layout.js';

const STD = (color, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.7, metalness: 0, ...extra });
// Kenney material name → venue palette
function recolour(part, teamColour) {
  const n = part.name;
  if (part.map && /Palette/.test(n)) return STD(PAL.stand, { map: part.map, roughness: 0.75 });   // stands: palette × concrete tone
  if (n === 'grey') return STD(PAL.steel, { roughness: 0.45, metalness: 0.35 });
  if (n === 'red') return STD(teamColour || PAL.seatRed, { roughness: 0.6 });
  if (n === 'grass') return STD(PAL.leaf[1], { roughness: 0.85 });
  if (n === 'bark') return STD(PAL.trunk, { roughness: 0.9 });
  if (n === 'road') return STD(PAL.asphaltDark, { roughness: 0.9 });
  if (n === 'glass') return STD(PAL.glass, { roughness: 0.08, metalness: 0.2, envMapIntensity: 1.4 });
  if (n === 'net') return STD(PAL.fence, { roughness: 0.6, metalness: 0.4, transparent: true, opacity: 0.55, side: THREE.DoubleSide, depthWrite: false });
  if (n === 'pylon') return STD(PAL.pylon, { roughness: 0.5 });
  if (part.map) return STD(PAL.neutral, { map: part.map });
  return STD(n === '_defaultMat' ? PAL.concrete : part.color, { roughness: 0.75 });
}

export function createVenue(ctx, T, ground, L) {
  const { scene } = ctx, { P, N, Lft, F } = T, { groundY } = ground, { venue, nearest } = L;
  const wrap = s => ((s % N) + N) % N;
  const root = new THREE.Group(); scene.add(root);
  const ready = [];

  // ---- generic instanced placement of a Kenney model
  // items: [{ pos, yaw, scale, team? }]; shadows: cast + receive. 'face' rotates the model's own front onto +z.
  function place(name, items, { face = 0, cast = true, team = false, tint = null } = {}) {
    if (!items.length) return;
    ready.push(loadKenney(name).then(({ parts }) => {
      for (const part of parts) {
        const perInstanceTeam = team && part.name === 'red';
        const mat = recolour(part, perInstanceTeam ? PAL.neutral : null);
        const im = new THREE.InstancedMesh(part.geometry, mat, items.length), M = new THREE.Matrix4(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0);
        items.forEach((it, k) => { q.setFromAxisAngle(up, it.yaw + face); M.compose(it.pos, q, new THREE.Vector3(it.scale, it.scale, it.scale)); im.setMatrixAt(k, M);
          if (perInstanceTeam) im.setColorAt(k, new THREE.Color(it.team));
          else if (tint && part.name === tint.part) im.setColorAt(k, new THREE.Color(tint.colors[k % tint.colors.length])); });
        if (tint && part.name === tint.part && !perInstanceTeam) mat.color.set(PAL.neutral);
        im.castShadow = cast; im.receiveShadow = true; root.add(im);
      }
    }).catch(e => console.warn('venue model failed', name, e)));
  }

  // ---- frame along the venue straight: s = metres along, side = +1 stands / -1 paddock, off = metres from centre
  const VS = venue.side || 1;                                               // stands side relative to travel
  const at = (s, side, off) => { side *= VS; const i = wrap(Math.round(s)), p = P[i], l = Lft[i];
    const x = p.x + l.x * side * off, z = p.z + l.z * side * off; return { i, pos: new THREE.Vector3(x, groundY(x, z), z), toTrack: Math.atan2(-l.x * side, -l.z * side), along: Math.atan2(F[i].x, F[i].z) }; };
  const clear = (pos, r) => nearest(pos.x, pos.z, r + 1).d > r;              // keep everything off the racing surface
  const s0 = venue.start + 12, s1 = venue.start + venue.len - 12;

  // grandstands: three blocks of covered tiered stands (8 m modules), facing the track, team-colour banners on the rail
  const stands = [], banners = [];
  for (let s = s0 + 8; s < s1 - 8; s += 9) { const blk = Math.floor((s - s0) / 40); if (((s - s0) % 40) > 30) continue;
    const a = at(s, 1, 17); if (!clear(a.pos, 12)) continue; stands.push({ pos: a.pos, yaw: a.toTrack, scale: 7 });
    const b = at(s, 1, 12.6); banners.push({ pos: b.pos, yaw: b.toTrack, team: PAL.teams[(blk * 3 + stands.length) % PAL.teams.length] }); }
  place('grandStandCovered', stands, { face: 0 });

  // fence between track and stands, and along the paddock side
  const fences = [];
  for (let s = s0; s < s1; s += 4) for (const [side, off] of [[1, 9], [-1, 9]]) { const a = at(s, side, off); if (clear(a.pos, 7.5)) fences.push({ pos: a.pos, yaw: a.along + Math.PI / 2, scale: 4 }); }
  place('fenceStraight', fences, { face: Math.PI / 2, cast: false });

  // pit lane: team tents (roof in team colours) and garages behind them
  const tents = [], garages = [];
  for (let s = s0 + 4, k = 0; s < s1 - 4; s += 11, k++) {
    const a = at(s, -1, 19); if (clear(a.pos, 15)) tents.push({ pos: a.pos, yaw: a.toTrack, scale: 5, team: PAL.teams[k % PAL.teams.length] });
    const g = at(s, -1, 33); if (k % 2 === 0 && clear(g.pos, 26)) garages.push({ pos: g.pos, yaw: g.toTrack, scale: 7 }); }
  place('tentLong', tents, { team: true });
  place('pitsGarage', garages, { team: false });

  // light towers and flag / banner towers
  const lights = [], flags = [], towersR = [], towersG = [];
  for (let s = s0; s < s1; s += 32) { const a = at(s, -1, 11.5); if (clear(a.pos, 9)) lights.push({ pos: a.pos, yaw: a.toTrack, scale: 12 }); }
  for (let s = s0 + 16, k = 0; s < s1; s += 32, k++) { const a = at(s, 1, 10.5); if (!clear(a.pos, 9)) continue; (k % 2 ? towersR : towersG).push({ pos: a.pos, yaw: a.toTrack, scale: 5 }); }
  place('lightPostLarge', lights); place('bannerTowerRed', towersR); place('bannerTowerGreen', towersG);
  { const a = at(0, 1, 8.5); if (clear(a.pos, 7)) flags.push({ pos: a.pos, yaw: a.toTrack, scale: 4 }); place('flagCheckers', flags); }

  // stand-rail banners: canvas cloth in team colours (one instanced draw)
  if (banners.length) {
    const bTex = canvasTex(512, 64, (x, w, h) => { x.fillStyle = PAL.neutral; x.fillRect(0, 0, w, h); x.fillStyle = PAL.bg;
      x.font = `36px ${PAL.fontDisplay}`; x.textAlign = 'center'; x.fillText('FORMULA STUDENT · ENDURANCE', w / 2, 46); });
    const bm = new THREE.InstancedMesh(new THREE.PlaneGeometry(7.2, 0.9), STD(PAL.neutral, { map: bTex, side: THREE.DoubleSide, roughness: 0.8 }), banners.length);
    const M = new THREE.Matrix4(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0);
    banners.forEach((b, k) => { q.setFromAxisAngle(up, b.yaw); M.compose(b.pos.clone().add(new THREE.Vector3(0, 1.1, 0)), q, new THREE.Vector3(1, 1, 1)); bm.setMatrixAt(k, M); bm.setColorAt(k, new THREE.Color(b.team)); });
    bm.castShadow = true; root.add(bm);
  }

  // timing tower (procedural): dark column, emissive LED board, beside the start/finish line
  { const a = at(0, 1, 13); if (clear(a.pos, 10)) {
    const g = new THREE.Group(), body = STD(PAL.towerBody, { roughness: 0.5, metalness: 0.3 });
    const col = new THREE.Mesh(new THREE.BoxGeometry(2.4, 11, 1.4), body); col.position.y = 5.5; col.castShadow = true; g.add(col);
    const cap = new THREE.Mesh(new THREE.BoxGeometry(2.8, 0.5, 1.8), STD(PAL.teams[0])); cap.position.y = 11.2; g.add(cap);
    const led = canvasTex(256, 768, (x, w, h) => { x.fillStyle = PAL.bg; x.fillRect(0, 0, w, h);
      x.fillStyle = PAL.ink; x.font = `30px ${PAL.fontDisplay}`; x.fillText('ENDURANCE', 22, 52);
      x.fillStyle = PAL.hairline; x.fillRect(16, 70, w - 32, 2);
      for (let r = 0; r < 14; r++) { x.fillStyle = r < 3 ? PAL.ink : PAL.mut; x.font = `28px ${PAL.fontDisplay}`;
        x.fillText(String(r + 1).padStart(2, ' '), 18, 118 + r * 46); x.fillStyle = PAL.teams[r % PAL.teams.length]; x.fillRect(74, 96 + r * 46, 8, 26);
        x.fillStyle = r < 3 ? PAL.ink : PAL.mut; x.fillText(String(10 + ((r * 37) % 89)), 98, 118 + r * 46); } });
    const panelMat = new THREE.MeshStandardMaterial({ color: PAL.bg, emissive: PAL.neutral, emissiveMap: led, emissiveIntensity: 0.85, roughness: 0.3 })   // below the bloom threshold: only red glows;
    const panel = new THREE.Mesh(new THREE.PlaneGeometry(2.0, 6.0), panelMat); panel.position.set(0, 6.6, 0.71); g.add(panel);
    g.position.copy(a.pos); g.rotation.y = a.toTrack; root.add(g);
  } }

  // ---- forest belts with LOD
  const trees = [];
  { const b = L.bounds, R = 420;
    for (let k = 0; k < 9000 && trees.length < 2600; k++) {
      const x = b.cx + (hash2(k, 1.7) * 2 - 1) * ((b.maxX - b.minX) / 2 + R), z = b.cz + (hash2(k, 9.3) * 2 - 1) * ((b.maxZ - b.minZ) / 2 + R);
      const d = nearest(x, z, 64).d; if (d < 58) continue;                          // stay off the paddock / grass verge
      if (venue.len && nearest(x, z, 64, venue.inVenue).d < 64) continue;
      const belt = fbm(x / 110, z / 110, 3); if (belt < 0.5 - 0.12 * smooth(150, 450, d === Infinity ? 999 : d)) continue;
      trees.push({ pos: new THREE.Vector3(x, groundY(x, z) - 0.1, z), yaw: hash2(k, 3.1) * 6.28, scale: 6 + hash2(k, 5.5) * 4.5, big: hash2(k, 7.7) > 0.35, tint: hash2(k, 2.2) });
    } }
  // far LOD: one merged low-poly tree (cone crown + trunk) with vertex colours, one draw call
  const lowGeo = (() => { const crown = new THREE.ConeGeometry(0.42, 1.15, 6); crown.translate(0, 0.95, 0);
    const trunk = new THREE.CylinderGeometry(0.05, 0.07, 0.45, 5); trunk.translate(0, 0.22, 0);
    const paint = (g, c) => { const col = new THREE.Color(c), arr = new Float32Array(g.attributes.position.count * 3); for (let i = 0; i < arr.length; i += 3) col.toArray(arr, i); g.setAttribute('color', new THREE.BufferAttribute(arr, 3)); g.deleteAttribute('uv'); return g.index ? g.toNonIndexed() : g; };
    const a = paint(crown, PAL.neutral), t = paint(trunk, PAL.trunk), g = new THREE.BufferGeometry();
    for (const n of ['position', 'normal', 'color']) { const arr = new Float32Array(a.attributes[n].array.length + t.attributes[n].array.length); arr.set(a.attributes[n].array); arr.set(t.attributes[n].array, a.attributes[n].array.length); g.setAttribute(n, new THREE.BufferAttribute(arr, 3)); }
    return g; })();
  const lowMesh = new THREE.InstancedMesh(lowGeo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9, flatShading: true }), trees.length);
  lowMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage); root.add(lowMesh);
  const leafCols = trees.map(t => new THREE.Color(PAL.leaf[Math.floor(t.tint * PAL.leaf.length)]));
  trees.forEach((t, k) => lowMesh.setColorAt(k, leafCols[k]));
  const hiMeshes = [];        // [{ im, big, leaf }]
  ready.push(Promise.all([loadKenney('treeLarge'), loadKenney('treeSmall')]).then(([lg, sm]) => {
    for (const [model, big] of [[lg, true], [sm, false]]) for (const part of model.parts) {
      const leaf = part.name === 'grass', mat = recolour(part); if (leaf) mat.color.set(PAL.neutral);
      const im = new THREE.InstancedMesh(part.geometry, mat, trees.length); im.count = 0; im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      if (leaf) { im.setColorAt(0, new THREE.Color()); }
      im.castShadow = true; im.receiveShadow = true; root.add(im); hiMeshes.push({ im, big, leaf });
    }
    lastSplit.set(1e9, 0, 0);
  }));
  const NEAR = 150, lastSplit = new THREE.Vector3(1e9, 0, 0), M = new THREE.Matrix4(), q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0), sv = new THREE.Vector3();
  function splitLOD(cam) {
    let lo = 0; const hiCount = new Map(hiMeshes.map(h => [h, 0]));
    trees.forEach((t, k) => {
      q.setFromAxisAngle(up, t.yaw); sv.setScalar(t.scale); M.compose(t.pos, q, sv);
      const near = hiMeshes.length && t.pos.distanceTo(cam) < NEAR;
      if (!near) { lowMesh.setMatrixAt(lo, M.clone().scale(sv.set(1.05, 1.05, 1.05))); lowMesh.setColorAt(lo, leafCols[k]); lo++; return; }
      for (const h of hiMeshes) if (h.big === t.big) { const n = hiCount.get(h); h.im.setMatrixAt(n, M); if (h.leaf) h.im.setColorAt(n, leafCols[k].clone().multiplyScalar(1.6)); hiCount.set(h, n + 1); }
    });
    lowMesh.count = lo; lowMesh.instanceMatrix.needsUpdate = true; if (lowMesh.instanceColor) lowMesh.instanceColor.needsUpdate = true;
    for (const h of hiMeshes) { h.im.count = hiCount.get(h); h.im.instanceMatrix.needsUpdate = true; if (h.im.instanceColor) h.im.instanceColor.needsUpdate = true; }
    lastSplit.copy(cam);
  }

  return {
    trees, ready: Promise.all(ready), root,
    stats: () => ({ stands: stands.length, fences: fences.length, tents: tents.length, garages: garages.length, lights: lights.length, trees: trees.length, venue: { ...venue, inVenue: undefined } }),
    update({ camera }) { if (camera.position.distanceTo(lastSplit) > 25) splitLOD(camera.position); },
  };
}
