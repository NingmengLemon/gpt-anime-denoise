"use strict";

/* ---------------- compositing ---------------- */
function maskRGB() { return getComputedStyle(document.documentElement).getPropertyValue("--mask").trim() || "185, 71, 47"; }
function featherOf(src, w, h, f, out) {
  // src is opaque grey: brightness = restore strength (black = untouched); out gets alpha = feathered weight
  fit2(out, w, h); fit2(greyC, w, h);
  const gc = g2(greyC);
  gc.globalCompositeOperation = "source-over"; gc.fillStyle = "#000"; gc.fillRect(0, 0, w, h);
  if (f > 0) {
    // grow each stroke by r = f/2 keeping the brighter value where copies overlap (a grey "dilate"), then blur by r/2:
    // weight stays ~98% of the stroke's strength at its edge for any width and fades to 0 about f px outside
    const r = f / 2;
    fit2(dilC, w, h);
    const dc = g2(dilC);
    dc.globalCompositeOperation = "source-over"; dc.drawImage(src, 0, 0);
    dc.globalCompositeOperation = "lighten";
    for (const [k, n] of [[1 / 3, 8], [2 / 3, 12], [1, 16]])
      for (let i = 0; i < n; i++) { const a = 2 * Math.PI * i / n + k; dc.drawImage(src, Math.cos(a) * r * k, Math.sin(a) * r * k); }
    dc.globalCompositeOperation = "source-over";
    gc.filter = `blur(${r / 2}px)`; gc.drawImage(dilC, 0, 0); gc.filter = "none";
    gc.globalCompositeOperation = "lighten";
  }
  gc.drawImage(src, 0, 0);  // painted pixels: exactly their own strength
  gc.globalCompositeOperation = "source-over";
  const oc = g2(out);
  oc.clearRect(0, 0, w, h);
  oc.filter = "url(#g2a)"; oc.drawImage(greyC, 0, 0); oc.filter = "none";  // alpha = weight
}
function buildFeather(it) { featherOf(it.mask, it.w, it.h, it.feather, featherC); }
// final pixels = denoised * (1 - m) + original * m, m = feathered mask weight (each stroke carries its own strength)
function blendInto(it, out) {
  fit2(out, it.w, it.h);
  const oc = g2(out, it.hasAlpha);
  oc.clearRect(0, 0, it.w, it.h);
  if (!it.result) { oc.drawImage(it.srcImg, 0, 0); return; }
  const k = it.hasMask ? 1 : 0;
  if (k > 0 && it.hasAlpha) {  // exact per-pixel blend so semi-transparent pixels keep the original alpha
    fit2(tmpC, it.w, it.h);
    const tc = g2(tmpC, true);
    tc.clearRect(0, 0, it.w, it.h); tc.drawImage(it.srcImg, 0, 0);
    const so = tc.getImageData(0, 0, it.w, it.h).data;
    tc.clearRect(0, 0, it.w, it.h); tc.drawImage(it.result.img, 0, 0);
    const od = tc.getImageData(0, 0, it.w, it.h);
    const d = od.data, m = g2(featherC, true).getImageData(0, 0, it.w, it.h).data;
    for (let i = 0; i < d.length; i += 4) {
      const a = m[i + 3] / 255 * k;
      if (a) { d[i] += (so[i] - d[i]) * a; d[i + 1] += (so[i + 1] - d[i + 1]) * a; d[i + 2] += (so[i + 2] - d[i + 2]) * a; }
      d[i + 3] = so[i + 3];
    }
    oc.putImageData(od, 0, 0);
    return;
  }
  oc.drawImage(it.result.img, 0, 0);
  if (k > 0) {
    fit2(tmpC, it.w, it.h);
    const tc = g2(tmpC);
    tc.globalCompositeOperation = "source-over"; tc.clearRect(0, 0, it.w, it.h);
    tc.drawImage(it.srcImg, 0, 0);
    tc.globalCompositeOperation = "destination-in"; tc.drawImage(featherC, 0, 0);
    tc.globalCompositeOperation = "source-over";
    oc.globalAlpha = k; oc.drawImage(tmpC, 0, 0); oc.globalAlpha = 1;
  }
}
// overlay = the feathered weight as a soft tint (no outline): its depth shows each stroke's strength
function drawOverlay(it, which = S.overlayWhich || "all") {
  fit2(cvM, it.w, it.h);
  const mc = g2(cvM);
  mc.globalCompositeOperation = "source-over"; mc.clearRect(0, 0, it.w, it.h);
  S.overlayWhich = which; S.overlayFor = it;
  let src = featherC;
  if (which === "stroke") {
    if (strokeC.width !== it.w || strokeC.height !== it.h) return;
    featherOf(strokeC, it.w, it.h, it.feather, strokeFeatherC);
    src = strokeFeatherC;
  } else if (!it.hasMask) return;
  mc.filter = "url(#sqrtA)"; mc.drawImage(src, 0, 0); mc.filter = "none";  // display only: sqrt keeps weak strokes readable
  mc.globalCompositeOperation = "source-in";
  mc.fillStyle = `rgba(${maskRGB()}, 0.6)`; mc.fillRect(0, 0, it.w, it.h);  // deeper tint = stronger restore
  mc.globalCompositeOperation = "source-over";
}
function composite() {
  const it = S.cur;
  if (!it) return;
  buildFeather(it);
  blendInto(it, cvA);
  // keep whatever the tint layer is showing (e.g. the last stroke while it fades out); only render() switches it,
  // otherwise a re-composite (auto-save, slider) would swap in the whole mask mid-fade and flash it
  drawOverlay(it, S.overlayFor === it ? S.overlayWhich : "all");
  render();
}
let rafPending = false;
function scheduleComposite() { if (!rafPending) { rafPending = true; requestAnimationFrame(() => { rafPending = false; composite(); }); } }
