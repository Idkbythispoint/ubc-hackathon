// Step 6: Low / High quality toggle (folio-2025 keeps a similar quality level for weaker GPUs).
//   High: grass blades, N8AO, sun shadows, device pixel ratio up to 2
//   Low : no grass blades, no AO, no shadows, pixel ratio 1
// The choice is a per-viewer convenience, remembered in localStorage when available.
const KEY = 'v3d.quality';

export function createQualityToggle({ renderer, scene }, { env, ground, post }) {
  const apply = level => {
    const high = level === 'high';
    ground.grass.setEnabled(high);
    post.setAO(high);
    const hadShadows = renderer.shadowMap.enabled;
    env.setShadows(high);
    if (hadShadows !== high) scene.traverse(o => { const m = o.material; if (!m) return; (Array.isArray(m) ? m : [m]).forEach(x => { x.needsUpdate = true; }); });
    renderer.setPixelRatio(high ? Math.min(devicePixelRatio || 1, 2) : 1);
    try { localStorage.setItem(KEY, level); } catch {}
    state.level = level;
  };
  const state = { level: 'high', apply };
  let saved = 'high'; try { saved = localStorage.getItem(KEY) || 'high'; } catch {}

  // small select next to the Active / Ghost pickers in the 3D card header (the camera buttons are untouched)
  const ghostPick = document.getElementById('pickGhost');
  if (ghostPick && ghostPick.closest('.row')) {
    const label = document.createElement('label'); label.className = 'ctl'; label.textContent = 'Quality ';
    const sel = document.createElement('select'); sel.id = 'pickQuality';
    sel.add(new Option('High', 'high')); sel.add(new Option('Low', 'low'));
    sel.value = saved; sel.onchange = () => apply(sel.value);
    label.appendChild(sel); ghostPick.closest('.row').appendChild(label);
  }
  apply(saved);
  return state;
}
