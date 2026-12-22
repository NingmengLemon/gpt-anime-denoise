"use strict";

/* ---------------- view ---------------- */
function fit() {
  const it = S.cur;
  if (!it) return render();
  const W = stage.clientWidth, H = stage.clientHeight, pad = 28;
  const s = Math.min((W - pad * 2) / it.w, (H - pad * 2) / it.h);
  S.vp = { s, x: (W - it.w * s) / 2, y: (H - it.h * s) / 2 };
  S.lastFit = { ...S.vp };
  render();
}
function zoomAt(f, cx, cy, abs) {
  if (!S.vp) return;
  cx ??= stage.clientWidth / 2; cy ??= stage.clientHeight / 2;
  const s = Math.min(16, Math.max(0.05, abs ? f : S.vp.s * f));
  S.vp.x = cx - (cx - S.vp.x) * s / S.vp.s; S.vp.y = cy - (cy - S.vp.y) * s / S.vp.s; S.vp.s = s;
  render(); updateCursor();
}
function render() {
  const it = S.cur, has = !!(it && S.vp);
  stage.classList.toggle("has", has);
  stage.classList.toggle("paint", has && S.brushMode && !S.space && S.tool !== "lasso" && !picking());
  stage.classList.toggle("picking", has && !S.space && picking());
  stage.classList.toggle("lasso", has && S.brushMode && !S.space && S.tool === "lasso");
  // Space held: hand to pan; once the wheel is used it becomes "resize" and only the brush circle shows
  stage.classList.toggle("space", has && S.space && S.spaceMode !== "size");
  stage.classList.toggle("sizing", has && S.spaceMode === "size");
  stage.classList.toggle("brushing", has && S.brushMode);
  $("#empty").hidden = !!it;
  for (const id of ["#frame", "#tagL", "#tagR", "#div"]) $(id).hidden = !has;
  for (const id of ["#Lb", "#La", "#Lm"]) $(id).style.display = has ? "" : "none";
  $("#zPct").textContent = has ? Math.round(S.vp.s * 100) + "%" : "—";
  const hasOut = !!(it && it.result);
  for (const b of $$("#viewSeg button")) { b.classList.toggle("on", b.dataset.v === S.view); b.disabled = !hasOut && b.dataset.v !== "before"; }
  if (!has) { $("#baseSeg").hidden = true; $("#viewHint").textContent = ""; lassoDraw(); return; }
  const { s, x, y } = S.vp, W = stage.clientWidth;
  const tf = `translate(${x}px, ${y}px) scale(${s})`;
  for (const el of [imgB, cvA, cvP, cvM]) { el.style.width = it.w + "px"; el.style.height = it.h + "px"; el.style.transform = tf; el.classList.toggle("px", s >= 2); }
  Object.assign($("#frame").style, { left: x + "px", top: y + "px", width: it.w * s + "px", height: it.h * s + "px" });
  const m = S.peekOrig ? "before" : (hasOut ? S.view : "before");
  const leftDen = m === "cmp" && S.base === "den" && it.hasMask;
  const want = leftDen ? it.result.url : it.srcURL;
  if (imgB.getAttribute("src") !== want) imgB.src = want;
  $("#Lb").style.display = m === "after" ? "none" : "";
  $("#La").style.display = m === "before" ? "none" : "";
  $("#La").style.clipPath = m === "cmp" ? `inset(0 0 0 ${S.split * W}px)` : "none";
  $("#div").hidden = m !== "cmp";
  $("#div").style.left = S.split * 100 + "%";
  $("#knob").setAttribute("aria-valuenow", Math.round(S.split * 100));
  $("#tagL").hidden = m === "after"; $("#tagR").hidden = m === "before";
  const waiting = it.status === "running" ? " · 去噪中" : it.status === "queued" ? " · 排队中" : "";
  const flipHint = hasOut && m !== "cmp" && !S.peekOrig ? " · X 切换" : "";
  $("#tagL").textContent = leftDen ? "未保护结果" : "原图" + (hasOut ? flipHint : waiting);
  $("#tagR").textContent = (it.hasMask ? "结果 · 含保护" : "结果") + flipHint;
  const showAll = S.peekMask || S.flashAll || (S.brushMode && S.eyeMode === "always") || (S.painting && strokeTool === "erase");
  const showStroke = !showAll && (S.painting || S.flash) && strokeTool === "brush";
  const tintWant = showAll ? "all" : showStroke ? "stroke" : null;
  if (tintWant && (S.overlayWhich !== tintWant || S.overlayFor !== it)) drawOverlay(it, tintWant);
  const showMask = !S.peekOrig && ((showAll && it.hasMask) || showStroke);
  $("#Lm").classList.toggle("show", showMask);
  $("#baseSeg").hidden = !(hasOut && it.hasMask && m === "cmp");
  for (const b of $$("#baseSeg button")) b.classList.toggle("on", b.dataset.b === S.base);
  $("#viewHint").textContent = !hasOut ? "还没去噪完，先显示原图" : m === "cmp" ? `左：${leftDen ? "未保护结果" : "原图"}　右：${it.hasMask ? "结果（含保护）" : "结果"}` : m === "before" ? "原图" : "结果 · 就是下载的那张";
  lassoDraw();
}
$$("#viewSeg button").forEach(b => b.onclick = () => { S.view = b.dataset.v; render(); });
$$("#baseSeg button").forEach(b => b.onclick = () => { S.base = b.dataset.b; render(); });
$("#zFit").onclick = fit; $("#z11").onclick = () => zoomAt(1, null, null, true);
$("#zIn").onclick = () => zoomAt(1.25); $("#zOut").onclick = () => zoomAt(0.8);
let sizeTipTimer = 0;
const curSize = () => S.layer === "paint" ? S.P.size : S.brush;  // each brush keeps its own size, like PS
function setBrushSize(v, showTip) {
  if (S.layer === "paint") S.P.size = Math.round(Math.min(200, Math.max(1, v)));
  else S.brush = Math.round(Math.min(300, Math.max(2, v)));
  syncBrushUI(); updateCursor();
  showTipAt(`${curSize()} px`, showTip);
}
function showTipAt(text, show) {
  const at = S.spaceMode === "size" ? S.sizeAt : cursorPt;
  if (show && at && S.vp) {
    const tip = $("#sizeTip");
    tip.textContent = text;
    tip.style.left = at[0] + "px"; tip.style.top = (at[1] - Math.max(10, curSize() * S.vp.s / 2) - 10) + "px";
    tip.hidden = false;
    clearTimeout(sizeTipTimer);
    if (S.spaceMode !== "size") sizeTipTimer = setTimeout(() => { tip.hidden = true; }, 700);  // [ ] keys
  }
}
stage.addEventListener("wheel", e => {
  if (onUI(e)) return;
  e.preventDefault();
  const r = stage.getBoundingClientRect();
  if (S.space && S.brushMode) {  // hold Space + wheel: fine brush size control (~6% per notch, at least 1 px)
    const up = e.deltaY < 0, d = Math.max(1, Math.round(curSize() * 0.06));
    if (S.spaceMode !== "size") { S.spaceMode = "size"; S.sizeAt = cursorPt || [r.width / 2, r.height / 2]; render(); }
    setBrushSize(curSize() + (up ? d : -d), true);
    return;
  }
  zoomAt(e.deltaY < 0 ? 1.2 : 1 / 1.2, e.clientX - r.left, e.clientY - r.top);
}, { passive: false });
stage.addEventListener("dblclick", e => {
  if (onUI(e)) return;
  if (L.on) lassoClose(e.altKey);
  else if (!S.brushMode) fit();
});
new ResizeObserver(() => {
  if (!S.vp) return render();
  const f = S.lastFit, v = S.vp;
  f && Math.abs(v.s - f.s) < 1e-9 && Math.abs(v.x - f.x) < .5 && Math.abs(v.y - f.y) < .5 ? fit() : render();
}).observe(stage);
$("#knob").addEventListener("keydown", e => {
  const d = { ArrowLeft: -0.02, ArrowRight: 0.02, Home: -1, End: 1 }[e.key];
  if (d === undefined) return;
  e.preventDefault(); e.stopPropagation();
  S.split = Math.min(1, Math.max(0, Math.abs(d) === 1 ? (d < 0 ? 0 : 1) : S.split + d)); render();
});
