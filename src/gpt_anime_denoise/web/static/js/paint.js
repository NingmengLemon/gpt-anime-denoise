"use strict";

/* ---------------- colour layer: paint brush + eyedropper ---------------- */
// A transparent layer on top of the result (protection included). It never changes the original or the protected
// area, it survives re-denoising, and it is part of the downloaded / auto-saved PNG.
// Strokes work like PS: dabs build up inside one stroke, and the stroke's opacity caps how much it covers.
const strokeP = mk(), stampC = mk();
let pStroke = null, stampKey = "", paintRaf = 0;
function paintLayer(it) {
  if (!it.paint) { it.paint = mk(); it.paint.width = it.w; it.paint.height = it.h; }
  return it.paint;
}
function drawPaint() {
  const it = S.cur;
  if (!it) return;
  fit2(cvP, it.w, it.h);
  const c = g2(cvP);
  c.globalAlpha = 1; c.globalCompositeOperation = "source-over"; c.clearRect(0, 0, it.w, it.h);
  if (it.paint) c.drawImage(it.paint, 0, 0);
  if (pStroke) {
    c.globalAlpha = S.P.opac / 100;
    c.globalCompositeOperation = pStroke.erase ? "destination-out" : "source-over";
    c.drawImage(strokeP, 0, 0);
    c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
  }
}
const schedulePaint = () => { if (!paintRaf) paintRaf = requestAnimationFrame(() => { paintRaf = 0; drawPaint(); }); };
const hexRGB = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
function stamp(erase) {
  const P = S.P, col = erase ? "#000000" : P.color, key = `${P.size}|${P.hard}|${P.pixel}|${col}`;
  if (key === stampKey) return stampC;
  stampKey = key;
  const c = g2(stampC);
  if (P.pixel) {  // whole pixels, no anti-aliasing: a 1 px pen is exactly one pixel, 2 px a 2x2 block
    const s = Math.max(1, Math.round(P.size)), r2 = (s / 2) ** 2 + 0.25;
    stampC.width = stampC.height = s;
    c.clearRect(0, 0, s, s); c.fillStyle = col;
    for (let y = 0; y < s; y++) for (let x = 0; x < s; x++) if ((x + 0.5 - s / 2) ** 2 + (y + 0.5 - s / 2) ** 2 <= r2) c.fillRect(x, y, 1, 1);
    return stampC;
  }
  const r = P.size / 2, n = Math.ceil(P.size) + 2, m = n / 2;
  stampC.width = stampC.height = n;
  c.clearRect(0, 0, n, n);
  if (P.hard >= 100) { c.fillStyle = col; c.beginPath(); c.arc(m, m, r, 0, Math.PI * 2); c.fill(); return stampC; }
  const [R, G, B] = hexRGB(col), g = c.createRadialGradient(m, m, r * P.hard / 100, m, m, r);
  g.addColorStop(0, `rgba(${R},${G},${B},1)`); g.addColorStop(1, `rgba(${R},${G},${B},0)`);  // fade to the same colour, no grey fringe
  c.fillStyle = g; c.fillRect(0, 0, n, n);
  return stampC;
}
function dab(x, y) {
  const st = stamp(pStroke.erase), c = g2(strokeP);
  if (S.P.pixel) { const s = st.width; c.drawImage(st, Math.floor(x) - Math.floor((s - 1) / 2), Math.floor(y) - Math.floor((s - 1) / 2)); }
  else c.drawImage(st, x - st.width / 2, y - st.height / 2);
}
function paintTo(pt) {  // dabs along the segment, evenly spaced across segments
  const a = pStroke.last, dx = pt[0] - a[0], dy = pt[1] - a[1], dist = Math.hypot(dx, dy);
  if (!dist) return;
  const step = S.P.pixel ? 1 : Math.max(0.5, S.P.size * 0.1);
  let s = step - pStroke.carry;
  for (; s <= dist; s += step) dab(a[0] + dx * s / dist, a[1] + dy * s / dist);
  pStroke.carry = dist - (s - step);
  pStroke.last = pt;
  schedulePaint();
}
function beginPaint(pt, erase, line) {
  const it = S.cur;
  paintLayer(it);
  pushUndo(it, "paint");
  fit2(strokeP, it.w, it.h); g2(strokeP).clearRect(0, 0, it.w, it.h);
  const from = line && it.lastPaintPt;
  pStroke = { erase, carry: 0, last: from || pt };
  if (from) { dab(...from); paintTo(pt); } else { dab(...pt); schedulePaint(); }
}
function endPaint() {
  const it = S.cur;
  if (!pStroke || !it) return;
  const c = g2(it.paint, true);
  c.globalAlpha = S.P.opac / 100;
  c.globalCompositeOperation = pStroke.erase ? "destination-out" : "source-over";
  c.drawImage(strokeP, 0, 0);
  c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
  it.lastPaintPt = pStroke.last;
  const erased = pStroke.erase;
  pStroke = null;
  it.hasPaint = erased ? paintHasPixels(it) : true;
  drawPaint(); scheduleSave(it); syncPanel(); renderStrip();
}
function paintHasPixels(it) {
  if (!it.paint) return false;
  const d = g2(it.paint, true).getImageData(0, 0, it.w, it.h).data;
  for (let i = 3; i < d.length; i += 4) if (d[i]) return true;
  return false;
}
function clearPaint() {
  const it = S.cur;
  if (!it || !it.hasPaint) return;
  pushUndo(it, "paint");
  g2(it.paint, true).clearRect(0, 0, it.w, it.h); it.hasPaint = false;
  drawPaint(); scheduleSave(it); syncPanel(); renderStrip();
  toast("已清除上的颜色（Ctrl+Z 可撤销）");
}
// eyedropper: hold Alt (PS, SAI, CSP) or Ctrl (Krita) with the colour brush
function picking() { return S.brushMode && S.tool === "paint" && S.pickHeld; }
function readerOf(it, kind) {  // a readable copy of the original or of the unprotected result
  const key = kind === "orig" ? it.srcURL : it.result.url;
  it.readers ??= {};
  if (it.readers[kind]?.key !== key) {
    const c = mk(); c.width = it.w; c.height = it.h;
    const g = g2(c, true); g.drawImage(kind === "orig" ? it.srcImg : it.result.img, 0, 0);
    it.readers[kind] = { key, g };
  }
  return it.readers[kind].g;
}
function sampleAt(pt, screenX) {
  // the colour shown under the cursor: in the comparison view the left side gives the original, the right the result
  const it = S.cur, x = Math.floor(pt[0]), y = Math.floor(pt[1]);
  if (!it || x < 0 || y < 0 || x >= it.w || y >= it.h) return null;
  const m = S.peekOrig ? "before" : (it.result ? S.view : "before");
  const left = m === "before" || (m === "cmp" && screenX < S.split * stage.clientWidth);
  let px;
  if (left) px = readerOf(it, m === "cmp" && S.base === "den" && it.hasMask ? "den" : "orig").getImageData(x, y, 1, 1).data;
  else {
    px = [...g2(cvA, true).getImageData(x, y, 1, 1).data];
    if (it.paint && it.hasPaint) {
      const q = g2(it.paint, true).getImageData(x, y, 1, 1).data, a = q[3] / 255;
      for (let k = 0; k < 3; k++) px[k] = q[k] * a + px[k] * (1 - a);
    }
  }
  return "#" + [0, 1, 2].map(k => Math.round(px[k]).toString(16).padStart(2, "0")).join("");
}
function setPaintColor(col) {
  if (!col) return;
  S.P.color = col; store("pColor", col); stampKey = "";
  syncBrushUI(); updateCursor();
}
function showLoupe(at, col) {
  const l = $("#pickLoupe");
  if (!at || !col) { l.hidden = true; return; }
  l.hidden = false;
  l.style.left = at[0] + "px"; l.style.top = at[1] + "px";
  l.style.setProperty("--new", col); l.style.setProperty("--cur", S.P.color);
}
$("#pColor").addEventListener("input", e => setPaintColor(e.target.value));
$("#pSize").addEventListener("input", e => { S.P.size = +e.target.value; syncBrushUI(); updateCursor(); });
$("#pHard").addEventListener("input", e => { S.P.hard = +e.target.value; syncBrushUI(); });
$("#pOpac").addEventListener("input", e => { S.P.opac = +e.target.value; syncBrushUI(); });
$("#pPixel").onclick = () => { S.P.pixel = !S.P.pixel; syncBrushUI(); updateCursor(); };
function setHardness(v) {
  S.P.hard = Math.min(100, Math.max(0, v)); syncBrushUI();
  showTipAt(`硬度 ${S.P.hard}%`, true);
}
let digitAt = 0, digitPrev = "";
function opacityKey(d) {  // PS: 1-9 = 10-90%, 0 = 100%; two digits typed quickly = that exact percent (4 5 -> 45%)
  const now = performance.now(), quick = now - digitAt < 600 && digitPrev !== "";
  const v = quick ? Math.max(1, +(digitPrev + d)) : d === "0" ? 100 : +d * 10;
  digitPrev = quick ? "" : d; digitAt = now;
  S.P.opac = v; syncBrushUI();
  showTipAt(`${S.tool === "erase" ? "力度" : "不透明度"} ${v}%`, true);
}
