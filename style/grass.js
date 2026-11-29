// Instanced grass blades near the camera (technique from folio-2025's Grass.js, rewritten for plain WebGL):
// - one merged geometry of single-triangle blades on a jittered grid covering a square around the camera;
//   the grid LOOPS (mod) around the camera in the vertex shader, so the field is always full and never rebuilt
// - each blade reads ground height + grass mask from a float texture baked by ground.js (2 m cells, bilinear)
// - blades turn to face the camera, sway with two scrolling value-noise octaves (wind), are darker at the root,
//   and shrink to nothing toward the edge of the field, where the textured grass ground takes over
import * as THREE from 'three';
import { PAL } from './palette.js';
import { SUN_DIR } from './environment.js';

export function createGrass({ scene }, hm, { half = 42, perSide = 320 } = {}) {
  const count = perSide * perSide, spacing = (2 * half) / perSide;
  const base = new Float32Array(count * 3 * 2), rnd = new Float32Array(count * 3), corner = new Float32Array(count * 3);
  let k = 0;
  for (let i = 0; i < perSide; i++) for (let j = 0; j < perSide; j++) {
    const x = -half + (i + Math.random()) * spacing, z = -half + (j + Math.random()) * spacing, r = Math.random();
    for (let c = 0; c < 3; c++) { base[(k * 3 + c) * 2] = x; base[(k * 3 + c) * 2 + 1] = z; rnd[k * 3 + c] = r; corner[k * 3 + c] = c; }
    k++;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(count * 9), 3));   // unused; positions built in the shader
  geo.setAttribute('aBase', new THREE.BufferAttribute(base, 2));
  geo.setAttribute('aRnd', new THREE.BufferAttribute(rnd, 1));
  geo.setAttribute('aCorner', new THREE.BufferAttribute(corner, 1));
  geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e5);

  const heightTex = new THREE.DataTexture(hm.data, hm.w, hm.h, THREE.RGFormat, THREE.FloatType);
  heightTex.minFilter = heightTex.magFilter = THREE.NearestFilter; heightTex.needsUpdate = true;

  const uniforms = THREE.UniformsUtils.merge([THREE.UniformsLib.fog, {
    uCenter: { value: new THREE.Vector2() }, uHalf: { value: half }, uTime: { value: 0 },
    uHeight: { value: heightTex }, uHmOrigin: { value: new THREE.Vector2(hm.x0, hm.z0) }, uHmStep: { value: hm.step },
    uHmSize: { value: new THREE.Vector2(hm.w, hm.h) }, uCam: { value: new THREE.Vector3() },
    uSun: { value: SUN_DIR.clone() }, uTip: { value: new THREE.Color(PAL.grassTip) }, uRoot: { value: new THREE.Color(PAL.grassBase) },
    uMid: { value: new THREE.Color(PAL.grass) }, uBladeH: { value: 0.2 }, uBladeW: { value: 0.035 }, uWind: { value: 0.18 },
  }]);
  uniforms.uHeight.value = heightTex;
  const mat = new THREE.ShaderMaterial({
    uniforms, fog: true, side: THREE.DoubleSide,
    vertexShader: /* glsl */`
      attribute vec2 aBase; attribute float aRnd; attribute float aCorner;
      uniform vec2 uCenter, uHmOrigin, uHmSize; uniform float uHalf, uTime, uHmStep, uBladeH, uBladeW, uWind;
      uniform sampler2D uHeight; uniform vec3 uCam;
      varying float vTip; varying float vShade; varying float vRnd;
      #include <fog_pars_vertex>
      float h1(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      float n2(vec2 p){ vec2 i = floor(p), f = fract(p); vec2 u = f*f*(3.0-2.0*f);
        return mix(mix(h1(i), h1(i+vec2(1,0)), u.x), mix(h1(i+vec2(0,1)), h1(i+vec2(1,1)), u.x), u.y); }
      vec2 hmAt(vec2 xz) {                       // manual bilinear on the float RG texture (height, grass mask)
        vec2 g = (xz - uHmOrigin) / uHmStep; vec2 i = floor(g), f = g - i;
        ivec2 a = ivec2(clamp(i, vec2(0.0), uHmSize - 2.0));
        vec2 v00 = texelFetch(uHeight, a, 0).rg, v10 = texelFetch(uHeight, a + ivec2(1,0), 0).rg;
        vec2 v01 = texelFetch(uHeight, a + ivec2(0,1), 0).rg, v11 = texelFetch(uHeight, a + ivec2(1,1), 0).rg;
        vec2 inside = step(vec2(0.0), g) * step(g, uHmSize - 1.0);
        return mix(mix(v00, v10, f.x), mix(v01, v11, f.x), f.y) * vec2(1.0, inside.x * inside.y);
      }
      void main() {
        // loop the field around the camera
        vec2 rel = mod(aBase - uCenter + uHalf, 2.0 * uHalf) - uHalf;
        vec2 xz = uCenter + rel;
        vec2 hs = hmAt(xz);
        float dist = length(xz - uCam.xz);
        float fade = smoothstep(uHalf * 0.95, uHalf * 0.45, dist);
        float clump = 0.65 + 0.7 * n2(xz * 0.07);
        float h = uBladeH * (0.55 + 0.9 * aRnd) * clump * smoothstep(0.55, 0.9, hs.y) * fade;
        // blade triangle: corner 0 = tip, 1/2 = root left/right; faces the camera
        vec2 toCam = normalize(uCam.xz - xz + 1e-4); vec2 side = vec2(toCam.y, -toCam.x);
        float c = aCorner; float tip = step(c, 0.5);
        vec3 p = vec3(xz.x, hs.x, xz.y);
        p.xz += side * (c < 1.5 ? (c < 0.5 ? 0.0 : 1.0) : -1.0) * uBladeW * (0.6 + aRnd) * step(0.001, h);
        p.y += tip * h;
        // wind: two scrolling noise octaves, bending only the tip
        vec2 wdir = normalize(vec2(0.8, 0.6));
        float w = (n2(xz * 0.18 + wdir * uTime * 0.9) - 0.5) + 0.5 * (n2(xz * 0.6 + wdir * uTime * 2.1) - 0.5);
        p.xz += tip * wdir * w * uWind * (h / uBladeH) * 2.0;
        p.y -= tip * abs(w) * 0.05;
        vTip = tip; vRnd = aRnd; vShade = clump;
        vec4 mvPosition = viewMatrix * vec4(p, 1.0);
        gl_Position = projectionMatrix * mvPosition;
        #include <fog_vertex>
      }`,
    fragmentShader: /* glsl */`
      uniform vec3 uTip, uRoot, uMid, uSun; varying float vTip; varying float vShade; varying float vRnd;
      #include <common>
      #include <fog_pars_fragment>
      void main() {
        vec3 col = mix(uRoot, mix(uMid, uTip, 0.35 + 0.3 * vRnd), smoothstep(0.0, 1.0, vTip));
        col *= 0.75 + 0.35 * vShade;
        col *= 0.55 + 0.75 * max(uSun.y, 0.0);                  // simple sun + sky term (blades are tiny)
        gl_FragColor = vec4(col, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
        #include <fog_fragment>
      }`,
  });
  const mesh = new THREE.Mesh(geo, mat); mesh.frustumCulled = false; scene.add(mesh);
  return {
    mesh,
    update({ camera, dt }) { uniforms.uCenter.value.set(camera.position.x, camera.position.z); uniforms.uCam.value.copy(camera.position); uniforms.uTime.value += dt; },
    setEnabled(on) { mesh.visible = on; },
  };
}
