"use strict";

/* ---------------- magnetic lasso ---------------- */
// Live-wire ("intelligent scissors"): the outline from the last anchor to the cursor is the cheapest route over an
// edge-cost map, so it hugs the strongest nearby contour. Anchors drop automatically as the cursor travels.
// Closing fills the outline into the protect mask at the current "恢复原图" strength (Alt / right click: subtract).
const L = { on: false, it: null, pts: [], anchors: [], live: [], want: null, near: false, raf: 0 };
function blur3(a, w, h) {
  const t = new Uint16Array(a.length), o = new Uint8Array(a.length);
  for (let y = 0; y < h; y++) {
    const r = y * w;
    for (let x = 0; x < w; x++) { const i = r + x; t[i] = a[i] + a[x > 0 ? i - 1 : i] + a[x < w - 1 ? i + 1 : i]; }
  }
  for (let y = 0; y < h; y++) {
    const u = y > 0 ? -w : 0, dn = y < h - 1 ? w : 0, r = y * w;
    for (let x = 0; x < w; x++) { const i = r + x; o[i] = (t[i] + t[i + u] + t[i + dn]) / 9; }
  }
  return o;
}
function edgeMap(it) {
  // the denoised result has clean outlines; the original still has the texture noise this tool removes
  const src = it.result ? it.result.img : it.srcImg;
  if (it.edge && it.edge.src === src) return it.edge.e;
  const w = it.w, h = it.h, n = w * h;
  const c = mk(); c.width = w; c.height = h;
  const cc = c.getContext("2d", { willReadFrequently: true });
  cc.drawImage(src, 0, 0);
  const d = cc.getImageData(0, 0, w, h).data;
  const lum = new Uint8Array(n), alp = new Uint8Array(n);
  for (let i = 0, j = 0; i < n; i++, j += 4) {
    const a = d[j + 3];
    alp[i] = a;
    lum[i] = ((d[j] * 77 + d[j + 1] * 150 + d[j + 2] * 29) >> 8) * a / 255;
  }
  const bl = blur3(lum, w, h), e = new Uint8Array(n);
  const sob = (p, i) => {
    const t = i - w, b = i + w;
    const gx = p[t + 1] + 2 * p[i + 1] + p[b + 1] - p[t - 1] - 2 * p[i - 1] - p[b - 1];
    const gy = p[b - 1] + 2 * p[b] + p[b + 1] - p[t - 1] - 2 * p[t] - p[t + 1];
    return Math.abs(gx) + Math.abs(gy);
  };
  for (let y = 1; y < h - 1; y++)
    for (let x = 1, i = y * w + 1; x < w - 1; x++, i++) e[i] = Math.min(255, Math.max(sob(bl, i), sob(alp, i)) / 4);  // transparent edges count too
  // the picture's own border is a boundary too: an outline swept outside the image runs along it (a figure that
  // fills the whole height is cut off by the top and bottom of the picture)
  for (let x = 0; x < w; x++) e[x] = e[(h - 1) * w + x] = 255;
  for (let y = 0; y < h; y++) e[y * w] = e[y * w + w - 1] = 255;
  it.edge = { src, e };
  return e;
}
function liveWire(e, w, h, a, b) {
  // Dijkstra over a window around the two points; returns [x0, y0, x1, y1, ...] from a to b
  const m = 24;
  const x0 = Math.max(0, Math.min(a[0], b[0]) - m), y0 = Math.max(0, Math.min(a[1], b[1]) - m);
  const x1 = Math.min(w - 1, Math.max(a[0], b[0]) + m), y1 = Math.min(h - 1, Math.max(a[1], b[1]) + m);
  const W = x1 - x0 + 1, H = y1 - y0 + 1, N = W * H;
  if (N > 1.5e6) return [a[0], a[1], b[0], b[1]];  // a huge jump: draw it straight rather than freeze
  let mx = 1;  // local normalisation: the strongest edge in view is cheapest, so faint outlines still attract
  for (let y = y0; y <= y1; y++) for (let x = x0, i = y * w + x0; x <= x1; x++, i++) if (e[i] > mx) mx = e[i];
  const cost = new Float32Array(N);
  for (let y = 0; y < H; y++)
    for (let x = 0, i = (y + y0) * w + x0, k = y * W; x < W; x++, i++, k++) { const f = 1 - e[i] / mx; cost[k] = 0.1 + f * f; }
  const dist = new Float32Array(N).fill(Infinity), prev = new Int32Array(N).fill(-1), done = new Uint8Array(N);
  const s = (a[1] - y0) * W + a[0] - x0, t = (b[1] - y0) * W + b[0] - x0;
  let hk = new Float32Array(1024), hv = new Int32Array(1024), hn = 0;
  const push = (v, k) => {
    if (hn === hk.length) { const k2 = new Float32Array(hn * 2), v2 = new Int32Array(hn * 2); k2.set(hk); v2.set(hv); hk = k2; hv = v2; }
    let i = hn++;
    while (i > 0) { const p = (i - 1) >> 1; if (hk[p] <= k) break; hk[i] = hk[p]; hv[i] = hv[p]; i = p; }
    hk[i] = k; hv[i] = v;
  };
  const pop = () => {
    const top = hv[0], k = hk[--hn], v = hv[hn];
    let i = 0;
    for (;;) {
      let c = 2 * i + 1;
      if (c >= hn) break;
      if (c + 1 < hn && hk[c + 1] < hk[c]) c++;
      if (hk[c] >= k) break;
      hk[i] = hk[c]; hv[i] = hv[c]; i = c;
    }
    hk[i] = k; hv[i] = v;
    return top;
  };
  dist[s] = 0; push(s, 0);
  while (hn) {
    const u = pop();
    if (done[u]) continue;
    done[u] = 1;
    if (u === t) break;
    const ux = u % W, uy = (u - ux) / W, du = dist[u];
    for (let dy = -1; dy <= 1; dy++) {
      const ny = uy + dy;
      if (ny < 0 || ny >= H) continue;
      for (let dx = -1; dx <= 1; dx++) {
        const nx = ux + dx;
        if ((!dx && !dy) || nx < 0 || nx >= W) continue;
        const v = ny * W + nx;
        if (done[v]) continue;
        const nd = du + cost[v] * (dx && dy ? 1.4142 : 1);
        if (nd < dist[v]) { dist[v] = nd; prev[v] = u; push(v, nd); }
      }
    }
  }
  const out = [];
  for (let v = t; v !== -1; v = v === s ? -1 : prev[v]) out.push(v % W + x0, ((v - v % W) / W) + y0);
  const pts = [];
  for (let i = out.length - 2; i >= 0; i -= 2) pts.push(out[i], out[i + 1]);
  return pts;
}
function clampPt(it, p) { return [Math.min(it.w - 1, Math.max(0, Math.floor(p[0]))), Math.min(it.h - 1, Math.max(0, Math.floor(p[1])))]; }
function snap(e, it, p) {
  // pull the point onto the strongest edge within a few screen pixels (if there is a real edge there)
  const r = Math.min(24, Math.max(2, Math.round(10 / S.vp.s)));
  let bx = p[0], by = p[1], best = -1;
  for (let y = Math.max(0, p[1] - r); y <= Math.min(it.h - 1, p[1] + r); y++)
    for (let x = Math.max(0, p[0] - r); x <= Math.min(it.w - 1, p[0] + r); x++) {
      const d2 = (x - p[0]) ** 2 + (y - p[1]) ** 2;
      if (d2 > r * r) continue;
      const sc = e[y * it.w + x] - 16 * Math.sqrt(d2) / r;
      if (sc > best) { best = sc; bx = x; by = y; }
    }
  return best >= 20 ? [bx, by] : p;
}
const lassoLast = () => [L.pts[L.pts.length - 2], L.pts[L.pts.length - 1]];
function lassoCommit() {
  if (L.live.length > 2) for (let i = 2; i < L.live.length; i++) L.pts.push(L.live[i]);  // live[0..1] is the last anchor
  L.anchors.push(L.pts.length / 2 - 1);
  L.live = [];
}
function lassoUpdate() {
  L.raf = 0;
  const it = S.cur;
  if (!L.on || it !== L.it || !L.want || !S.vp) return;
  const e = edgeMap(it), a = lassoLast(), raw = clampPt(it, L.want);
  const outside = L.want[0] < 0 || L.want[1] < 0 || L.want[0] >= it.w || L.want[1] >= it.h;
  const p = outside ? raw : snap(e, it, raw);  // outside the picture: stay on its border, don't get pulled inward
  const n = L.pts.length / 2 + L.live.length / 2;
  L.near = n > 8 && Math.hypot(raw[0] - L.pts[0], raw[1] - L.pts[1]) * S.vp.s < 10;
  L.live = L.near ? liveWire(e, it.w, it.h, a, [L.pts[0], L.pts[1]]) : liveWire(e, it.w, it.h, a, p);
  if (!L.near && Math.hypot(p[0] - a[0], p[1] - a[1]) * S.vp.s > 48) lassoCommit();  // automatic anchor
  lassoDraw();
}
function lassoMove(pt) { L.want = pt; if (!L.raf) L.raf = requestAnimationFrame(lassoUpdate); }
function lassoDown(pt, ev) {
  const it = S.cur, raw = clampPt(it, pt);
  if (!L.on) {
    if (ev.button !== 0) return;
    const out = pt[0] < 0 || pt[1] < 0 || pt[0] >= it.w || pt[1] >= it.h;
    const p = out ? raw : snap(edgeMap(it), it, raw);
    Object.assign(L, { on: true, it, pts: [p[0], p[1]], anchors: [0], live: [], want: pt, near: false });
    lassoDraw();
    return;
  }
  if (ev.button === 2) return lassoClose(true);
  if (L.raf) { cancelAnimationFrame(L.raf); L.raf = 0; }
  L.want = pt; lassoUpdate();
  if (L.near) return lassoClose(ev.altKey);
  lassoCommit(); lassoDraw();
}
function lassoBack() {
  if (L.anchors.length <= 1) return lassoCancel();
  L.anchors.pop();
  L.pts.length = (L.anchors[L.anchors.length - 1] + 1) * 2;
  L.live = [];
  if (L.want) lassoUpdate(); else lassoDraw();
}
function lassoFinish() {  // leaving the lasso keeps what was drawn, like a brush stroke (Esc discards instead)
  if (L.on && L.it === S.cur && L.pts.length + L.live.length >= 6) lassoClose(false);
  else lassoCancel();
}
function lassoCancel() {
  if (L.raf) cancelAnimationFrame(L.raf);
  Object.assign(L, { on: false, it: null, pts: [], anchors: [], live: [], want: null, near: false, raf: 0 });
  lassoDraw();
}
function lassoClose(sub) {
  const it = L.it;
  if (!L.on || it !== S.cur) return lassoCancel();
  if (L.live.length) lassoCommit();
  const e = edgeMap(it), back = liveWire(e, it.w, it.h, lassoLast(), [L.pts[0], L.pts[1]]);
  const poly = L.pts.concat(back.slice(2));
  lassoCancel();
  let area = 0;
  for (let i = 0, n = poly.length; i < n; i += 2) { const j = (i + 2) % n; area += poly[i] * poly[j + 1] - poly[j] * poly[i + 1]; }
  if (poly.length < 6 || Math.abs(area) / 2 < 4) return;
  const path = new Path2D();
  path.moveTo(poly[0] + 0.5, poly[1] + 0.5);
  for (let i = 2; i < poly.length; i += 2) path.lineTo(poly[i] + 0.5, poly[i + 1] + 0.5);
  path.closePath();
  const v = sub ? 0 : Math.round(S.mix * 2.55), col = `rgb(${v},${v},${v})`;
  pushUndo(it);
  const targets = [g2(it.mask, true)];
  if (!sub) {  // also into the current-stroke canvas, for its tint
    fit2(strokeC, it.w, it.h);
    const sc = g2(strokeC); sc.fillStyle = "#000"; sc.fillRect(0, 0, it.w, it.h);
    targets.push(sc);
  }
  for (const c of targets) {
    c.globalCompositeOperation = "source-over";
    c.fillStyle = c.strokeStyle = col; c.lineWidth = 1; c.lineJoin = "round";
    c.fill(path); c.stroke(path);  // the outline pixels sit on the edge itself: include them
  }
  it.hasMask = sub ? hasPixels(it) : true;
  composite(); scheduleSave(it); syncPanel(); renderStrip();
  if (sub) flashAll(900);
  else if (S.eyeMode === "auto") {  // show the filled area a moment, like a brush stroke
    strokeTool = "brush"; S.flash = true; clearTimeout(flashTimer);
    flashTimer = setTimeout(() => { S.flash = false; render(); }, 900);
    render();
  }
}
function lassoDraw() {
  const svg = $("#lassoSvg");
  const show = L.on && S.cur && S.cur === L.it && S.vp && L.pts.length;
  svg.toggleAttribute("hidden", !show);
  if (!show) return;
  const { s, x, y } = S.vp;
  const X = v => ((v + 0.5) * s + x).toFixed(1), Y = v => ((v + 0.5) * s + y).toFixed(1);
  const all = L.live.length ? L.pts.concat(L.live.slice(2)) : L.pts;
  let d = "", lx = -1e9, ly = -1e9;
  for (let i = 0; i < all.length; i += 2) {
    const sx = (all[i] + 0.5) * s, sy = (all[i + 1] + 0.5) * s;
    if (i && i < all.length - 2 && Math.abs(sx - lx) < 1.5 && Math.abs(sy - ly) < 1.5) continue;  // thin out for long outlines
    d += (i ? "L" : "M") + X(all[i]) + " " + Y(all[i + 1]);
    lx = sx; ly = sy;
  }
  $("#lzB").setAttribute("d", d); $("#lzW").setAttribute("d", d);
  let a = "";
  for (const k of L.anchors.slice(1)) a += `M${(+X(L.pts[k * 2]) - 2.5).toFixed(1)} ${(+Y(L.pts[k * 2 + 1]) - 2.5).toFixed(1)}h5v5h-5z`;
  $("#lzA").setAttribute("d", a);
  const st = $("#lzStart");
  st.setAttribute("cx", X(L.pts[0])); st.setAttribute("cy", Y(L.pts[1]));
  st.classList.toggle("near", L.near);
}
