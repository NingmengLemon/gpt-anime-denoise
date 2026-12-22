"use strict";

/* ---------------- pointer ---------------- */
let drag = null, cursorPt = null;
const onUI = e => !!(e.target && e.target.closest && e.target.closest(".floatbar"));  // toolbar inside the stage
const toImg = (e, r) => [(e.clientX - r.left - S.vp.x) / S.vp.s, (e.clientY - r.top - S.vp.y) / S.vp.s];
function updateCursor() {
  const b = $("#brushCur");
  const pt = S.spaceMode === "size" ? S.sizeAt : cursorPt;
  const pick = picking();
  stage.classList.toggle("picking", !!(S.cur && S.vp && !S.space && pick));
  stage.classList.toggle("paint", !!(S.cur && S.vp && S.brushMode && !S.space && S.tool !== "lasso" && !pick));
  if (!pick || !pt || !S.vp) showLoupe(null);
  else showLoupe(pt, sampleAt([(pt[0] - S.vp.x) / S.vp.s, (pt[1] - S.vp.y) / S.vp.s], pt[0]));
  if (!S.brushMode || S.tool === "lasso" || pick || !S.vp || !pt || (drag && drag.t === "pan") || (S.space && S.spaceMode !== "size")) { b.hidden = true; return; }
  const paint = S.layer === "paint";
  const d = Math.max(paint ? 4 : 0, curSize() * S.vp.s);
  b.hidden = false; b.style.width = b.style.height = d + "px";
  b.style.left = pt[0] + "px"; b.style.top = pt[1] + "px";
  b.classList.toggle("pc", paint);  // a centre dot: small colour brushes stay easy to aim
  b.style.borderRadius = paint && S.P.pixel ? "2px" : "";
  b.style.background = S.tool === "erase" || paint ? "none" : `rgba(${maskRGB()}, ${(0.32 * S.mix / 100).toFixed(3)})`;
}
stage.addEventListener("contextmenu", e => e.preventDefault());
stage.addEventListener("pointerdown", e => {
  if (!S.cur || !S.vp || onUI(e)) return;
  const r = stage.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top;
  const divOn = !$("#div").hidden, dx = px - S.split * r.width;
  const onKnob = divOn && Math.hypot(dx, py - r.height / 2) < 22, onLine = divOn && Math.abs(dx) < 9;
  stage.setPointerCapture(e.pointerId);
  if (e.button === 1 || S.space) { drag = { t: "pan", x: e.clientX, y: e.clientY }; if (S.space) { S.spaceMode = "pan"; $("#sizeTip").hidden = true; } }
  else if (e.button === 0 && (onKnob || (onLine && !S.brushMode))) drag = { t: "split" };
  else if (S.brushMode && S.tool === "lasso" && (e.button === 0 || e.button === 2)) lassoDown(toImg(e, r), e);
  else if (S.brushMode && S.layer === "paint" && (e.button === 0 || e.button === 2)) {
    S.pickHeld = e.altKey || e.ctrlKey;
    if (picking() && e.button === 0) { drag = { t: "pick" }; setPaintColor(sampleAt(toImg(e, r), px)); }
    else { drag = { t: "pstroke" }; beginPaint(toImg(e, r), e.button === 2 || S.tool === "erase", e.shiftKey); }
  }
  else if (S.brushMode && (e.button === 0 || e.button === 2)) {
    strokeTool = e.button === 2 ? "erase" : S.tool;
    pushUndo(S.cur); S.painting = true; drag = { t: "paint" };
    lastPt = e.shiftKey && S.cur.lastMaskPt ? S.cur.lastMaskPt : null;  // Shift+click: straight line from the last stroke
    fit2(strokeC, S.cur.w, S.cur.h); { const sc = g2(strokeC); sc.fillStyle = "#000"; sc.fillRect(0, 0, S.cur.w, S.cur.h); }
    clearTimeout(flashTimer); S.flash = false;
    strokeTo(toImg(e, r)); render();
  } else if (e.button === 0) drag = { t: "pan", x: e.clientX, y: e.clientY };
  if (drag && drag.t === "pan") stage.classList.add("panning");
  updateCursor();
});
stage.addEventListener("pointermove", e => {
  const r = stage.getBoundingClientRect();
  if (S.brushMode && S.tool === "paint" && !drag) S.pickHeld = e.altKey || e.ctrlKey;  // keys pressed outside the window
  cursorPt = !drag && onUI(e) ? null : [e.clientX - r.left, e.clientY - r.top]; updateCursor();  // no brush circle over the toolbar
  if (L.on && !drag && S.vp) lassoMove(toImg(e, r));  // also under the tool bar: it covers the top of a fitted picture
  if (!drag) return;
  if (drag.t === "split") { S.split = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)); render(); }
  else if (drag.t === "paint") strokeTo(toImg(e, r));
  else if (drag.t === "pstroke") paintTo(toImg(e, r));
  else if (drag.t === "pick") setPaintColor(sampleAt(toImg(e, r), e.clientX - r.left));
  else { S.vp.x += e.clientX - drag.x; S.vp.y += e.clientY - drag.y; drag.x = e.clientX; drag.y = e.clientY; render(); }
});
function pointerEnd() {
  if (drag && drag.t === "paint") endStroke();
  if (drag && drag.t === "pstroke") endPaint();
  drag = null; stage.classList.remove("panning"); render(); updateCursor();
}
stage.addEventListener("pointerup", pointerEnd);
stage.addEventListener("pointercancel", pointerEnd);
stage.addEventListener("pointerleave", () => { cursorPt = null; updateCursor(); });

