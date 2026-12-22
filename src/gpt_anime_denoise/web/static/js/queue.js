"use strict";

/* ---------------- queue & denoise ---------------- */
function enqueue(it, force) {
  if (S.running === it) {
    // the running job was started with other parameters: stop it now and start over with the new ones
    if (force || !same(it.params, it.runParams)) { it.again = true; cancelRun(it); }
    return;
  }
  if (!force && it.result && same(it.params, it.result.params)) return;
  if (!S.queue.includes(it)) S.queue.push(it);
  it.status = it.result ? it.status : "queued";
  renderStrip(); syncPanel(); pump();
}
function cancelRun(it) {
  if (!it.ctrl) return;
  it.ctrl.abort();
  api(`/api/cancel?job=${it.job}`, { method: "POST" }).catch(() => {});
}
async function pump() {
  if (S.running) return;
  const it = S.queue.shift();
  if (!it) return;
  S.running = it;
  await runItem(it);
  S.running = null;
  if (it.again && !it.removed) { it.again = false; S.queue.unshift(it); it.status = it.result ? it.status : "queued"; }
  pump();
}
let progTimer = 0;
function startProgress(it, t0) {
  clearInterval(progTimer);
  progTimer = setInterval(async () => {
    const s = (performance.now() - t0) / 1000;
    it.elapsedLive = s;
    if (S.cur === it) {
      $("#prog").hidden = s < 0.3;
      $("#progTime").textContent = s.toFixed(1) + " 秒";
      if (s > 0.3) { try { const p = await (await fetch("/api/progress")).json(); if (p.stage) $("#progText").textContent = p.stage; } catch {} }
      syncStatus();
    } else $("#prog").hidden = true;
  }, 150);
}
function stopProgress() { clearInterval(progTimer); $("#prog").hidden = true; $("#progText").textContent = "去噪中"; }
async function runItem(it) {
  const p = { ...it.params };
  it.runParams = p;
  it.job = (crypto.randomUUID ? crypto.randomUUID() : String(Math.random())).replace(/-/g, "");
  it.ctrl = new AbortController();
  it.status = "running"; it.err = "";
  renderStrip(); syncPanel(); render();
  const t0 = performance.now();
  startProgress(it, t0);
  try {
    const r = await api(`/api/denoise?down=${p.down / 100}&l0=${p.l0}&job=${it.job}`, { method: "POST", body: it.file, signal: it.ctrl.signal });
    const blob = await r.blob();
    const url = URL.createObjectURL(blob);
    const img = await loadImg(url);
    if (it.removed) { URL.revokeObjectURL(url); return; }
    if (it.result) URL.revokeObjectURL(it.result.url);
    it.result = { img, url, blob, params: p, elapsed: +r.headers.get("X-Elapsed"), cached: r.headers.get("X-SR-Cached") === "1", device: r.headers.get("X-Device") };
    it.hasAlpha = r.headers.get("X-Alpha") === "1";
    it.status = "done";
    if (S.cur === it) composite();
    scheduleSave(it, 0);
    if (!S.toldBrush) { S.toldBrush = true; store("toldBrush", true); toast("去噪完成。若有细节被抹掉，可以用「保护笔刷」把它涂回来。", "", 6500); }
  } catch (e) {
    if (e.name === "AbortError" || it.ctrl.signal.aborted) {
      it.status = it.result ? "done" : "queued";  // stopped on purpose: no error, the re-run follows
    } else {
      it.status = it.result ? "done" : "error"; it.err = e.message;
      toast(`${it.name}：${e.message}`, "err", 7000);
    }
  } finally {
    it.ctrl = null; it.runParams = null;
    stopProgress();
    renderStrip(); syncPanel(); render();
  }
}
