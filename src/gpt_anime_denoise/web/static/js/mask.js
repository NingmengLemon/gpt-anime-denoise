"use strict";

/* ---------------- brush ---------------- */
function syncBrushUI() {
  const it = S.cur;
  $("#bSize").value = S.brush; $("#bSizeOut").textContent = S.brush;
  $("#bMix").value = S.mix; $("#bMixOut").textContent = S.mix + "%";
  $("#bFeather").value = it ? it.feather : S.feather; $("#bFeatherOut").textContent = (it ? it.feather : S.feather);
  for (const id of ["#bSize", "#bMix", "#bFeather"]) paintRange($(id));
  for (const b of $$("#brushbar [data-t]")) b.classList.toggle("on", b.dataset.t === S.tool);
  const always = S.eyeMode === "always";
  $("#bEye").classList.toggle("on", always);
  $("#bEyeIcon").setAttribute("href", always ? "#i-eye" : "#i-eye-auto");
  $("#bEye").title = always ? "一直显示涂抹范围（点击改成涂完自动隐藏）；按住 M 看全部涂抹" : "涂完自动隐藏范围（点击改成一直显示）；按住 M 看全部涂抹";
  $("#brushCur").classList.toggle("erase", S.tool === "erase");
  const lasso = S.tool === "lasso", paint = S.layer === "paint", P = S.P;
  // the lasso fills an outline, so brush size does not apply: grey it out but keep its place, so the tool buttons don't move
  $("#bSizeField").classList.toggle("off", lasso); $("#bSize").disabled = lasso;
  $("#fbProtect").hidden = paint; $("#fbPaint").hidden = !paint;
  $("#bInvert").hidden = $("#bEye").hidden = $("#bAuto").hidden = paint;  // these two are about the protected area only
  $("#pColor").value = P.color; $("#pSwatch").style.background = P.color;
  $("#pSize").value = P.size; $("#pSizeOut").textContent = P.size;
  $("#pHard").value = P.hard; $("#pHardOut").textContent = P.hard + "%";
  $("#pOpac").value = P.opac; $("#pOpacOut").textContent = P.opac + "%";
  for (const id of ["#pSize", "#pHard", "#pOpac"]) paintRange($(id));
  $("#pPixel").classList.toggle("on", P.pixel);
  $("#pHardField").classList.toggle("off", P.pixel); $("#pHard").disabled = P.pixel;  // a pixel pen is always hard
  $("#eraseBtn").title = paint ? "橡皮（E，或右键拖动）：擦掉上的颜色" : "橡皮（E，或右键拖动）：擦掉保护区";
  $("#bClear").title = paint ? "清除全部颜色（可撤销）" : "清除全部保护区（可撤销）";
  $("#bDone").title = lasso ? "完成套索（L）：没闭合的选框会自动闭合并填好；Esc 放弃选框"
    : paint ? "完成上色（P 或 Esc）" : "完成涂抹（B 或 Esc）";
  $("#brushTip").textContent = lasso
    ? "沿轮廓移动自动吸附 · 单击加锚点 · 回起点单击 / 双击 / 回车闭合 · Alt 或右键闭合 = 减去 · ⌫ 删锚点 · L / 完成 = 闭合并退出 · Esc 放弃"
    : paint && S.tool === "erase"
      ? "擦掉上的颜色 · [ ] 大小 · Shift+[ ] 软硬 · 数字键 力度 · Shift+单击画直线 · P 回到上色笔"
      : paint
        ? "拖动上色 · 按住 Alt / Ctrl 单击取色 · Shift+单击画直线 · [ ] 大小 · Shift+[ ] 软硬 · 数字键 不透明度 · 右键拖动擦色"
        : "涂到的地方混回原图 · 右键拖动擦除 · Shift+单击画直线 · 按住空格：拖动画面 / 滚轮调笔刷大小 · 按住 M 看全部涂抹";
  $("#lassoBtn").classList.toggle("on", S.brushMode && lasso);
}
// B / L select the protect layer, P the colour layer; E (the eraser) keeps whichever layer was in use
function chooseTool(tool) {
  if (tool === "paint") S.layer = "paint";
  else if (tool === "brush" || tool === "lasso") S.layer = "mask";
  S.tool = tool;
}
function setBrushMode(on, tool) {
  if (on && !S.cur) return;
  if (!on || (tool && tool !== S.tool)) endPaint();
  S.brushMode = on;
  if (tool) chooseTool(tool);
  if (!on || S.tool !== "lasso") lassoFinish();
  if (!on) S.pickHeld = false;
  $("#brushbar").hidden = !on; $("#brushTip").hidden = !on;
  if (on) { $("#bSaved").textContent = S.cur?.saved ? "已保存" : ""; }
  syncBrushUI(); syncPanel(); render(); updateCursor();
}
$("#brushBtn").onclick = () => S.brushMode && S.layer === "mask" && S.tool !== "lasso" ? setBrushMode(false)
  : setBrushMode(true, S.layer === "mask" && S.tool === "erase" ? "erase" : "brush");