/* ---------------- keyboard ---------------- */
// With a Chinese IME on, letter keys arrive as "Process" and [ ] as 【 】: read the physical key instead
function keyOf(e) {
  if (e.key && e.key !== "Process" && e.key !== "Unidentified") return ({ "【": "[", "】": "]", "{": "[", "}": "]" })[e.key] || e.key.toLowerCase();
  const c = e.code || "";
  return /^Key[A-Z]$/.test(c) ? c.slice(3).toLowerCase() : /^(Digit|Numpad)\d$/.test(c) ? c.slice(-1)
    : ({ BracketLeft: "[", BracketRight: "]", Space: " ", Escape: "escape", Enter: "enter", Backspace: "backspace" })[c] || "";
}
addEventListener("keydown", e => {
  if ($("#helpDlg").open || $("#quitDlg").open) return;
  const k = keyOf(e), el = e.target;
  const typing = (el.tagName === "INPUT" && el.type !== "range" && el.type !== "color") || el.tagName === "TEXTAREA";
  if (e.key === "Alt" || e.key === "Control") {  // held with the colour brush: eyedropper
    if (S.brushMode && S.tool === "paint") {
      if (e.key === "Alt") e.preventDefault();  // otherwise Windows moves focus to the browser menu on release
      if (!S.pickHeld) { S.pickHeld = true; updateCursor(); }
    }
    return;
  }
  if (e.ctrlKey || e.metaKey) {
    if (k === "o") { e.preventDefault(); pick(); }
    else if (k === "s") { e.preventDefault(); download(); }
    else if (k === "enter") { e.preventDefault(); if (S.cur) enqueue(S.cur, true); }
    else if (k === "z" && !typing) { e.preventDefault(); e.shiftKey ? redo() : undo(); }
    else if (k === "y" && !typing) { e.preventDefault(); redo(); }
    else if (k === "i" && e.shiftKey && !typing) { e.preventDefault(); invertMask(); }  // PS: inverse selection
    else if (k === "0") { e.preventDefault(); fit(); }  // PS: fit on screen
    else if (k === "1") { e.preventDefault(); zoomAt(1, null, null, true); }  // PS: 100%
    else if (k === "=" || k === "+" || e.code === "NumpadAdd") { e.preventDefault(); zoomAt(1.25); }  // instead of the browser's page zoom
    else if (k === "-" || e.code === "NumpadSubtract") { e.preventDefault(); zoomAt(0.8); }
    return;
  }
  if (typing || e.altKey) return;
  if ((k === "[" || k === "]") && S.cur) {  // [ ] size; Shift+[ ] hardness (PS)
    e.preventDefault();
    const up = k === "]";
    if (e.shiftKey) { if (S.layer === "paint" && !S.P.pixel) setHardness(S.P.hard + (up ? 25 : -25)); }
    else { const v = curSize(); setBrushSize(up ? Math.max(v + 1, v * 1.2) : Math.min(v - 1, v / 1.2), true); }
    return;
  }
  if (/^\d$/.test(k) && S.cur && S.brushMode && S.layer === "paint") {  // PS: number keys = opacity
    e.preventDefault(); opacityKey(k);
    return;
  }
  if (k === " ") { e.preventDefault(); if (!S.space) { S.space = true; S.spaceMode = "idle"; render(); updateCursor(); } return; }
  if (e.key === "?") { $("#helpDlg").showModal(); return; }
  if (!S.cur) return;
  const onRange = el.tagName === "INPUT";
  const act = {
    "1": () => { S.view = "cmp"; render(); }, "2": () => { S.view = "before"; render(); }, "3": () => { S.view = "after"; render(); },
    x: () => { if (e.repeat || !S.cur.result) return; S.view = S.view === "after" ? "before" : "after"; render(); },
    z: () => { if (!e.repeat) { S.peekOrig = true; render(); } },
    m: () => { if (!e.repeat) { S.peekMask = true; render(); } },
    // B toggles: enter painting; in painting with the eraser -> back to brush; with the brush -> finish
    b: () => { if (e.repeat) return; if (!S.brushMode) setBrushMode(true, "brush"); else if (S.tool !== "brush") setBrushMode(true, "brush"); else setBrushMode(false); },
    e: () => setBrushMode(true, "erase"),  // erases the layer in use: the protected area, or the colour after P
    // P toggles the colour brush the same way
    p: () => { if (e.repeat) return; if (!S.brushMode || S.tool !== "paint") setBrushMode(true, "paint"); else setBrushMode(false); },
    // L toggles the lasso (an open outline is closed and kept); Esc leaves the brush or the lasso (an open outline is dropped)
    l: () => { if (!e.repeat) S.brushMode && S.tool === "lasso" ? setBrushMode(false) : setBrushMode(true, "lasso"); },
    i: () => { if (!e.repeat) invertMask(); },
    a: () => { if (!e.repeat) autoSelect(); },
    ...(L.on && {  // only while an outline is open, so Enter still presses a focused button otherwise
      enter: () => lassoClose(false),
      backspace: lassoBack,
      delete: lassoBack,
    }),
    escape: () => { lassoCancel(); setBrushMode(false); },
    f: fit, "0": () => zoomAt(1, null, null, true),
    arrowleft: () => !onRange && step(-1), arrowright: () => !onRange && step(1),
  }[k];
  if (act) { if (!(onRange && k.startsWith("arrow"))) e.preventDefault(); act(); }
});
addEventListener("keyup", e => {
  const k = keyOf(e);
  if ((e.key === "Alt" || e.key === "Control") && S.pickHeld) {
    if (e.key === "Alt") e.preventDefault();
    S.pickHeld = false; updateCursor();
  }
  if (k === " ") { S.space = false; S.spaceMode = ""; $("#sizeTip").hidden = true; render(); updateCursor(); }
  if (k === "z" && S.peekOrig) { S.peekOrig = false; render(); }
  if (k === "m" && S.peekMask) { S.peekMask = false; render(); }
});
addEventListener("blur", () => { S.space = S.peekOrig = S.peekMask = S.pickHeld = false; S.spaceMode = ""; $("#sizeTip").hidden = true; render(); updateCursor(); });
