// Shared venue layout so the ground, grass and venue dressing agree on where things are.
// - nearest(): spatial-hash lookup of the closest track samples (used per terrain vertex, so it must be fast)
// - venue: the longest straight (corner radius > 150 m) hosts the paddock, stands, pits and timing tower
import * as THREE from 'three';

export function createLayout(T) {
  const { P, N, TK } = T;
  const CELL = 8, hash = new Map(), key = (i, j) => i * 100003 + j;
  P.forEach((p, i) => { const k = key(Math.floor(p.x / CELL), Math.floor(p.z / CELL)); if (!hash.has(k)) hash.set(k, []); hash.get(k).push(i); });

  // closest track sample within maxR metres: { d, i } (d = Infinity if none)
  function nearest(x, z, maxR = 64, filter = null) {
    const ci = Math.floor(x / CELL), cj = Math.floor(z / CELL), R = Math.ceil(maxR / CELL);
    let best = Infinity, bi = -1;
    for (let r = 0; r <= R; r++) {                                  // expanding rings; stop once a ring can't beat best
      if (bi >= 0 && (r - 1) * CELL > best) break;
      for (let di = -r; di <= r; di++) for (let dj = -r; dj <= r; dj++) {
        if (Math.max(Math.abs(di), Math.abs(dj)) !== r) continue;
        const list = hash.get(key(ci + di, cj + dj)); if (!list) continue;
        for (const i of list) { if (filter && !filter(i)) continue; const dx = P[i].x - x, dz = P[i].z - z, d = dx * dx + dz * dz; if (d < best * best || bi < 0) { const s = Math.sqrt(d); if (s < best) { best = s; bi = i; } } }
      }
    }
    return { d: best <= maxR ? best : Infinity, i: best <= maxR ? bi : -1 };
  }
  // all samples within r of (x,z) — for smooth height blending between nearby track sections
  function within(x, z, r) {
    const out = [], ci = Math.floor(x / CELL), cj = Math.floor(z / CELL), R = Math.ceil(r / CELL);
    for (let di = -R; di <= R; di++) for (let dj = -R; dj <= R; dj++) { const list = hash.get(key(ci + di, cj + dj)); if (!list) continue;
      for (const i of list) { const dx = P[i].x - x, dz = P[i].z - z, d = Math.hypot(dx, dz); if (d <= r) out.push([i, d]); } }
    return out;
  }

  // venue stretch: this circuit is twisty (its longest straight is ~38 m), so pick the 140 m stretch with the
  // most free room for stands on one side and pits on the other, scored by clearance from every other part of
  // the lap. side = +1 means stands on the left of travel.
  const { Lft } = T, LEN = 140, wrapI = i => ((i % N) + N) % N;
  const freeAt = (i, side, off, r) => { const p = P[wrapI(i)], l = Lft[wrapI(i)]; return nearest(p.x + l.x * side * off, p.z + l.z * side * off, r + 1).d > r; };
  let bestS = 0, bestSide = 1, bestScore = -1;
  for (let c = 0; c < N; c += 10) for (const side of [1, -1]) {
    let score = 0; for (let s = c; s < c + LEN; s += 7) score += freeAt(s, side, 17, 12) + freeAt(s, -side, 19, 14) + 0.5 * freeAt(s, -side, 33, 24);
    if (score > bestScore) { bestScore = score; bestS = c; bestSide = side; }
  }
  const bestLen = LEN, inVenue = i => wrapI(i - bestS) <= bestLen;

  const xs = P.map(p => p.x), zs = P.map(p => p.z);
  const bounds = { minX: Math.min(...xs), maxX: Math.max(...xs), minZ: Math.min(...zs), maxZ: Math.max(...zs) };
  bounds.cx = (bounds.minX + bounds.maxX) / 2; bounds.cz = (bounds.minZ + bounds.maxZ) / 2;
  return { nearest, within, venue: { start: bestS, len: bestLen, side: bestSide, inVenue }, bounds, baseY: Math.min(...TK.y) - 0.2 };
}

// cheap deterministic value noise (for terrain undulation, grass patchiness and scatter)
export function hash2(x, z) { const s = Math.sin(x * 127.1 + z * 311.7) * 43758.5453; return s - Math.floor(s); }
export function vnoise(x, z) {
  const xi = Math.floor(x), zi = Math.floor(z), xf = x - xi, zf = z - zi, u = xf * xf * (3 - 2 * xf), v = zf * zf * (3 - 2 * zf);
  const a = hash2(xi, zi), b = hash2(xi + 1, zi), c = hash2(xi, zi + 1), d = hash2(xi + 1, zi + 1);
  return THREE.MathUtils.lerp(THREE.MathUtils.lerp(a, b, u), THREE.MathUtils.lerp(c, d, u), v);
}
export function fbm(x, z, oct = 4) { let s = 0, a = 0.5, f = 1; for (let o = 0; o < oct; o++) { s += a * vnoise(x * f, z * f); a *= 0.5; f *= 2.03; } return s; }
export const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
