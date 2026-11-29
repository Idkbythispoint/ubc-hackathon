// Shared loaders for the style layer: tiling PBR textures, the HDRI, and Draco-compressed glTF models.
import * as THREE from 'three';
import { GLTFLoader } from '../vendor/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from '../vendor/jsm/loaders/DRACOLoader.js';
import { HDRLoader } from '../vendor/jsm/loaders/HDRLoader.js';
import { PAL } from './palette.js';

const texLoader = new THREE.TextureLoader();
const draco = new DRACOLoader().setDecoderPath('./vendor/jsm/libs/draco/gltf/');
const gltf = new GLTFLoader().setDRACOLoader(draco);
let maxAniso = 8;
export function initAssets(renderer) { maxAniso = renderer.capabilities.getMaxAnisotropy(); }

// tiling texture from web/assets/textures (sRGB only for colour maps)
export function tex(file, { srgb = false, repeat = null } = {}) {
  const t = texLoader.load(`./assets/textures/${file}`);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = maxAniso;
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  if (repeat) t.repeat.set(repeat, repeat);
  return t;
}
// a Poly Haven PBR set: <name>_{diff,nor_gl,rough}_1k.jpg
export function pbrSet(name, repeat = null) {
  return { map: tex(`${name}_diff_1k.jpg`, { srgb: true, repeat }), normalMap: tex(`${name}_nor_gl_1k.jpg`, { repeat }),
    roughnessMap: tex(`${name}_rough_1k.jpg`, { repeat }) };
}

export function loadHDRI(renderer, file, onReady) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  new HDRLoader().load(`./assets/hdri/${file}`, hdr => {
    hdr.mapping = THREE.EquirectangularReflectionMapping;
    onReady(pmrem.fromEquirectangular(hdr).texture); hdr.dispose(); pmrem.dispose();
  });
}

// Kenney models are exported unlit (KHR_materials_unlit) at ~1 unit per tile. Load one, swap its unlit
// materials for lit, shadow-receiving standard ones (same colours), and flatten it into one geometry per
// material so it can be drawn as an InstancedMesh: [{ geometry, material }, ...] in model space.
const modelCache = new Map();
export function loadKenney(name) {
  if (!modelCache.has(name)) modelCache.set(name, gltf.loadAsync(`./assets/models/${name}.glb`).then(g => {
    g.scene.updateMatrixWorld(true);
    const byMat = new Map();
    g.scene.traverse(o => {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      const flat = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry;   // vertex k ↔ index slot k
      const groups = o.geometry.groups.length ? o.geometry.groups : [{ start: 0, count: flat.attributes.position.count, materialIndex: 0 }];
      for (const gr of groups) {
        const m = mats[gr.materialIndex] || mats[0];
        const key = m.name + '|' + (m.map ? m.map.uuid : '');
        const geo = new THREE.BufferGeometry();                  // just this group's triangles
        for (const [an, size] of [['position', 3], ['normal', 3], ['uv', 2]]) { const a = flat.attributes[an]; if (!a) continue;
          geo.setAttribute(an, new THREE.BufferAttribute(new Float32Array(a.array.slice(gr.start * size, (gr.start + gr.count) * size)), size)); }
        geo.applyMatrix4(o.matrixWorld);
        if (!byMat.has(key)) byMat.set(key, { geos: [], color: m.color ? m.color.clone() : new THREE.Color(PAL.concrete), name: m.name, map: m.map || null });
        byMat.get(key).geos.push(geo);
      }
    });
    const parts = [...byMat.values()].map(({ geos, color, name, map }) => ({ name, color, map, geometry: mergeSimple(geos, !!map) }));
    // recentre: x/z centred on the footprint, y = 0 at the base (Kenney pivots sit on tile corners)
    const box = new THREE.Box3(); parts.forEach(p => box.union(p.geometry.boundingBox));
    const c = box.getCenter(new THREE.Vector3());
    parts.forEach(p => { p.geometry.translate(-c.x, -box.min.y, -c.z); p.geometry.computeBoundingBox(); p.geometry.computeBoundingSphere(); });
    return { parts, size: box.getSize(new THREE.Vector3()) };
  }));
  return modelCache.get(name);
}
function mergeSimple(geos, withUv) {         // non-indexed merge of position/normal(/uv)
  const out = new THREE.BufferGeometry();
  for (const [n, size] of [['position', 3], ['normal', 3], ...(withUv ? [['uv', 2]] : [])]) {
    const total = geos.reduce((s, g) => s + (g.attributes[n] ? g.attributes[n].count * size : 0), 0);
    const arr = new Float32Array(total); let off = 0;
    for (const g of geos) { const a = g.attributes[n]; if (!a) continue; arr.set(a.array, off); off += a.array.length; }
    out.setAttribute(n, new THREE.BufferAttribute(arr, size));
  }
  out.computeBoundingSphere(); out.computeBoundingBox(); return out;
}

// canvas → texture helper (labels, banners, patterns)
export function canvasTex(w, h, draw, { srgb = true, repeat = null } = {}) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = maxAniso;
  if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); }
  return t;
}