$("#paintBtn").onclick = () => S.brushMode && S.layer === "paint" ? setBrushMode(false) : setBrushMode(true, "paint");
$("#bDone").onclick = () => setBrushMode(false);
$$("#brushbar [data-t]").forEach(b => b.onclick = () => setBrushMode(true, b.dataset.t));
$("#lassoBtn").onclick = () => S.brushMode && S.tool === "lasso" ? setBrushMode(false) : setBrushMode(true, "lasso");
$("#invertBtn").onclick = $("#bInvert").onclick = () => invertMask();
$("#bEye").onclick = () => {
  S.eyeMode = S.eyeMode === "always" ? "auto" : "always"; store("eyeMode", S.eyeMode);
  toast(S.eyeMode === "always" ? "涂抹范围：一直显示" : "涂抹范围：涂完自动隐藏（按住 M 看全部）", "", 2200);
  syncBrushUI(); render();
};
$("#bSize").addEventListener("input", e => { S.brush = +e.target.value; syncBrushUI(); updateCursor(); });
$("#bMix").addEventListener("input", e => { S.mix = +e.target.value; syncBrushUI(); syncPanel(); updateCursor(); });  // only affects new strokes
$("#bFeather").addEventListener("input", e => { const it = S.cur; S.feather = +e.target.value; if (it) { it.feather = S.feather; scheduleComposite(); scheduleSave(it); } syncBrushUI(); syncPanel(); });
// one undo history for both layers; each step stores only the layer it changed
function snapshot(it, layer = "mask") {
  return layer === "paint" ? { layer, data: g2(paintLayer(it), true).getImageData(0, 0, it.w, it.h), has: !!it.hasPaint }
    : { layer, data: g2(it.mask, true).getImageData(0, 0, it.w, it.h), has: it.hasMask };
}
function pushUndo(it, layer = "mask") { it.undo.push(snapshot(it, layer)); if (it.undo.length > 20) it.undo.shift(); it.redo = []; }
function restore(it, from, to) {
  const u = from.pop();
  if (!u) return;
  to.push(snapshot(it, u.layer));
  if (u.layer === "paint") { g2(paintLayer(it), true).putImageData(u.data, 0, 0); it.hasPaint = u.has; drawPaint(); }
  else { g2(it.mask, true).putImageData(u.data, 0, 0); it.hasMask = u.has; composite(); }
  scheduleSave(it); syncPanel(); renderStrip();
}
const undo = () => S.cur && restore(S.cur, S.cur.undo, S.cur.redo);
const redo = () => S.cur && restore(S.cur, S.cur.redo, S.cur.undo);
$("#bUndo").onclick = undo; $("#bRedo").onclick = redo;
function clearMask() {
  const it = S.cur;
  if (!it || !it.hasMask) return;
  pushUndo(it); { const c = g2(it.mask, true); c.fillStyle = "#000"; c.fillRect(0, 0, it.w, it.h); } it.hasMask = false;
  composite(); scheduleSave(it); syncPanel(); renderStrip();
  toast("已清除保护区（Ctrl+Z 可撤销）");
}
$("#bClear").onclick = () => S.layer === "paint" ? clearPaint() : clearMask();
$("#clearMask").onclick = clearMask;
$("#clearPaint").onclick = () => clearPaint();
function hasPixels(it) {
  const d = g2(it.mask, true).getImageData(0, 0, it.w, it.h).data;
  for (let i = 0; i < d.length; i += 4) if (d[i]) return true;  // any non-black grey
  return false;
}
let lastPt = null, strokeTool = "brush";
function strokeTo(pt) {
  const it = S.cur, c = g2(it.mask, true);
  const v = strokeTool === "erase" ? 0 : Math.round(S.mix * 2.55);
  c.globalCompositeOperation = "source-over";
  c.strokeStyle = c.fillStyle = `rgb(${v},${v},${v})`;  // sets this stroke's strength; overlapping strokes replace, not stack
  c.lineWidth = S.brush; c.lineCap = c.lineJoin = "round";
  const sc = g2(strokeC);  // same segment into the current-stroke canvas (only used for its tint)
  sc.strokeStyle = sc.fillStyle = c.fillStyle; sc.lineWidth = S.brush; sc.lineCap = sc.lineJoin = "round";
  for (const g of [c, sc]) {
    if (!lastPt) { g.beginPath(); g.arc(pt[0], pt[1], S.brush / 2, 0, Math.PI * 2); g.fill(); }
    else { g.beginPath(); g.moveTo(lastPt[0], lastPt[1]); g.lineTo(pt[0], pt[1]); g.stroke(); }
  }
  c.globalCompositeOperation = "source-over";
  lastPt = pt;
  if (strokeTool === "brush") it.hasMask = true;
  scheduleComposite();
}
function endStroke() {
  if (!S.painting) return;
  const it = S.cur;
  it.lastMaskPt = lastPt;  // for Shift+click: a straight line from here
  S.painting = false; lastPt = null;
  it.hasMask = hasPixels(it);
  if (S.eyeMode === "auto" && strokeTool === "brush") {  // keep this stroke's tint a moment after lifting, then fade
    S.flash = true; clearTimeout(flashTimer);
    flashTimer = setTimeout(() => { S.flash = false; render(); }, 700);
  }
  composite(); scheduleSave(it); syncPanel(); renderStrip();
}
let flashTimer = 0, flashAllTimer = 0;
function flashAll(ms) {  // briefly show the whole protected area (after an invert or a lasso subtraction)
  if (S.eyeMode === "always") return render();
  S.flashAll = true; clearTimeout(flashAllTimer); render();
  flashAllTimer = setTimeout(() => { S.flashAll = false; render(); }, ms);
}

