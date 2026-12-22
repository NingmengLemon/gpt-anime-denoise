  // apply the saved theme before first paint
  try { const t = JSON.parse(localStorage.getItem("ad.theme")); if (t === "light" || t === "dark") document.documentElement.dataset.theme = t; } catch {}
