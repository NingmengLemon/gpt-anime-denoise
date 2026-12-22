"use strict";

/* ---------------- saving & downloading ---------------- */
function outName(it) {
  const p = it.result.params;
  let tag = same(p, PRESETS.recommended) ? "" : `_s${p.down}_l0-${fmtL0(p.l0)}`;
  if (it.hasMask) tag += "_protected";
  if (it.hasPaint) tag += "_touchup";
  return `${it.stem}_denoise${tag}.png`;
}
function finalBlob(it) {
  if (!it.hasMask && !it.hasPaint) return Promise.resolve(it.result.blob);
  let c;
  if (it !== S.cur) { buildFeather(it); c = mk(); blendInto(it, c); if (S.cur) buildFeather(S.cur); }
  else { composite(); c = mk(); fit2(c, it.w, it.h); g2(c).drawImage(cvA, 0, 0); }
  if (it.hasPaint) g2(c).drawImage(it.paint, 0, 0);  // the colour layer sits on top of everything
  return new Promise(res => c.toBlob(res, "image/png"));
}
function scheduleSave(it, delay = 700) {
  if (!it.result) return;
  clearTimeout(it.saveTimer);
  if (it === S.cur) $("#bSaved").textContent = "保存中…";
  it.saveTimer = setTimeout(() => saveItem(it), delay);
}
async function saveItem(it) {
  if (!it.result) return;
  try {
    const name = outName(it);
    const blob = await finalBlob(it);
    const j = await (await api(`/api/save?name=${encodeURIComponent(name)}`, { method: "POST", body: blob })).json();
    it.saved = j.file;
  } catch (e) { it.saved = ""; toast("自动保存失败：" + e.message, "err"); }
  if (it === S.cur) { $("#bSaved").textContent = it.saved ? "已保存" : ""; syncPanel(); }
}
async function download() {
  const it = S.cur;
  if (!it || !it.result) return;
  const blob = await finalBlob(it);
  const a = document.createElement("a"), u = URL.createObjectURL(blob);
  a.href = u; a.download = outName(it); a.click();
  setTimeout(() => URL.revokeObjectURL(u), 5000);
}
$("#dlBtn").onclick = download;
const reveal = name => api("/api/reveal" + (name ? `?name=${encodeURIComponent(name)}` : ""), { method: "POST" }).catch(e => toast(e.message, "err"));
$("#openOut").onclick = () => reveal("");
$("#revealBtn").onclick = () => reveal(S.cur?.saved || "");
