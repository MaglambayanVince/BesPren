// The Theme menu in the top bar: preset swatches plus a custom color builder.
const COLOR_FIELDS = [
  ["primary", "Buttons & banner", "--primary"], ["accent", "Links & bars", "--accent"], ["mark", "Highlight", "--mark"],
  ["bg", "Page background", "--paper"], ["card", "Cards", "--card"], ["text", "Text", "--ink"],
];
const themeState = { current: null, saveTimer: null };

function currentHex(cssVar) {
  const probe = document.createElement("span");
  probe.style.color = `var(${cssVar})`;
  document.body.append(probe);
  const [r, g, b] = getComputedStyle(probe).color.match(/\d+(\.\d+)?/g).slice(0, 3).map(Number);
  probe.remove();
  return "#" + [r, g, b].map((v) => Math.round(v).toString(16).padStart(2, "0")).join("").toUpperCase();
}

function saveTheme(choice, immediate = false) {
  const theme = { ...choice };
  if (themeState.motion) theme.motion = themeState.motion; else delete theme.motion;
  themeState.current = theme;
  window.StudyTheme.applyTheme(theme);
  try { localStorage.setItem("sh-theme", JSON.stringify(theme)); } catch (e) { /* storage unavailable */ }
  clearTimeout(themeState.saveTimer);
  const send = () => fetch("/api/settings/theme", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(theme) }).catch(() => {});
  if (immediate) send(); else themeState.saveTimer = setTimeout(send, 500);
}

function renderThemePanel() {
  const T = window.StudyTheme;
  const active = (themeState.current && themeState.current.preset) || "campus";
  const panel = $("#theme-panel");

  const swatches = el("div", { class: "swatches" }, ...T.PRESETS.map((p) =>
    el("button", { type: "button", class: "swatch", "aria-pressed": String(active === p.id),
      onclick: () => { saveTheme({ preset: p.id }, true); renderThemePanel(); } },
      el("span", { class: "dots", "aria-hidden": "true" }, ...p.swatch.map((c) => el("i", { style: `background:${c}` }))), p.name)));

  const colors = (themeState.current && themeState.current.colors) || null;
  const inputs = {};
  const note = el("p", { class: "theme-note", role: "status" });
  const grid = el("div", { class: "custom-grid" }, ...COLOR_FIELDS.map(([key, label, cssVar]) => {
    inputs[key] = el("input", { type: "color", value: colors ? colors[key] : currentHex(cssVar), "aria-label": label });
    inputs[key].addEventListener("input", update);
    return el("label", {}, label, inputs[key]);
  }));

  function update() {
    const c = Object.fromEntries(Object.keys(inputs).map((k) => [k, inputs[k].value.toUpperCase()]));
    saveTheme({ preset: "custom", colors: c });
    const warnings = [];
    if (T.contrast(c.text, c.bg) < 4.5) warnings.push("Text on the page background is hard to read.");
    if (T.contrast(c.text, c.card) < 4.5) warnings.push("Text on cards is hard to read.");
    if (T.contrast(c.accent, c.card) < 3) warnings.push("Links and bars are faint on cards.");
    note.className = "theme-note" + (warnings.length ? " warn" : "");
    note.textContent = warnings.length ? warnings.join(" ") + " Try a bigger difference between the two colors." : "Looks readable.";
    swatches.querySelectorAll(".swatch").forEach((b) => b.setAttribute("aria-pressed", "false"));
  }

  const motionRow = el("div", { class: "swatches" }, ...[[null, "Auto"], ["full", "Full"], ["reduced", "Reduced"], ["off", "Off"]].map(([m, label]) =>
    el("button", { type: "button", class: "swatch", "aria-pressed": String((themeState.motion || null) === m),
      onclick: () => { themeState.motion = m; saveTheme(themeState.current || { preset: "campus" }, true); renderThemePanel(); } }, label)));

  panel.replaceChildren(
    el("h3", {}, "Color themes"), swatches,
    el("h3", {}, "Make your own"), grid, note,
    el("h3", { style: "margin-top:1rem" }, "Animations"), motionRow,
    el("p", { class: "theme-note" }, "Auto follows your device's reduce-motion setting. Reduced uses quick fades only. Off turns every animation off."),
    el("p", { class: "theme-note" }, "Your choices are saved to your account."));
  if (active === "custom") update();
}

document.addEventListener("click", (e) => {
  const menu = $("#theme-menu");
  if (menu.open && !menu.contains(e.target)) menu.open = false;
});
$("#theme-menu").addEventListener("toggle", () => { if ($("#theme-menu").open) renderThemePanel(); });
themeState.motion = null;
themeState.current = window.__theme || (() => { try { return JSON.parse(localStorage.getItem("sh-theme")); } catch (e) { return null; } })();
themeState.motion = (themeState.current && themeState.current.motion) || null;
