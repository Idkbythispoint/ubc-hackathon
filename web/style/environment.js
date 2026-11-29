// Sky, sun, HDRI environment and fog (overcast grade from the theme tokens).
// - Visible sky: an overcast gradient dome from the theme tokens (zenith → horizon → fog) with soft light blobs.
// - One sun: soft PCF shadows from a tight ortho box that follows the car, snapped to shadow-map texels so the
//   shadow edges don't shimmer as the box slides (the folio-2025 "optimal area" idea).
// - Image-based light: Poly Haven HDRI (CC0) via PMREM for ambient + reflections.
// - Fog: heavy distance fog (tokens --fog / --fog-near / --fog-far) so the horizon melts into dark blue-grey.
import * as THREE from 'three';
import { tokenColor, tokenNum } from './tokens.js';
import { loadHDRI } from './assets.js';
import { PAL } from './palette.js';

// late-afternoon sun: 32° up, from the south-west quadrant of the venue
const SUN_ELEV = THREE.MathUtils.degToRad(32), SUN_AZ = THREE.MathUtils.degToRad(215);
export const SUN_DIR = new THREE.Vector3().setFromSphericalCoords(1, Math.PI / 2 - SUN_ELEV, SUN_AZ);

export function createEnvironment({ scene, renderer }) {
  const fogCol = tokenColor('fog');
  scene.background = fogCol.clone();                              // shown only for the first frame
  scene.fog = new THREE.Fog(fogCol, tokenNum('fog-near'), tokenNum('fog-far'));   // heavy: the horizon melts into blue-grey

  // overcast sky dome: zenith → horizon gradient that lands exactly on the fog colour, with a few huge, soft
  // brightness blobs drifting slowly (the reference's out-of-focus light). Follows the camera; drawn at the far plane.
  const skyU = { uZenith: { value: tokenColor('sky-zenith') }, uHorizon: { value: tokenColor('sky-horizon') }, uFog: { value: fogCol }, uTime: { value: 0 } };
  const sky = new THREE.Mesh(new THREE.SphereGeometry(1000, 32, 16), new THREE.ShaderMaterial({
    uniforms: skyU, side: THREE.BackSide, depthWrite: false, fog: false,
    vertexShader: `varying vec3 vDir; void main(){ vDir = normalize(position); vec4 p = projectionMatrix * modelViewMatrix * vec4(position, 1.0); gl_Position = p.xyww; }`,
    fragmentShader: `uniform vec3 uZenith, uHorizon, uFog; uniform float uTime; varying vec3 vDir;
      float blob(vec3 d, vec3 c, float r){ return smoothstep(r, 0.0, distance(d, normalize(c))); }
      void main(){ float h = clamp(vDir.y, 0.0, 1.0);
        vec3 col = mix(uHorizon, uZenith, pow(h, 0.55));
        float t = uTime * 0.01;
        float b = blob(vDir, vec3(cos(t), 0.35, sin(t)), 0.9) * 0.35 + blob(vDir, vec3(-sin(t*0.7), 0.6, cos(t*0.7)), 1.1) * 0.25
                + blob(vDir, vec3(0.3, 0.15, -1.0), 0.7) * 0.2;
        col *= 0.85 + b;
        col = mix(uFog, col, smoothstep(-0.02, 0.18, vDir.y));       // below / at the horizon: exactly the fog
        gl_FragColor = vec4(col, 1.0);
        #include <colorspace_fragment>
      }`,
  }));
  sky.frustumCulled = false; sky.renderOrder = -1; scene.add(sky);
  const U = { time: skyU.uTime };

  loadHDRI(renderer, 'kloofendal_43d_clear_puresky_1k.hdr', env => { scene.environment = env; scene.environmentIntensity = 0.3; });   // reflections only
  const hemi = new THREE.HemisphereLight(PAL.hemiSky, PAL.hemiGround, 1.1); scene.add(hemi);   // overcast: mostly sky light

  const sun = new THREE.DirectionalLight(PAL.sun, 1.6);                    // weak, diffused sun
  sun.castShadow = true;
  const S = sun.shadow, HALF = 16, DIST = 80;                      // ±16 m box: car, ghost and nearby cones
  S.mapSize.set(2048, 2048); S.bias = -0.0004; S.normalBias = 0.03; S.radius = 9; S.blurSamples = 16;   // very soft overcast shadows
  Object.assign(S.camera, { left: -HALF, right: HALF, top: HALF, bottom: -HALF, near: 1, far: DIST * 2 });
  S.camera.updateProjectionMatrix();
  scene.add(sun, sun.target);

  // texel-snapped follow: move the light in its own frame in whole shadow-map texels
  const texel = (2 * HALF) / S.mapSize.x, lightRot = new THREE.Matrix4(), inv = new THREE.Matrix4(), v = new THREE.Vector3();
  lightRot.lookAt(new THREE.Vector3(), SUN_DIR.clone().negate(), new THREE.Vector3(0, 1, 0)); inv.copy(lightRot).invert();
  function follow(focus) {
    v.copy(focus).applyMatrix4(inv); v.x = Math.round(v.x / texel) * texel; v.y = Math.round(v.y / texel) * texel;
    v.applyMatrix4(lightRot);
    sun.target.position.copy(v); sun.position.copy(v).addScaledVector(SUN_DIR, DIST);
  }

  return {
    sky, sun, hemi,
    update({ camera, focus, dt }) { follow(focus); sky.position.copy(camera.position); U.time.value += dt; },
    setShadows(on) { sun.castShadow = on; renderer.shadowMap.enabled = on; },
  };
}
