"use strict";
const TOKEN = document.querySelector('meta[name="ad-token"]').content;
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const PRESETS = {
  gentle: { down: 80, l0: 0.0006, name: "轻柔", hint: "去噪最轻，留住最多细节和淡阴影。" },
  recommended: { down: 60, l0: 0.001, name: "推荐", hint: "去噪和细节平衡，适合大多数二次元图。" },
  strong: { down: 45, l0: 0.0018, name: "强力", hint: "纹理去得最干净，淡渐变和细节也损失最多。" },
};
const store = (k, v) => { try { localStorage.setItem("ad." + k, JSON.stringify(v)); } catch {} };
const recall = (k, d) => { try { const v = JSON.parse(localStorage.getItem("ad." + k)); return v ?? d; } catch { return d; } };
const fmtL0 = v => (+v).toFixed(4).replace(/0+$/, "").replace(/\.$/, ".0");
const same = (a, b) => a && b && a.down === b.down && Math.abs(a.l0 - b.l0) < 1e-9;
const sleep = ms => new Promise(r => setTimeout(r, ms));

// brush settings start from these on every launch (user choice); changes last for the session
const BRUSH_DEFAULTS = { brush: 14, mix: 90, feather: 10 };
const S = {
  items: [], cur: null, queue: [], running: null, info: {},
  view: "cmp", base: "orig", split: 0.5, vp: null, lastFit: null,
  brushMode: false, tool: "brush", eyeMode: recall("eyeMode", "auto"), flash: false, painting: false, overlayWhich: "all", overlayFor: null,
  peekOrig: false, peekMask: false, flashAll: false, space: false, spaceMode: "", sizeAt: null,
  brush: BRUSH_DEFAULTS.brush, params: recall("params", { down: 60, l0: 0.001 }),
  mix: BRUSH_DEFAULTS.mix, feather: BRUSH_DEFAULTS.feather, toldBrush: recall("toldBrush", false),
  // which layer the eraser works on: "mask" after the protect brush / lasso, "paint" after the colour brush (like PS)
  layer: "mask", pickHeld: false,
  P: { color: recall("pColor", "#2a2a2e"), size: 6, hard: 80, opac: 100, pixel: false },  // the colour brush
};
let nextId = 1;
const stage = $("#stage"), imgB = $("#imgB"), cvA = $("#cvA"), cvM = $("#cvM"), cvP = $("#cvP");
const mk = () => document.createElement("canvas");
const featherC = mk(), tmpC = mk(), dilC = mk(), greyC = mk();
const strokeC = mk(), strokeFeatherC = mk();  // the stroke being painted now, for its own tint
const g2 = (c, read) => c.getContext("2d", read ? { willReadFrequently: true } : undefined);
function fit2(c, w, h) { if (c.width !== w || c.height !== h) { c.width = w; c.height = h; } }

const MB = n => (n / 2 ** 20).toFixed(n < 10 * 2 ** 20 ? 1 : 0) + " MB";
async function api(path, opts = {}) {
  const max = (S.info && S.info.max_bytes) || 80 * 2 ** 20, body = opts.body;
  if (body instanceof Blob && body.size > max)  // the server would refuse it anyway: say so without sending 80+ MB
    throw new Error(`这张图 ${MB(body.size)}，超过工具 ${MB(max)} 的上限，请先压缩或裁小再试`);
  let r;
  try {
    r = await fetch(path, { ...opts, headers: { "X-Token": TOKEN, ...(opts.headers || {}) } });
  } catch (e) {
    if (e.name === "AbortError") throw e;
    // "Failed to fetch" means either the tool is gone or the upload broke off: ask the tool which one it is
    const alive = await fetch("/api/info", { cache: "no-store" }).then(x => x.ok, () => false);
    throw new Error(alive ? "上传中断了，可能是图片太大或网络被打断，请重试" : "连不上去噪工具：它可能已经关掉了，请重新双击「去噪工具」启动，再刷新这个页面");
  }
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).error || m; } catch {} throw new Error(m); }
  return r;
}
const shortDev = d => (d || "").replace(/^NVIDIA\s+/, "").replace(/^GeForce\s+/, "");
fetch("/api/info").then(r => r.json()).then(j => {
  S.info = j;
  $("#devName").textContent = "本机处理 · " + (j.device === "CPU" ? "CPU" : shortDev(j.device));
  $("#devChip").hidden = false;
  if (j.gpu_note) {  // a GPU is there but this torch build can't run on it: say so instead of a raw CUDA error
    $("#devChip").title = j.gpu_note;
    toast(j.gpu_note, "err", 12000);
  }
  syncPanel();
}).catch(() => {});

/* ---------------- toasts & dialogs ---------------- */
function toast(msg, kind = "", ms = 4200) {
  const t = document.createElement("div");
  t.className = "toast " + kind;
  t.innerHTML = "<span></span><button aria-label='关闭'>×</button>";
  t.firstChild.textContent = msg;
  t.lastChild.onclick = () => t.remove();
  $("#toasts").appendChild(t);
  setTimeout(() => t.remove(), ms);
}
$("#helpBtn").onclick = () => $("#helpDlg").showModal();
$("#helpClose").onclick = () => $("#helpDlg").close();
$("#quitBtn").onclick = () => $("#quitDlg").showModal();
$("#quitNo").onclick = () => $("#quitDlg").close();
$("#quitYes").onclick = async () => {
  $("#quitDlg").close();
  try { await api("/api/quit", { method: "POST" }); } catch {}
  const d = document.createElement("div"); d.className = "ended"; d.textContent = "去噪工具已结束，可以关闭这个页面了。"; document.body.appendChild(d);
};
for (const d of $$("dialog")) d.addEventListener("click", e => { if (e.target === d) d.close(); });