/* ---------------- invert ---------------- */
// Swaps protected and denoised areas, keeping the strength the user chose: grey v -> max - v.
// Lasso the character -> only the background is denoised; invert -> only the character is.
function invertMask() {
  const it = S.cur;
  if (!it) return;
  lassoFinish();  // an outline still open is what the user means to invert
  if (!it.hasMask) return toast("还没有保护区：先用磁性套索圈住人物（或用笔刷涂），再反选", "", 3800);
  const c = g2(it.mask, true), im = c.getImageData(0, 0, it.w, it.h), d = im.data;
  let max = 0;
  for (let i = 0; i < d.length; i += 4) if (d[i] > max) max = d[i];
  pushUndo(it);
  for (let i = 0; i < d.length; i += 4) { const v = max - d[i]; d[i] = d[i + 1] = d[i + 2] = v; d[i + 3] = 255; }
  c.putImageData(im, 0, 0);
  it.hasMask = hasPixels(it);
  composite(); scheduleSave(it); syncPanel(); renderStrip();
  flashAll(1200);
  toast(it.hasMask ? "已反选：原来去噪的地方改为保持原图，原来保持原图的地方改为去噪（Ctrl+Z 可撤销）" : "反选后没有保护区了（整张都已保护时反选 = 整张去噪）", "", 4200);
}

/* ---------------- auto-select the character ---------------- */
// SkyTNT anime-segmentation on the server returns a grey map (white = character). It is added to the protected area
// at the current "恢复原图" strength, keeping what was already painted (lighten), so it combines with brush and lasso.
async function autoSelect() {
  const it = S.cur;
  if (!it || it.segBusy) return;
  lassoFinish();
  it.segBusy = true; syncPanel();
  if (!(S.info && S.info.seg_ready)) toast("第一次使用要下载人物识别模型（约 195 MB，只下载一次），请稍等", "", 6000);
  try {
    const r = await api("/api/segment", { method: "POST", body: it.file });
    const share = +r.headers.get("X-Share") || 0;
    const bmp = await createImageBitmap(await r.blob());
    if (S.info) S.info.seg_ready = true;
    if (share < 0.005) return toast("没有认出人物：自动选中只认二次元风格的人物，写实照片或纯风景请用磁性套索", "err", 6000);
    const t = mk(); fit2(t, it.w, it.h);
    const tc = g2(t, true); tc.drawImage(bmp, 0, 0, it.w, it.h);
    const p = tc.getImageData(0, 0, it.w, it.h).data;
    const c = g2(it.mask, true), im = c.getImageData(0, 0, it.w, it.h), d = im.data, s = S.mix / 100;
    pushUndo(it);
    for (let i = 0; i < d.length; i += 4) {
      const v = p[i] < 38 ? 0 : Math.round(p[i] * s);  // below ~15 % is background noise of the model
      if (v > d[i]) d[i] = d[i + 1] = d[i + 2] = v;
      d[i + 3] = 255;
    }
    c.putImageData(im, 0, 0);
    it.hasMask = hasPixels(it);
    composite(); scheduleSave(it); renderStrip();
    flashAll(1500);
    toast(`已自动选中人物（约占画面 ${Math.round(share * 100)}%），人物保持原图、只给背景去噪。想反过来只给人物去噪：按 I 反选。边缘不准可以用笔刷或橡皮补（Ctrl+Z 可撤销）`, "", 7000);
  } catch (err) {
    toast("自动选中失败：" + err.message, "err", 8000);
  } finally {
    it.segBusy = false; syncPanel();
  }
}
$("#autoSelBtn").onclick = $("#bAuto").onclick = () => autoSelect();
