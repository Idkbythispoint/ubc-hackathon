// Plain-SVG charts for the presentation (no libraries). Every chart has axis labels and a legend; series with no
// data yet (null) are listed in the legend as "pending" and drawn as nothing, never as zero.
// Value states shared with deck.js: null = pending, {na} = not applicable, {fail} = gate failure (scored 0).
window.PCharts = (() => {
  const NS = 'http://www.w3.org/2000/svg';
  const TK = n => getComputedStyle(document.documentElement).getPropertyValue('--' + n).trim();
  const isNum = v => typeof v === 'number' && isFinite(v);
  const el = (tag, attrs = {}, parent) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };
  const txt = (parent, x, y, s, attrs = {}) => { const t = el('text', { x, y, ...attrs }, parent); t.textContent = s; return t; };
  const nice = (lo, hi, n = 5) => { const span = hi - lo || 1, step0 = span / n, mag = 10 ** Math.floor(Math.log10(step0));
    const step = [1, 2, 2.5, 5, 10].map(m => m * mag).find(s => span / s <= n) || mag * 10;
    const out = []; for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10)); return out; };
  const registry = new Map();
  let rt = 0; window.addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(() => registry.forEach((fn, node) => node.isConnected && fn()), 150); });

  function frame(host) {
    host.innerHTML = ''; const W = Math.max(260, host.clientWidth), H = Math.max(170, host.clientHeight);
    const svg = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img' }, host);
    const tip = document.createElement('div'); tip.className = 'tip'; host.appendChild(tip);
    const fs = Math.round(Math.min(18, Math.max(13, W / 40)));
    return { svg, tip, W, H, fs };
  }
  function showTip(host, tip, html, x, y) { tip.innerHTML = html; tip.style.display = 'block';
    const w = tip.offsetWidth, h = tip.offsetHeight, W = host.clientWidth;
    tip.style.left = Math.min(W - w - 4, Math.max(4, x + 14)) + 'px'; tip.style.top = Math.max(4, y - h - 10) + 'px'; }
  function legend(lgEl, items) {     // items: {label, color, dash, pending, note}
    if (!lgEl) return;
    const sw = it => typeof it.dash === 'string' && it.dash   // an exact dash pattern: drawn as a short SVG line
      ? `<svg class="sw" width="26" height="8" aria-hidden="true"><line x1="1" y1="4" x2="25" y2="4" stroke="${it.pending ? TK('grey-3') : it.color}" stroke-width="3" stroke-dasharray="${it.dash}"/></svg>`
      : `<i class="swatch${it.dash ? ' dash' : ''}" style="border-color:${it.pending ? TK('grey-3') : it.color}"></i>`;
    lgEl.innerHTML = items.map(it => `<span>${sw(it)}${it.label}` +
      (it.pending ? ' <span class="pending">pending</span>' : '') + (it.note ? ` <span class="mut">${it.note}</span>` : '') + '</span>').join('');
  }
  function axes(g, { x0, x1, y0, y1, fs }, { xTicks, yTicks, X, Y, fmtX, fmtY, xLabel, yLabel, W, H }) {
    for (const v of yTicks) { el('line', { x1: x0, x2: x1, y1: Y(v), y2: Y(v), class: 'grid' }, g); txt(g, x0 - 8, Y(v) + fs * .35, fmtY(v), { 'text-anchor': 'end', 'font-size': fs * .85 }); }
    if (xTicks) for (const v of xTicks) txt(g, X(v), y0 + fs * 1.3, fmtX(v), { 'text-anchor': 'middle', 'font-size': fs * .85 });
    el('line', { x1: x0, x2: x1, y1: y0, y2: y0, class: 'ax' }, g);
    if (xLabel) txt(g, (x0 + x1) / 2, H - 4, xLabel, { 'text-anchor': 'middle', 'font-size': fs * .85, style: `fill:${TK('mut')}` });
    if (yLabel) { const t = txt(g, 0, 0, yLabel, { 'text-anchor': 'middle', 'font-size': fs * .85, style: `fill:${TK('mut')}`, transform: `translate(${fs * .9},${(y0 + y1) / 2}) rotate(-90)` }); }
  }

  // ---------- line chart ----------
  // opt: { xDomain, yDomain, xTicks?, yTicks?, xLabel, yLabel, fmtX, fmtY, series: [{label, color, dash, width, values: [[x,y]] | null, endLabel?}],
  //        refs: [{y, label, color, dash}], xCats?: ['Perfect',...] (categorical x), legendEl, tipFmt }
  function line(host, opt) {
    const draw = () => {
      const { svg, tip, W, H, fs } = frame(host), lab = Math.max(10, ...opt.series.filter(s => s.values).map(s => (s.endLabel || s.label).length * fs * .55));
      const x0 = fs * (opt.yLabel ? 4.8 : 3.6), x1 = W - Math.min(lab + fs, W * .3), y0 = H - fs * 3, y1 = fs * .8;
      const [xa, xb] = opt.xDomain, [ya, yb] = opt.yDomain;
      const X = x => x0 + (x - xa) / (xb - xa || 1) * (x1 - x0), Y = y => y0 - (y - ya) / (yb - ya || 1) * (y0 - y1);
      const fmtX = opt.fmtX || (v => opt.xCats ? opt.xCats[v] : String(v)), fmtY = opt.fmtY || (v => String(v));
      const xTicks = opt.xTicks || (opt.xCats ? opt.xCats.map((_, i) => i) : nice(xa, xb, 8)), yTicks = opt.yTicks || nice(ya, yb, 5);
      const g = el('g', {}, svg);
      axes(g, { x0, x1, y0, y1, fs }, { xTicks, yTicks, X, Y, fmtX, fmtY, xLabel: opt.xLabel, yLabel: opt.yLabel, W, H });
      for (const r of opt.refs || []) { if (r.y < ya || r.y > yb) continue;
        el('line', { x1: x0, x2: x1, y1: Y(r.y), y2: Y(r.y), stroke: r.color, 'stroke-dasharray': r.dash || '6 5', 'stroke-width': 1.5 }, g);
        txt(g, x0 + 6, Y(r.y) - 5, r.label, { 'font-size': fs * .8, style: `fill:${r.color}` }); }
      const ends = [];
      opt.series.forEach(s => { if (!s.values) return; const pts = s.values.filter(p => isNum(p[1]));
        if (!pts.length) return;
        el('path', { d: pts.map((p, i) => (i ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(Math.max(ya, Math.min(yb, p[1]))).toFixed(1)).join(''), fill: 'none',
          stroke: s.color, 'stroke-width': s.width || 2.5, 'stroke-dasharray': s.dash || '', 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }, g);
        if (pts.length <= 8) pts.forEach(p => el('circle', { cx: X(p[0]), cy: Y(p[1]), r: 5, fill: s.color, stroke: TK('bg'), 'stroke-width': 2 }, g));
        const last = pts[pts.length - 1]; ends.push({ y: Y(Math.max(ya, Math.min(yb, last[1]))), x: X(last[0]), s }); });
      // direct labels at the line ends, nudged apart
      ends.sort((a, b) => a.y - b.y); for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < fs * 1.05) ends[i].y = ends[i - 1].y + fs * 1.05;
      { const bottom = Math.max(Y(ya), Y(yb));   // many series: keep the stacked labels inside the plot (push the stack up from the bottom)
        for (let i = ends.length - 1; i >= 0; i--) ends[i].y = Math.min(ends[i].y, i === ends.length - 1 ? bottom : ends[i + 1].y - fs * 1.05); }
      ends.forEach(e => txt(g, e.x + 8, e.y + fs * .35, e.s.endLabel || e.s.label, { 'font-size': fs * .85, style: `fill:${TK('ink-2')}` }));
      if (!ends.length) txt(g, (x0 + x1) / 2, (y0 + y1) / 2, 'pending: no data in presentation_data.js yet', { 'text-anchor': 'middle', 'font-size': fs, style: `fill:${TK('mut')}` });
      // hover: crosshair at the nearest x
      const cross = el('line', { y1: y1, y2: y0, stroke: TK('ink-2'), 'stroke-width': 1, visibility: 'hidden' }, g);
      const hit = el('rect', { x: x0, y: y1, width: x1 - x0, height: y0 - y1, fill: 'transparent' }, svg);
      const xs = [...new Set(opt.series.flatMap(s => (s.values || []).map(p => p[0])))].sort((a, b) => a - b);
      hit.addEventListener('mousemove', ev => { if (!xs.length) return; const r = svg.getBoundingClientRect(), mx = (ev.clientX - r.left) * W / r.width;
        const xv = xs.reduce((b, v) => Math.abs(X(v) - mx) < Math.abs(X(b) - mx) ? v : b, xs[0]);
        cross.setAttribute('x1', X(xv)); cross.setAttribute('x2', X(xv)); cross.setAttribute('visibility', 'visible');
        const rows = opt.series.map(s => { const p = (s.values || []).find(p => p[0] === xv); return `<div><i class="swatch${s.dash ? ' dash' : ''}" style="border-color:${s.color}"></i>${s.label}: ${p && isNum(p[1]) ? fmtY(p[1], true) : '<span class="mut">pending</span>'}</div>`; });
        showTip(host, tip, `<b>${opt.xName ? opt.xName + ' ' : ''}${fmtX(xv)}</b>${rows.join('')}`, X(xv) * r.width / W, (ev.clientY - r.top)); });
      hit.addEventListener('mouseleave', () => { tip.style.display = 'none'; cross.setAttribute('visibility', 'hidden'); });
      legend(opt.legendEl, [...opt.series.map(s => ({ label: s.label, color: s.color, dash: s.dash, pending: !s.values, note: s.note })),
        ...(opt.refs || []).map(r => ({ label: r.label, color: r.color, dash: true }))]);
    };
    registry.set(host, draw); draw();
  }

  // ---------- grouped bar chart ----------
  // opt: { cats: [{id,label}], groups: [{id,label,color,dash}], value(catId, groupId) -> number | null | {na} | {fail}, yMax, yLabel, xLabel, fmt, legendEl }
  function bars(host, opt) {
    const draw = () => {
      const { svg, tip, W, H, fs } = frame(host);
      const x0 = fs * (opt.yLabel ? 4.4 : 3.6), x1 = W - 8, y0 = H - fs * 3, y1 = fs * 1.4, yMax = opt.yMax;
      const Y = v => y0 - v / yMax * (y0 - y1), fmt = opt.fmt || (v => v.toFixed(2));
      const g = el('g', {}, svg);
      axes(g, { x0, x1, y0, y1, fs }, { yTicks: opt.yTicks || nice(0, yMax, 5), X: null, Y, fmtY: v => String(v), xLabel: opt.xLabel, yLabel: opt.yLabel, W, H });
      const nc = opt.cats.length, ng = opt.groups.length, cw = (x1 - x0) / nc, gap = 2, bw = Math.max(6, Math.min(56, (cw * .8 - gap * (ng - 1)) / ng));
      opt.cats.forEach((c, ci) => {
        const cx = x0 + cw * ci + cw / 2, start = cx - (bw * ng + gap * (ng - 1)) / 2;
        txt(g, cx, y0 + fs * 1.3, c.label, { 'text-anchor': 'middle', 'font-size': fs * .85 });
        opt.groups.forEach((gr, gi) => {
          const v = opt.value(c.id, gr.id), x = start + gi * (bw + gap); let tipHtml;
          if (isNum(v)) {
            const h = Math.max(0, y0 - Y(v)), r = Math.min(4, bw / 2);
            el('path', { d: `M${x} ${y0} V${y0 - h + r} Q${x} ${y0 - h} ${x + r} ${y0 - h} H${x + bw - r} Q${x + bw} ${y0 - h} ${x + bw} ${y0 - h + r} V${y0} Z`,
              fill: gr.dash ? 'none' : gr.color, stroke: gr.color, 'stroke-width': gr.dash ? 2 : 0, 'stroke-dasharray': gr.dash ? '5 3' : '' }, g);
            if (opt.valueLabels !== false) {
              if (bw < fs * 2.6)   // narrow bars: vertical label above the bar so neighbours never overlap
                txt(g, 0, 0, fmt(v), { 'text-anchor': 'start', 'font-size': fs * .72, style: `fill:${TK('ink')}`, 'font-family': TK('font-display'), transform: `translate(${x + bw / 2 + fs * .25},${y0 - h - 5}) rotate(-90)` });
              else txt(g, x + bw / 2, y0 - h - 6, fmt(v), { 'text-anchor': 'middle', 'font-size': Math.min(fs * .8, bw * .42 + 6), style: `fill:${TK('ink')}`, 'font-family': TK('font-display') });
            }
            tipHtml = `${gr.label} · ${c.label}: <b>${fmt(v)}</b>`;
          } else if (v && v.fail) {
            txt(g, x + bw / 2, y0 - 8, '✕', { 'text-anchor': 'middle', 'font-size': fs, style: `fill:${TK('accent')}` });
            txt(g, 0, 0, 'FAIL', { 'font-size': fs * .75, style: `fill:${TK('accent')}`, transform: `translate(${x + bw / 2 + fs * .3},${y0 - fs * 1.8}) rotate(-90)` });
            tipHtml = `${gr.label} · ${c.label}: <b style="color:${TK('accent')}">FAIL</b> (${v.fail}), scored 0`;
          } else if (v && v.na) {
            txt(g, x + bw / 2, y0 - 8, 'n/a', { 'text-anchor': 'middle', 'font-size': fs * .7, style: `fill:${TK('mut')}` });
            tipHtml = `${gr.label} · ${c.label}: n/a (${v.na})`;
          } else {   // pending: a dashed empty column over the whole plot height + vertical label, never a value
            el('rect', { x, y: y1, width: bw, height: y0 - y1, fill: 'url(#hatch)', stroke: TK('grey-3'), 'stroke-dasharray': '4 4', rx: 3 }, g);
            txt(g, 0, 0, 'pending', { 'font-size': Math.min(fs * .75, bw * .7), style: `fill:${TK('mut')}`, transform: `translate(${x + bw / 2 + fs * .28},${y0 - 8}) rotate(-90)` });
            tipHtml = `${gr.label} · ${c.label}: pending`;
          }
          const hit = el('rect', { x: x - 1, y: y1, width: bw + 2, height: y0 - y1, fill: 'transparent' }, svg);
          hit.addEventListener('mousemove', ev => { const r = svg.getBoundingClientRect(); showTip(host, tip, tipHtml, ev.clientX - r.left, ev.clientY - r.top); });
          hit.addEventListener('mouseleave', () => { tip.style.display = 'none'; });
        });
      });
      const defs = el('defs', {}, svg), pat = el('pattern', { id: 'hatch', width: 8, height: 8, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)' }, defs);
      el('rect', { width: 3, height: 8, fill: 'rgba(255,255,255,.07)' }, pat);
      legend(opt.legendEl, opt.groups.map(gr => ({ label: gr.label, color: gr.color, dash: gr.dash, note: gr.note })));
    };
    registry.set(host, draw); draw();
  }

  // ---------- cue strip: runs of 1s as rects over [0..n) ----------
  function strip(host, arr, color, n) {
    host.querySelectorAll('svg').forEach(s => s.remove());
    const svg = el('svg', { viewBox: `0 0 ${n} 10`, preserveAspectRatio: 'none' }); host.prepend(svg);
    let s = -1; for (let i = 0; i <= n; i++) { const on = i < n && +arr[i] === 1;
      if (on && s < 0) s = i; if (!on && s >= 0) { el('rect', { x: s, y: 0, width: i - s, height: 10, fill: color }, svg); s = -1; } }
    return svg;
  }
  return { line, bars, strip, legend, TK, isNum };
})();
