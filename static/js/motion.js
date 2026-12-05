// BesPren motion helpers. Every animation in the app goes through here, so one setting controls them all:
//   Full    = movement, count-ups, shimmer, flips
//   Reduced = quick fades only (the default when your device asks for reduced motion)
//   Off     = nothing moves
// The look of each animation lives in static/css/motion.css.
const Motion = (() => {
  const root = typeof document !== "undefined" ? document.documentElement : null;
  const ROWS = ".task,.item,.cat,.cat-row,.tx,.line,.card-row,.file,.hrow,.note-editor";
  const prev = new Map();      // last number / percent shown for a key, so changes animate from the old value
  const seen = new Map();      // ids already on screen for a list, so only NEW items get the entrance
  let lastClick = { el: null, at: 0 };

  const mode = () => {
    const chosen = root && root.dataset.motion;
    if (chosen) return chosen;
    return typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches ? "reduced" : "full";
  };
  const moves = () => mode() === "full";
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  // Plays a leave animation on an element and resolves when it has finished (immediately when motion is off).
  function leave(el, cls = "leaving", ms = 280) {
    if (!el || !el.isConnected || mode() === "off") return Promise.resolve();
    el.style.setProperty("--h", el.offsetHeight + "px");
    el.classList.add(cls);
    return sleep(mode() === "reduced" ? 120 : ms);
  }

  // Which ids in this list are new since the last time we looked? The first look returns none.
  function track(key, ids) {
    const old = seen.get(key);
    seen.set(key, new Set(ids));
    return old ? new Set(ids.filter((id) => !old.has(id))) : new Set();
  }

  // Shows a number, counting from its previous value (or 0) to the new one.
  function count(el, value, { key, format = (n) => String(Math.round(n)), ms = 650 } = {}) {
    const from = key !== undefined && prev.has(key) ? prev.get(key) : 0;
    if (key !== undefined) prev.set(key, value);
    el.textContent = format(value);                       // the final value is always the real text
    if (!moves() || from === value || typeof requestAnimationFrame === "undefined") return el;
    const start = performance.now();
    const tick = (now) => {
      const t = Math.min(1, (now - start) / ms);
      el.textContent = format(t < 1 ? from + (value - from) * (1 - Math.pow(1 - t, 3)) : value);
      if (t < 1 && el.isConnected) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
    return el;
  }

  // Grows a progress bar from its previous width; pulses once when it crosses 100%.
  function bar(fill, percent, key) {
    const from = prev.has(key) ? prev.get(key) : 0;
    prev.set(key, percent);
    const target = Math.min(100, percent);
    if (!moves() || typeof requestAnimationFrame === "undefined") { fill.style.width = target + "%"; return fill; }
    fill.style.width = Math.min(100, from) + "%";
    requestAnimationFrame(() => requestAnimationFrame(() => { fill.style.width = target + "%"; }));
    if (from <= 100 && percent > 100) fill.classList.add("pulse-once");
    return fill;
  }

  // Replays the view-change entrance on a container.
  function show(el) {
    if (!el || mode() === "off") return;
    el.classList.remove("view-enter");
    void el.offsetWidth;
    el.classList.add("view-enter");
    setTimeout(() => el.classList.remove("view-enter"), 500);
  }

  // Staggered entrance for a group of elements (used when Home opens).
  function stagger(container, selector) {
    if (!moves()) return;
    container.querySelectorAll(selector).forEach((n, i) => n.style.setProperty("--i", Math.min(i, 8)));
    container.classList.add("stagger");
    setTimeout(() => container.classList.remove("stagger"), 1100);
  }

  function skeleton(container, count = 3) {
    if (container.children.length) return;
    for (let i = 0; i < count; i++) {
      const block = document.createElement("div");
      block.className = "skeleton";
      block.setAttribute("aria-hidden", "true");
      container.append(block);
    }
  }

  function typing() {
    const box = document.createElement("div");
    box.className = "typing";
    box.setAttribute("aria-label", "Assistant is typing");
    for (let i = 0; i < 3; i++) box.append(document.createElement("span"));
    return box;
  }

  function check() {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("class", "check");
    svg.setAttribute("aria-hidden", "true");
    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", "M5 12.5l4.5 4.5L19 7.5");
    svg.append(path);
    return svg;
  }

  // Deleting: the row you clicked in leaves before the list refreshes (called from api() on DELETE).
  function afterDelete() {
    const t = lastClick;
    lastClick = { el: null, at: 0 };
    return t.el && Date.now() - t.at < 30000 ? leave(t.el) : Promise.resolve();
  }

  if (typeof document !== "undefined") {
    document.addEventListener("click", (e) => {
      lastClick = { el: e.target.closest ? e.target.closest(ROWS) : null, at: Date.now() };
    }, true);
  }

  const api = { mode, moves, leave, track, count, bar, show, stagger, skeleton, typing, check, afterDelete, sleep };
  if (typeof module !== "undefined") module.exports = api;
  return api;
})();
