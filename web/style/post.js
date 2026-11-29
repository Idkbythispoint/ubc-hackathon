// Post-processing (pmndrs postprocessing + N8AO), graded to the theme:
//   RenderPass → N8AO (ambient occlusion, metre-scale radius for an FS car / cones) →
//   EffectPass(bloom on the red braking zones only, ACES tone mapping, low-saturation grade, slight vignette) →
//   EffectPass(SMAA, then ~3% film grain on top)
// Bloom threshold is 1.0 in the half-float buffer. Nothing in the overcast scene gets there except the braking strips,
// whose red channel alone is boosted (view3d.js, token --brake-glow): luminance > 1 so they bloom, while green/blue stay
// low so ACES keeps them red instead of shifting them orange. (SelectiveBloomEffect was tried: it left white silhouettes.)
import * as THREE from 'three';
import { EffectComposer, RenderPass, EffectPass, SMAAEffect, SMAAPreset, BloomEffect, VignetteEffect, NoiseEffect, BlendFunction,
  ToneMappingEffect, ToneMappingMode, BrightnessContrastEffect, HueSaturationEffect } from 'postprocessing';
import { tokenNum } from './tokens.js';
import { N8AOPostPass } from 'n8ao';

export function createPost({ renderer, scene, camera }) {
  const composer = new EffectComposer(renderer, { frameBufferType: THREE.HalfFloatType, multisampling: 0 });
  const size = renderer.getDrawingBufferSize(new THREE.Vector2());
  composer.addPass(new RenderPass(scene, camera));

  const ao = new N8AOPostPass(scene, camera, size.x, size.y);
  Object.assign(ao.configuration, {
    aoRadius: 1.4,            // ~ half a car length: wheel wells, cone feet, stand tiers
    distanceFalloff: 0.6,     // keep it local so far terrain doesn't haze over
    intensity: 2.6, aoSamples: 12, denoiseSamples: 6, denoiseRadius: 10,
    halfRes: true,            // quarter the AO cost; depth-aware upsampling keeps edges crisp
    gammaCorrection: false,   // tone mapping + sRGB happen in the effect pass below
  });
  composer.addPass(ao);

  const bloom = new BloomEffect({ mipmapBlur: true, luminanceThreshold: 1.0, luminanceSmoothing: 0.1, intensity: 0.9, radius: 0.6 });
  const tone = new ToneMappingEffect({ mode: ToneMappingMode.ACES_FILMIC });
  // no negative brightness offset: values below 0 turn into NaN (white) in the sRGB step
  const grade = [new BrightnessContrastEffect({ contrast: 0.06 }), new HueSaturationEffect({ saturation: -0.05 })];
  const vignette = new VignetteEffect({ offset: 0.3, darkness: 0.5 });
  composer.addPass(new EffectPass(camera, bloom, tone, ...grade, vignette));
  const smaa = new SMAAEffect({ preset: SMAAPreset.HIGH });
  const grain = new NoiseEffect({ blendFunction: BlendFunction.OVERLAY, premultiply: false });
  grain.blendMode.opacity.value = tokenNum('grain') * 4;   // overlay at 12% ≈ ±3% brightness grain
  composer.addPass(new EffectPass(camera, smaa, grain));

  let lastKey = ''; const v = new THREE.Vector2();
  return {
    composer, ao, bloom,
    render(dt) {
      renderer.getSize(v);                                   // follow view3d's ResizeObserver (and pixel-ratio changes)
      const key = `${v.x}x${v.y}@${renderer.getPixelRatio()}`;
      if (key !== lastKey) { lastKey = key; composer.setSize(v.x, v.y, false); }
      composer.render(dt);
    },
    setAO(on) { ao.enabled = on; },
    renderPlain() { renderer.render(scene, camera); },   // for measuring the cost of the post chain
  };
}
