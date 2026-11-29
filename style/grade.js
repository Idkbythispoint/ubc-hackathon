// Scene colour grade: pull materials toward grey per material (tokens --sat-scene / --sat-cones / --car-sat),
// leaving the meaningful overlays (red braking, white lift-and-coast) and the ghost untouched.
// Implemented as an #ifdef block appended to three's color_fragment chunk, so it runs after map, vertex and
// instance colours for every built-in material; a material opts in through material.defines.GRADE_SAT.
import * as THREE from 'three';
import { tokenNum } from './tokens.js';

THREE.ShaderChunk.color_fragment += `
#ifdef GRADE_SAT
  diffuseColor.rgb = mix(vec3(dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722))), diffuseColor.rgb, float(GRADE_SAT));
#endif`;

// material.userData.grade: 'none' (skip) | 'car' | 'cones' | undefined (= scene)
export function createGrade(scene) {
  const sat = { scene: tokenNum('sat-scene'), cones: tokenNum('sat-cones'), car: tokenNum('car-sat') };
  let frame = 0;
  function apply() {
    scene.traverse(o => {
      if (!o.material) return;
      for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
        if (m.userData.graded || m.isShaderMaterial || m.isSpriteMaterial) continue;
        const kind = m.userData.grade; m.userData.graded = true;
        if (kind === 'none') continue;
        m.defines = { ...(m.defines || {}), GRADE_SAT: (sat[kind] ?? sat.scene).toFixed(3) };
        m.needsUpdate = true;
      }
    });
  }
  apply();
  // models (venue, trees, EV1) stream in asynchronously: sweep twice a second for anything new
  return { update() { if (++frame % 30 === 0) apply(); } };
}
