// Dev helpers for screenshots and the performance pass (not loaded by the page; paste into the console or
// run via the browser tooling). seek(t) jumps the shared race clock with the scrub bar; measure() samples fps
// and draw calls from the live renderer.
window.__dev = {
  async seek(t) {
    const s = document.getElementById('scrub');
    for (let k = 0; k < 4; k++) {                       // the scrub mapping isn't linear in time, so converge
      const now = parseRaceTime(); if (Math.abs(now - t) < 0.3) break;
      const cur = +s.value || 1; s.value = now > 0 ? cur * t / now : t / 1430 * 1000; s.dispatchEvent(new Event('input'));
      await new Promise(r => setTimeout(r, 300));
    }
    document.getElementById('view3d').scrollIntoView({ block: 'center' });
    return parseRaceTime();
  },
  async measure(ms = 4000) {
    const { renderer, scene } = window.V3D; let frames = 0, calls = 0, tris = 0, worst = 0, last = performance.now();
    await new Promise(done => { const t0 = performance.now(); (function tick() {
      const now = performance.now(); worst = Math.max(worst, now - last); last = now; frames++;
      calls = Math.max(calls, renderer.info.render.calls); tris = Math.max(tris, renderer.info.render.triangles);
      if (now - t0 < ms) requestAnimationFrame(tick); else done(); })(); });
    let meshes = 0; scene.traverse(o => { if (o.isMesh || o.isSprite) meshes++; });
    const c = renderer.domElement;
    return { fps: +(frames / (ms / 1000)).toFixed(1), worstFrameMs: +worst.toFixed(1), drawCalls: calls, triangles: tris,
      meshes, programs: renderer.info.programs?.length, canvas: `${c.width}x${c.height}` };
  },
  // GPU-synced cost of one full frame (scene + shadows + post), independent of the 60 Hz vsync cap
  bench(n = 120, { post = true } = {}) {
    const { renderer, scene, camera, style } = window.V3D, gl = renderer.getContext();
    const frame = () => (style && post ? style.render() : renderer.render(scene, camera));
    for (let i = 0; i < 10; i++) frame(); gl.finish();
    const t0 = performance.now(); for (let i = 0; i < n; i++) { frame(); gl.finish(); }
    const ms = (performance.now() - t0) / n;
    // count every pass of one frame (the composer renders several times; info normally resets per render call)
    renderer.info.autoReset = false; renderer.info.reset(); frame(); const calls = renderer.info.render.calls, tris = renderer.info.render.triangles;
    renderer.info.autoReset = true;
    return { msPerFrame: +ms.toFixed(2), maxFps: Math.round(1000 / ms), drawCallsPerFrame: calls, trianglesPerFrame: tris };
  },
  async quality(level) { const s = document.getElementById('pickQuality'); if (!s) return 'n/a'; s.value = level; s.onchange(); await new Promise(r => setTimeout(r, 600)); return level; },
};
function parseRaceTime() {
  const m = document.body.innerText.match(/Race time (\d+):(\d+(?:\.\d+)?)/); return m ? +m[1] * 60 + +m[2] : 0;
}
