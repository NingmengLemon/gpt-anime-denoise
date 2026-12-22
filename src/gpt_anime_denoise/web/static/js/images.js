"use strict";

/* ---------------- adding images ---------------- */
const pick = () => $("#fileInput").click();
$("#fileInput").onchange = e => { if (e.target.files.length) addFiles(e.target.files); e.target.value = ""; };
$("#emptyPick").onclick = $("#stripAdd").onclick = pick;
let dragDepth = 0;
const hasFiles = e => [...(e.dataTransfer?.types || [])].includes("Files");
addEventListener("dragenter", e => { if (!hasFiles(e)) return; e.preventDefault(); dragDepth++; $("#dropOverlay").hidden = false; });
addEventListener("dragover", e => { if (hasFiles(e)) e.preventDefault(); });
addEventListener("dragleave", e => { if (!hasFiles(e)) return; if (--dragDepth <= 0) { dragDepth = 0; $("#dropOverlay").hidden = true; } });
addEventListener("drop", e => { e.preventDefault(); dragDepth = 0; $("#dropOverlay").hidden = true; if (e.dataTransfer.files.length) addFiles(e.dataTransfer.files); });
addEventListener("paste", e => {
  const files = [...(e.clipboardData?.files || [])].filter(f => f.type.startsWith("image/"));
  if (files.length) { e.preventDefault(); addFiles(files, true); }
});

