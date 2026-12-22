"use strict";

/* ---------------- theme ---------------- */
const THEMES = [["system", "跟随系统", "#i-auto"], ["light", "浅色", "#i-sun"], ["dark", "深色", "#i-moon"]];
let theme = recall("theme", "system");
function applyTheme() {
  const t = THEMES.find(x => x[0] === theme) || THEMES[0];
  if (theme === "system") delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = theme;
  $("#themeLabel").textContent = t[1];
  $("#themeIcon").setAttribute("href", t[2]);
  if (S.cur) drawOverlay(S.cur);
}
$("#themeBtn").onclick = () => { theme = THEMES[(THEMES.findIndex(x => x[0] === theme) + 1) % 3][0]; store("theme", theme); applyTheme(); };
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => S.cur && drawOverlay(S.cur));
applyTheme();
