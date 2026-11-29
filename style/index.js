// Style layer entry point. view3d.js owns the simulation-facing parts (track geometry, cars, poses,
// cameras, HUD, braking + lift-and-coast overlays). Everything that only changes how the venue LOOKS
// lives under web/style/ and is wired in through this one object:
//   const style = createStyle({ renderer, scene, camera, host }, track);
//   style.update({ camera, focus, dt, cars });  style.render();
import * as THREE from 'three';
import { initAssets } from './assets.js';
import { createEnvironment } from './environment.js';
import { createGround } from './ground.js';
import { createTrackDecor } from './trackDecor.js';
import { createVenue } from './venue.js';
import { createLayout } from './layout.js';
import { createPost } from './post.js';
import { createQualityToggle } from './quality.js';
import { createGrade } from './grade.js';

export function createRenderer() {
  // antialias off + no stencil: the EffectComposer renders to its own buffers and SMAA does the AA
  const renderer = new THREE.WebGLRenderer({ antialias: false, stencil: false, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NoToneMapping;        // AgX tone mapping happens in the post chain
  initAssets(renderer);
  return renderer;
}

export function createStyle(ctx, T) {
  const env = createEnvironment(ctx);
  const layout = createLayout(T);
  const ground = createGround(ctx, T, layout);
  const track = createTrackDecor(ctx, T, ground);
  const venue = createVenue(ctx, T, ground, layout);
  const grade = createGrade(ctx.scene);
  const parts = [env, ground, track, venue, grade];
  const post = createPost(ctx);
  const quality = createQualityToggle(ctx, { env, ground, post });
  let lastDt = 1 / 60;
  return {
    env, ground, layout, venue, post, quality,
    update(f) { lastDt = f.dt; for (const p of parts) p.update(f); },
    render() { post.render(lastDt); },
  };
}