function loadImg(url) {
  return new Promise((res, rej) => { const im = new Image(); im.onload = () => res(im); im.onerror = () => rej(new Error("读不出这张图")); im.src = url; });
}
function makeThumb(img) {
  const c = mk(), k = 128 / Math.max(img.naturalWidth, img.naturalHeight);
  c.width = Math.max(1, Math.round(img.naturalWidth * k)); c.height = Math.max(1, Math.round(img.naturalHeight * k));
  c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
  return c.toDataURL("image/png");
}
// a pasted image has no name of its own; the paste time keeps a later session's auto-save from overwriting this one
function pasteStamp(d = new Date()) {
  const p = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`;
}
// Large images are processed anyway; the page only says what to expect (limits come from the server's /api/info).
function sizeNote(name, w, h) {
  const px = w * h, lim = (S.info && S.info.pixels) || { recommend: 1e7, warn: 2.5e7 }, mp = Math.round(px / 1e4);
  if (px > lim.warn)
    toast(`${name}：${w}×${h}，约 ${mp} 万像素，图很大。照常处理，但可能要几分钟（显存不够时一部分会改用 CPU），网页也会变卡；推荐先缩小到 ${lim.recommend / 1e4} 万像素以内（长边 3000–4000 左右）再处理，效果通常也更好`, "err", 12000);
  else if (px > lim.recommend)
    toast(`${name}：${w}×${h}，约 ${mp} 万像素，比推荐的 ${lim.recommend / 1e4} 万像素大，处理会慢一些。照常处理；图是放大过的话，先缩回原始尺寸效果更好`, "", 8000);
}
async function addFiles(list, pasted) {
  const files = [...list].filter(f => /^image\//.test(f.type) || /\.(png|jpe?g|jfif|webp|bmp|gif|tiff?|avif|tga)$/i.test(f.name));
  if (!files.length) return toast("没有可用的图片（PNG / JPEG / WebP / BMP / GIF / TIFF / AVIF）", "err");
  const stamp = pasteStamp();
  let first = null;
  for (const f of files) {
    // the server decodes every format (EXIF rotation, 16-bit, CMYK, TIFF...) and returns a PNG:
    // the page shows, blends and sends exactly these pixels, so the "original" always matches what was processed
    let blob, url, img, hasAlpha = false;
    try {
      const r = await api("/api/convert", { method: "POST", body: f });
      blob = await r.blob(); hasAlpha = r.headers.get("X-Alpha") === "1";
      url = URL.createObjectURL(blob); img = await loadImg(url);
    } catch (e) { if (url) URL.revokeObjectURL(url); toast(`${f.name || "图片"}：${e.message}`, "err", 6000); continue; }
    const w = img.naturalWidth, h = img.naturalHeight;
    sizeNote(f.name || "粘贴的图片", w, h);
    const id = nextId++;
    const name = pasted || !f.name || f.name === "image.png" ? `粘贴的图片-${stamp}-${id}.png` : f.name;
    const mask = mk(); mask.width = w; mask.height = h;
    { const mc = mask.getContext("2d", { willReadFrequently: true }); mc.fillStyle = "#000"; mc.fillRect(0, 0, w, h); }
    const it = { id, file: blob, hasAlpha, name, stem: name.replace(/\.[^.]+$/, ""), w, h, srcURL: url, srcImg: img, thumb: makeThumb(img),
      params: { ...S.params }, feather: S.feather, result: null, status: "queued", err: "",
      mask, hasMask: false, undo: [], redo: [], saved: "", saveTimer: 0 };
    S.items.push(it);
    first = first || it;
    enqueue(it);
  }
  renderStrip();
  if (first) select(first);
}
function removeItem(it) {
  if (S.running === it) { it.again = false; it.removed = true; cancelRun(it); }
  S.queue = S.queue.filter(x => x !== it);
  const i = S.items.indexOf(it);
  S.items.splice(i, 1);
  URL.revokeObjectURL(it.srcURL);
  if (it.result) URL.revokeObjectURL(it.result.url);
  if (S.cur === it) { const n = S.items[Math.min(i, S.items.length - 1)]; n ? select(n) : clearSelection(); }
  renderStrip();
}
function clearSelection() { S.cur = null; S.vp = null; setBrushMode(false); syncPanel(); render(); }

/* ---------------- strip ---------------- */
function renderStrip() {
  const box = $("#stripItems");
  box.textContent = "";
  for (const it of S.items) {
    const d = document.createElement("div");
    d.className = "sitem" + (it === S.cur ? " cur" : "");
    d.title = it.name;
    const img = document.createElement("img"); img.src = it.thumb; img.alt = it.name; d.appendChild(img);
    const b = document.createElement("span"); b.className = "sbadge";
    if (it.status === "running") { b.classList.add("run"); b.innerHTML = '<span class="spin"></span>'; }
    else if (it.status === "queued") { b.classList.add("wait"); b.textContent = S.queue.indexOf(it) + 1; b.title = "排队中"; }
    else if (it.status === "error") { b.classList.add("err"); b.textContent = "!"; b.title = it.err; }
    else if (it.result) { b.classList.add("ok"); b.textContent = "✓"; }
    if (b.className !== "sbadge") d.appendChild(b);
    if (it.hasMask) { const m = document.createElement("span"); m.className = "sbadge mask"; m.title = "已涂保护区"; m.innerHTML = '<svg class="i" style="width:11px;height:11px"><use href="#i-shield"/></svg>'; d.appendChild(m); }
    const x = document.createElement("button"); x.className = "sdel"; x.textContent = "×"; x.title = "移除";
    x.onclick = e => { e.stopPropagation(); removeItem(it); };
    d.appendChild(x);
    d.onclick = () => select(it);
    box.appendChild(d);
  }
  const done = S.items.filter(i => i.result).length;
  $("#stripNote").textContent = S.items.length > 1 ? `${done} / ${S.items.length} 张完成` : "";
}
function select(it) {
  if (S.cur === it) return;
  if (S.brushMode && S.cur) { endStroke(); endPaint(); }
  lassoFinish();  // keep an open outline on the image being left, like a brush stroke
  S.cur = it;
  imgB.src = it.srcURL;
  for (const c of [cvA, cvM, cvP]) fit2(c, it.w, it.h);
  syncBrushUI();
  composite();
  drawPaint();
  fit();
  syncPanel(); renderStrip();
}
function step(d) {
  if (!S.cur || S.items.length < 2) return;
  const i = (S.items.indexOf(S.cur) + d + S.items.length) % S.items.length;
  select(S.items[i]);
}
