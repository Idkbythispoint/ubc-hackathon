// Step 2: the ground.
// One terrain mesh out to ~1.2 km, dense (2 m cells) around the circuit and coarse beyond. Heights:
//   - on and beside the road: exactly the road's height (track.csv keeps its real ~3 m of elevation)
//   - 12–40 m out: eases down to the venue base level
//   - beyond ~60 m: gentle fbm undulation that grows toward the far edges (never near the track)
// Surface: a per-vertex 'surf' weight blends Poly Haven pit-lane asphalt (paddock / run-off, lighter grey than
// the racing surface) into Poly Haven leafy grass with mowing stripes and macro colour patches. Both use
// world-space UVs so tiling is uniform across the irregular grid. Instanced grass blades (grass.js) cover the
// near grass and fade into this texture with distance.
import * as THREE from 'three';
import { pbrSet, tex } from './assets.js';
import { PAL } from './palette.js';
import { fbm, smooth } from './layout.js';
import { createGrass } from './grass.js';

const GROUND_DROP = 0.03;          // ground sits 3 cm under the road surface so the road always draws on top
const RUNOFF = 10, PADDOCK = 46;   // asphalt out to 10 m from the centreline, 46 m along the venue straight

export function createGround(ctx, T, L) {
  const { P, ROAD_W } = T, { nearest, within, venue, bounds, baseY } = L;

  function sample(x, z) {
    const n = nearest(x, z, 64);
    let y;
    if (n.d < ROAD_W / 2 + 1.5) y = P[n.i].y;
    else if (n.d === Infinity) y = baseY;
    else { let sw = 0, sy = 0; for (const [i, d] of within(x, z, n.d + 8)) { const w = Math.exp(-(d - n.d) / 1.5); sw += w; sy += w * P[i].y; } y = sy / sw; }
    const d = n.d;
    y = THREE.MathUtils.lerp(y - GROUND_DROP, baseY, smooth(12, 40, d));
    // edge-only undulation: zero within 60 m of the track, up to ~7 m of rolling hills far out
    const und = smooth(60, 320, d);
    if (und > 0) y += und * (fbm(x / 140, z / 140, 4) - 0.45) * 14;
    // surface: 0 = asphalt, 1 = grass (ragged edge from noise)
    const dv = venue.len > 0 ? nearest(x, z, 64, venue.inVenue).d : Infinity;
    const edgeNoise = (fbm(x / 9, z / 9, 2) - 0.5) * 3;
    const surf = Math.min(smooth(RUNOFF - 1.5, RUNOFF + 1.5, d + edgeNoise), smooth(PADDOCK - 2, PADDOCK + 2, dv + edgeNoise));
    return { y, surf, d };
  }
  const groundY = (x, z) => sample(x, z).y;

  // irregular grid: 2 m cells over the circuit + 120 m margin, then widening steps out to 1.2 km
  const axis = (lo, hi) => { const a = []; for (let v = lo - 1200; v < lo - 120; v += Math.max(8, (lo - 120 - v) / 6)) a.push(v);
    for (let v = lo - 120; v <= hi + 120; v += 2) a.push(v);
    for (let v = hi + 120 + 8; v <= hi + 1200; v += Math.max(8, (v - hi - 120) / 6)) a.push(v); return a; };
  const ax = axis(bounds.minX, bounds.maxX), az = axis(bounds.minZ, bounds.maxZ), nx = ax.length, nz = az.length;
  const pos = new Float32Array(nx * nz * 3), surf = new Float32Array(nx * nz);
  // height + grass mask texture for the grass blades, aligned with the dense 2 m region
  const hm = { x0: bounds.minX - 120, z0: bounds.minZ - 120, step: 2, w: 0, h: 0, data: null };
  const denseX = ax.map((v, i) => v >= hm.x0 - 1e-6 && v <= bounds.maxX + 120 + 1e-6 ? i : -1).filter(i => i >= 0);
  const denseZ = az.map((v, i) => v >= hm.z0 - 1e-6 && v <= bounds.maxZ + 120 + 1e-6 ? i : -1).filter(i => i >= 0);
  hm.w = denseX.length; hm.h = denseZ.length; hm.data = new Float32Array(hm.w * hm.h * 2);
  for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
    const s = sample(ax[i], az[j]), k = j * nx + i;
    pos[k * 3] = ax[i]; pos[k * 3 + 1] = s.y; pos[k * 3 + 2] = az[j]; surf[k] = s.surf;
    const hi = i - denseX[0], hj = j - denseZ[0];
    if (hi >= 0 && hi < hm.w && hj >= 0 && hj < hm.h) { hm.data[(hj * hm.w + hi) * 2] = s.y; hm.data[(hj * hm.w + hi) * 2 + 1] = s.surf; }
  }
  const idx = [];
  for (let j = 0; j < nz - 1; j++) for (let i = 0; i < nx - 1; i++) { const a = j * nx + i, b = a + 1, c = a + nx, d = c + 1; idx.push(a, c, b, b, c, d); }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('surf', new THREE.BufferAttribute(surf, 1));
  geo.setIndex(idx); geo.computeVertexNormals(); geo.computeBoundingSphere();

  const asph = pbrSet('asphalt_pit_lane'), grass = pbrSet('leafy_grass');
  const mat = new THREE.MeshStandardMaterial({ color: PAL.neutral, roughness: 1, metalness: 0 });
  const uniforms = {
    asphMap: { value: asph.map }, asphRough: { value: asph.roughnessMap }, asphNorm: { value: asph.normalMap },
    grassMap: { value: grass.map }, grassRough: { value: grass.roughnessMap }, grassNorm: { value: grass.normalMap },
    paddockTint: { value: new THREE.Color(PAL.paddockTint) }, grassTint: { value: new THREE.Color(PAL.grass) },
    grassDry: { value: new THREE.Color(PAL.grassDry) },
  };
  mat.onBeforeCompile = sh => {
    Object.assign(sh.uniforms, uniforms);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float surf;\nvarying float vSurf;\nvarying vec3 vWPos;\nvarying vec3 vWNormal;')
      .replace('#include <fog_vertex>', '#include <fog_vertex>\nvSurf = surf;\nvWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;\nvWNormal = normalize(mat3(modelMatrix) * objectNormal);');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
uniform sampler2D asphMap, asphRough, asphNorm, grassMap, grassRough, grassNorm;
uniform vec3 paddockTint, grassTint, grassDry;
varying float vSurf; varying vec3 vWPos; varying vec3 vWNormal;
float gHash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float gNoise(vec2 p){ vec2 i = floor(p), f = fract(p); vec2 u = f*f*(3.0-2.0*f);
  return mix(mix(gHash(i), gHash(i+vec2(1,0)), u.x), mix(gHash(i+vec2(0,1)), gHash(i+vec2(1,1)), u.x), u.y); }
float gSurf; vec2 aUv, gUv;`)
      .replace('#include <map_fragment>', `
aUv = vWPos.xz / 5.0; gUv = vWPos.xz / 3.0;
float macro = gNoise(vWPos.xz / 38.0) * 0.6 + gNoise(vWPos.xz / 9.0) * 0.4;
gSurf = smoothstep(0.35, 0.65, vSurf + (gNoise(vWPos.xz * 0.9) - 0.5) * 0.25);
// paddock: the pit-lane asphalt, lifted to a visibly lighter, slightly warm grey than the racing surface
vec3 aTex = texture2D(asphMap, aUv).rgb;
float aLum = dot(aTex, vec3(0.333));
vec3 aCol = paddockTint * 0.34 * (0.55 + 0.9 * aLum / 0.22) * (0.9 + 0.2 * gNoise(vWPos.xz / 14.0));   // ~0.3 albedo vs ~0.1 on the racing line
// grass: texture detail, two-tone mowing stripes along x, dry/lush macro patches, darker far away (less sky glare)
vec3 gTex = texture2D(grassMap, gUv).rgb;
float stripes = 0.5 + 0.5 * sign(sin(vWPos.x / 4.5 + 0.6 * sin(vWPos.z / 60.0)));
vec3 gBase = mix(grassTint, grassDry, smoothstep(0.45, 0.8, macro) * 0.55);
vec3 gCol = gBase * (0.55 + 0.9 * dot(gTex, vec3(0.33))) * (0.9 + 0.12 * stripes);
diffuseColor.rgb *= mix(aCol, gCol, gSurf);`)
      .replace('#include <roughnessmap_fragment>', `
float roughnessFactor = mix(texture2D(asphRough, aUv).g * 0.95, 0.92 + 0.08 * texture2D(grassRough, gUv).g, gSurf);`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
{ vec3 ta = texture2D(asphNorm, aUv).xyz * 2.0 - 1.0, tg = texture2D(grassNorm, gUv).xyz * 2.0 - 1.0;
  vec3 t = mix(ta * vec3(0.9, 0.9, 1.0), tg * vec3(0.6, 0.6, 1.0), gSurf);
  vec3 nW = normalize(vWNormal + vec3(t.x, 0.0, t.y) * 0.9);    // world-space uv: tangent +u = +x, bitangent +v = +z
  normal = normalize((viewMatrix * vec4(nW, 0.0)).xyz); }`);
  };
  mat.customProgramCacheKey = () => 'venue-ground-v1';
  const mesh = new THREE.Mesh(geo, mat); mesh.receiveShadow = true; ctx.scene.add(mesh);

  const grassBlades = createGrass(ctx, hm);
  return { groundY, sample, baseY, bounds, heightmap: hm, mesh, grass: grassBlades,
    update(f) { grassBlades.update(f); } };
}
