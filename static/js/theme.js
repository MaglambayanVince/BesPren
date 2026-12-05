// Applies the saved theme as early as possible (loaded in <head>, so there is no flash of the wrong colors).
// A theme is {preset: "campus" | "notebook" | ... | "custom", colors: {...}} (colors only for "custom").
(function () {
  var root = typeof document !== "undefined" ? document.documentElement : null;

  // id, display name, and three swatch colors (page, main color, highlight). Real values live in themes.css.
  var PRESETS = [
    { id: "campus", name: "Bright campus", swatch: ["#EAF1F8", "#14213D", "#FFE08A"] },
    { id: "notebook", name: "Notebook", swatch: ["#F6F7F9", "#2F4B8A", "#FFE566"] },
    { id: "focus", name: "Focus dark", swatch: ["#0E131A", "#4FD1C5", "#FFB86B"] },
    { id: "forest", name: "Forest", swatch: ["#EEF3EC", "#1F5A3A", "#F6E27A"] },
    { id: "sunset", name: "Sunset", swatch: ["#FDEFE9", "#C2410C", "#FFD166"] },
    { id: "berry", name: "Berry", swatch: ["#F3EEFA", "#5B3FD1", "#FFC2DD"] },
    { id: "contrast", name: "High contrast", swatch: ["#FFFFFF", "#000000", "#FFEB3B"] },
  ];
  var CUSTOM_VARS = ["--paper", "--card", "--ink", "--muted", "--primary", "--on-primary", "--primary-hover", "--accent",
    "--mark", "--on-mark", "--rule", "--field", "--soft", "--tint", "--danger", "--good", "--warn", "--hero", "--on-hero", "--hero-ring"];

  function rgb(hex) {
    var n = parseInt(hex.slice(1), 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }
  function luminance(hex) {
    var c = rgb(hex).map(function (v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
  }
  function contrast(a, b) {
    var x = luminance(a), y = luminance(b);
    return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
  }
  function readableOn(bg) { return contrast("#FFFFFF", bg) >= contrast("#111111", bg) ? "#FFFFFF" : "#111111"; }
  var mix = function (a, pct, b) { return "color-mix(in srgb, " + a + " " + pct + "%, " + b + ")"; };

  // From six picked colors, work out every other variable so a custom theme stays readable and consistent.
  function customVars(c) {
    var dark = luminance(c.bg) < 0.25;
    return {
      "--paper": c.bg, "--card": c.card, "--ink": c.text,
      "--muted": mix(c.text, 78, c.card), "--rule": mix(c.text, 14, c.card), "--field": mix(c.text, 50, c.card),
      "--soft": mix(c.text, 9, c.card), "--tint": mix(c.accent, 10, c.card),
      "--primary": c.primary, "--on-primary": readableOn(c.primary), "--primary-hover": mix(c.primary, 80, dark ? "#FFFFFF" : "#000000"),
      "--accent": c.accent, "--mark": c.mark, "--on-mark": readableOn(c.mark),
      "--hero": c.primary, "--on-hero": readableOn(c.primary), "--hero-ring": mix(readableOn(c.primary), 22, c.primary),
      "--danger": dark ? "#FF8A80" : "#B3261E", "--good": dark ? "#6EE7A0" : "#1E6B3A", "--warn": dark ? "#FFB86B" : "#D9A400",
    };
  }

  function applyTheme(t) {
    if (!root) return;
    CUSTOM_VARS.forEach(function (v) { root.style.removeProperty(v); });
    root.style.colorScheme = "";
    var m = t && t.motion;                           // "full" | "reduced" | "off" (anything else = follow the device)
    if (m === "full" || m === "reduced" || m === "off") root.setAttribute("data-motion", m); else root.removeAttribute("data-motion");
    var id = t && t.preset;
    if (id === "custom" && t.colors) {
      root.setAttribute("data-theme", "custom");
      var vars = customVars(t.colors);
      Object.keys(vars).forEach(function (k) { root.style.setProperty(k, vars[k]); });
      root.style.colorScheme = luminance(t.colors.bg) < 0.25 ? "dark" : "light";
    } else if (id && id !== "campus" && PRESETS.some(function (p) { return p.id === id; })) {
      root.setAttribute("data-theme", id);
    } else {
      root.removeAttribute("data-theme");
    }
    syncChrome();
  }

  // Colors the phone's status bar / browser chrome to match the theme.
  function syncChrome() {
    var meta = document.querySelector('meta[name="theme-color"]');
    if (!meta) return;
    var c = getComputedStyle(root).getPropertyValue("--card").trim();
    if (c) meta.setAttribute("content", c);
  }

  var api = { PRESETS: PRESETS, applyTheme: applyTheme, contrast: contrast, readableOn: readableOn, customVars: customVars, luminance: luminance };
  if (typeof window !== "undefined") window.StudyTheme = api;
  if (typeof module !== "undefined") module.exports = api;

  if (root) {
    var saved = window.__theme;                      // the account's theme, written into the page by the server
    if (!saved) { try { saved = JSON.parse(localStorage.getItem("sh-theme")); } catch (e) { saved = null; } }
    applyTheme(saved);
  }
})();
