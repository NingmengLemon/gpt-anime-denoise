"use strict";

/* ---------------- panel ---------------- */
function presetOf(p) { return Object.keys(PRESETS).find(k => same(PRESETS[k], p)); }
function paintRange(el) { el.style.setProperty("--p", ((el.value - el.min) / (el.max - el.min) * 100) + "%"); }
function syncParams() {
  const p = S.cur ? S.cur.params : S.params, key = presetOf(p);
  for (const b of $$("[data-preset]")) b.setAttribute("aria-checked", b.dataset.preset === key);
  $("#paramPill").textContent = "自定义";
  $("#paramPill").className = "pill accent";
  $("#paramPill").hidden = !!key;
  $("#presetHint").textContent = key ? PRESETS[key].hint : "自定义参数：用下面的滑条微调，松手就重新去噪。";
  $("#down").value = p.down; $("#l0").value = p.l0;
  $("#downOut").textContent = p.down + "%"; $("#l0Out").textContent = fmtL0(p.l0);
  paintRange($("#down")); paintRange($("#l0"));
}
function setParams(p, run = true) {
  p = { down: p.down, l0: +(+p.l0).toFixed(4) };
  S.params = p; store("params", p);
  if (S.cur) { S.cur.params = { ...p }; if (run) enqueue(S.cur); }
  syncParams();
}
$$("[data-preset]").forEach(b => b.onclick = () => setParams(PRESETS[b.dataset.preset]));
for (const id of ["down", "l0"]) {
  $("#" + id).addEventListener("input", e => {
    const v = +e.target.value;
    if (id === "down") $("#downOut").textContent = v + "%"; else $("#l0Out").textContent = fmtL0(v);
    paintRange(e.target);
  });
  $("#" + id).addEventListener("change", () => setParams({ down: +$("#down").value, l0: +$("#l0").value }));
}
$("#resetParams").onclick = () => setParams(PRESETS.recommended);

function syncStatus() {
  const it = S.cur, el = $("#fStatus");
  if (!it) { el.hidden = true; return; }
  el.hidden = false;
  let cls = "", txt = "";
  if (it.status === "running") { cls = "run"; txt = `去噪中 · ${(it.elapsedLive || 0).toFixed(1)} 秒`; }
  else if (it.status === "queued") { txt = `排队中（前面还有 ${Math.max(0, S.queue.indexOf(it)) + (S.running ? 1 : 0)} 张）`; }
  else if (it.status === "error") { cls = "err"; txt = "出错：" + it.err; }
  else if (it.result) {
    cls = "ok";
    const r = it.result;
    txt = `已完成 · ${r.elapsed.toFixed(1)} 秒${r.cached ? " · 复用超分结果" : ""}`;
    if (!same(it.params, r.params)) { cls = "run"; txt = "参数已改，等待重新去噪…"; }
  }
  el.className = "status " + cls;
  $("#fStatusText").textContent = txt;
}
function syncPanel() {
  const it = S.cur;
  $("#fThumb").hidden = !it; $("#fThumbBlank").hidden = !!it;
  if (it) { $("#fThumb").src = it.thumb; $("#fName").textContent = it.name; $("#fName").title = it.name; }
  else { $("#fName").textContent = "还没有图片"; }
  $("#fDims").textContent = it ? `${it.w} × ${it.h}${it.hasAlpha ? " · 透明背景" : ""}` : "拖进窗口，或按 Ctrl+O 选择";
  syncStatus();
  syncParams();
  const ready = !!(it && it.result);
  $("#dlBtn").disabled = !ready;
  $("#revealBtn").disabled = !(it && it.saved);
  $("#brushBtn").disabled = !it;
  // three separate tools in the side panel: only the one in use lights up
  const inLasso = S.brushMode && S.tool === "lasso", inPaint = S.brushMode && S.layer === "paint";
  const inBrush = S.brushMode && !inLasso && !inPaint;
  $("#paintBtn").disabled = !it;
  $("#paintBtn").classList.toggle("on", inPaint);
  $("#paintBtnText").textContent = inPaint ? "完成上色" : "上色笔";
  const painted = !!(it && it.hasPaint);
  $("#paintPill").textContent = painted ? "使用中" : "未使用";
  $("#paintPill").className = "pill" + (painted ? " accent" : "");
  $("#paintSum").hidden = !painted;
  $("#brushBtn").classList.toggle("on", inBrush);
  $("#brushBtnText").textContent = inBrush ? "完成涂抹" : "保护笔刷";
  $("#brushKbd").textContent = "B";
  const masked = !!(it && it.hasMask);
  $("#protectPill").textContent = masked ? "使用中" : "未使用";
  $("#protectPill").className = "pill" + (masked ? " accent" : "");
  $("#protectSum").hidden = !masked;
  if (masked) $("#protectSumText").textContent = `已涂保护区 · 新笔画 ${S.mix}% · 柔边 ${it.feather} px`;
  const fn = $("#footNote");
  fn.textContent = "";
  if (it && it.saved) {
    fn.append("已自动保存：");
    const b = document.createElement("span"); b.className = "flink"; b.tabIndex = 0; b.setAttribute("role", "button");
    b.textContent = it.saved; b.title = "在文件夹中显示"; b.onclick = () => reveal(it.saved);
    b.onkeydown = e => { if (e.key === "Enter") reveal(it.saved); };
    fn.append(b);
  } else fn.textContent = "结果会自动保存到 outputs 文件夹";
  $("#bUndo").disabled = !(it && it.undo.length);
  $("#bRedo").disabled = !(it && it.redo.length);
  $("#bClear").disabled = S.layer === "paint" ? !painted : !masked;
  $("#lassoBtn").disabled = !it;
  $("#lassoBtn").classList.toggle("on", inLasso);
  $("#lassoBtnText").textContent = inLasso ? "完成套索" : "磁性套索";
  $("#invertBtn").disabled = $("#bInvert").disabled = !masked;
  $("#autoSelBtn").disabled = $("#bAuto").disabled = !it || !!it.segBusy;
  $("#autoSelText").textContent = it && it.segBusy ? "正在识别人物…" : "自动选中人物";
  $("#bSaved").textContent = it && it.saved && S.brushMode ? "已保存" : $("#bSaved").textContent;
}
