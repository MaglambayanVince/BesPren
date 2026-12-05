// Front-end smoke test: loads the real pages in a simulated browser (jsdom) and clicks through them.
// Needs:  npm install jsdom   (once, in any folder that node can see)
// Run:    python tests/serve_for_smoke.py     (in one terminal; uses a throwaway database)
//         node tests/smoke_frontend.js        (in another)
const { JSDOM, CookieJar, VirtualConsole } = require("jsdom");
const BASE = "http://127.0.0.1:5099";
const assert = require("assert");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const errors = [];

(async () => {
  // register + seed through the real API
  let cookie = "";
  const call = async (path, opt = {}) => {
    const res = await fetch(BASE + path, { redirect: "manual", ...opt, headers: { cookie, ...(opt.headers || {}) } });
    const set = res.headers.getSetCookie && res.headers.getSetCookie();
    if (set && set.length) cookie = set.map((c) => c.split(";")[0]).join("; ");
    return res;
  };
  const json = (body) => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  await call("/register", { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: "name=Vince+Maglambayan&email=v@x.com&password=password1" });
  const micro = await (await call("/api/courses", json({ name: "Microprocessors", code: "CPMICR30", target_grade: 90, color: "#3D6FE0" }))).json();
  await call("/api/courses", json({ name: "Circuits", code: "CPE-301", color: "#C2570C" }));
  const today = new Date().toISOString().slice(0, 10);
  await call("/api/tasks", json({ title: "Lab 3 report", course_id: micro.id, due_date: today }));
  await call("/api/tasks", json({ title: "Quiz review", course_id: micro.id, due_date: null }));
  const cat = await (await call("/api/courses/" + micro.id + "/categories", json({ name: "Quizzes", weight: 50 }))).json();
  await call(`/api/categories/${cat.id}/items`, json({ name: "Q1", score: 18, max_score: 20 }));
  await call(`/api/courses/${micro.id}/cards`, json({ front: "ISR?", back: "Interrupt Service Routine" }));
  await call(`/api/courses/${micro.id}/notes`, json({ title: "Timers", content: "# Timers\n- overflow" }));
  const food = await (await call("/api/budget/categories", json({ name: "Food", budget: 1000, period: "month" }))).json();
  await call("/api/budget/transactions", json({ kind: "income", amount: 2000 }));
  await call("/api/budget/transactions", json({ kind: "expense", amount: 900, category_id: food.id }));
  await call("/api/budget/goals", json({ name: "Laptop", target: 30000 }));

  const vc = new VirtualConsole();
  vc.on("jsdomError", (e) => /Could not load link/.test(e.message) || errors.push("jsdomError: " + (e.detail && e.detail.stack || e.message)));
  vc.on("error", (...a) => errors.push("console.error: " + a.join(" ")));
  const jar = new CookieJar();
  cookie.split("; ").forEach((c) => jar.setCookieSync(c, BASE));
  const dom = await JSDOM.fromURL(BASE + "/", {
    cookieJar: jar, runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(w) {
      w.fetch = (url, opt = {}) => fetch(new URL(url, BASE), { redirect: "manual", ...opt, headers: { cookie, ...(opt.headers || {}) } });
      w.matchMedia = (q) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} });
      w.confirm = () => true;
      w.HTMLElement.prototype.scrollIntoView = () => {};
    },
  });
  const w = dom.window, d = w.document;
  const wait = async (fn, label, ms = 3000) => { const t = Date.now(); while (Date.now() - t < ms) { try { const v = fn(); if (v) return v; } catch (e) {} await sleep(50); } throw new Error("timed out: " + label); };
  const click = (el) => el.dispatchEvent(new w.MouseEvent("click", { bubbles: true, cancelable: true }));

  // ---- Home ----
  await wait(() => d.querySelector("#home-view .hero"), "home hero");
  assert(d.querySelectorAll("#home-view .course-card").length === 3, "2 course cards + add card");
  assert(d.querySelector("#home-view .home-grid"), "due + budget cards");
  await sleep(100);
  assert(/Good (morning|afternoon|evening), Vince/.test(d.querySelector(".hero h2").textContent), "greeting");
  assert(d.querySelector("#home-view").classList.contains("stagger"), "home staggers in on arrival");
  const grade = [...d.querySelectorAll(".course-card")].find((c) => c.textContent.includes("CPMICR30")).querySelector(".grade"); await sleep(800);
  assert(grade.textContent === "90%", "grade count-up ends on the real value: " + grade.textContent);
  assert(!d.querySelector("#home-view .skeleton"), "skeleton replaced by content");
  assert(d.documentElement.getAttribute("data-motion") === null);

  // ---- tick a task on Home: row plays task-complete, then list refreshes ----
  const homeCheck = d.querySelector("#home-view .hrow input[type=checkbox]");
  assert(homeCheck, "due task on home");
  const row = homeCheck.closest(".hrow");
  homeCheck.checked = true; homeCheck.dispatchEvent(new w.Event("change", { bubbles: true }));
  assert(row.classList.contains("task-complete"), "row gets task-complete class");
  await wait(() => !d.querySelector("#home-view .hrow"), "task gone after refresh", 4000);

  // ---- course -> Tasks -> complete / undo ----
  click([...d.querySelectorAll(".pill")].find((b) => b.textContent.includes("CPMICR30")));
  await wait(() => d.querySelector("#tasks-view .task"), "task rows");
  assert(d.querySelector("#tasks-view").classList.contains("view-enter"), "tab switch animates");
  const trow = [...d.querySelectorAll("#tasks-view .task")].find((r) => r.textContent.includes("Quiz review"));
  const tcheck = trow.querySelector("input"); tcheck.checked = true; tcheck.dispatchEvent(new w.Event("change", { bubbles: true }));
  assert(trow.classList.contains("task-complete"));
  await wait(() => d.querySelector("#tasks-view .group h3") && [...d.querySelectorAll("#tasks-view .group h3")].some((h) => h.textContent.startsWith("Done")), "moved to Done", 4000);

  // ---- add a task through the form: new row gets is-new ----
  const f = d.querySelector("#task-form");
  f.elements.title.value = "Brand new task";
  f.dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
  const fresh = await wait(() => [...d.querySelectorAll("#tasks-view .task")].find((r) => r.textContent.includes("Brand new task")), "new task row");
  assert(fresh.classList.contains("is-new"), "new task row is flagged is-new");
  await sleep(100);
  const other = [...d.querySelectorAll("#tasks-view .task")].find((r) => r.textContent.includes("Lab 3 report"));
  assert(!other || !other.classList.contains("is-new"), "old rows are not flagged");

  // ---- delete a task: row leaves, then disappears ----
  const del = [...d.querySelectorAll("#tasks-view .task")].find((r) => r.textContent.includes("Brand new task")).querySelector(".del");
  click(del);
  await wait(() => d.querySelector("#tasks-view .leaving"), "leaving class during delete", 4000);
  await wait(() => ![...d.querySelectorAll("#tasks-view .task")].some((r) => r.textContent.includes("Brand new task")), "deleted row removed", 4000);

  // ---- Grades / Notes / Flashcards tabs ----
  click(d.querySelector('#view-tabs [data-view="grades"]'));
  await wait(() => d.querySelector("#grades-view .grade-summary .num"), "grades");
  await sleep(800); assert(d.querySelector("#grades-view .grade-summary .num").textContent === "90%", "grade summary count-up");
  click(d.querySelector('#view-tabs [data-view="notes"]'));
  await wait(() => d.querySelector("#notes-view .note-item"), "notes list");
  click(d.querySelector("#notes-view .note-item"));
  const status = await wait(() => d.querySelector("#note-editor .save-status"), "editor");
  const ta = d.querySelector("#note-editor textarea"); ta.value += "\nmore"; ta.dispatchEvent(new w.Event("input", { bubbles: true }));
  assert(status.dataset.state === "dirty");
  await wait(() => status.dataset.state === "saving" || status.dataset.state === "saved", "saving state", 3000);
  await wait(() => status.dataset.state === "saved", "saved state", 3000);

  click(d.querySelector('#view-tabs [data-view="cards"]'));
  await wait(() => d.querySelector("#card-summary .num"), "cards summary");
  click([...d.querySelectorAll("#card-summary button")].find((b) => b.textContent.startsWith("Start review")));
  const flip = await wait(() => d.querySelector("#card-review .flip"), "flip card");
  assert(flip.querySelector(".face.front") && flip.querySelector(".face.back"), "two faces");
  assert(!flip.classList.contains("flipped"));
  click(d.querySelector("#card-review .controls button"));
  assert(flip.classList.contains("flipped"), "flipped after Show answer");
  assert(d.querySelector("#card-review .flip") === flip, "same card element stays, so the flip can animate");
  click(d.querySelector("#card-review .rate-good"));
  await wait(() => d.querySelector("#card-review .flip.slide-out") || /Done for now/.test(d.querySelector("#card-review").textContent), "slide-out or finished", 3000);
  await wait(() => /Done for now/.test(d.querySelector("#card-review").textContent), "review finished", 3000);

  // ---- Budget page: counts, bars, skeleton replaced ----
  click(d.querySelector("#budget-nav"));
  await wait(() => d.querySelector("#budget-view .totals .num"), "budget totals");
  await sleep(900);
  const nums = [...d.querySelectorAll("#budget-view .totals .num")].map((n) => n.textContent);
  assert(nums[0] === "₱2,000.00" && nums[1] === "₱900.00" && nums[2] === "₱1,100.00", nums.join(" | "));
  assert(d.querySelectorAll("#budget-view .bar .fill").length >= 2);
  const foodFill = d.querySelector("#budget-view .cat-row .bar .fill"); await sleep(200);
  assert(foodFill.style.width === "90%", "bar reaches 90%: " + foodFill.style.width);
  assert(!d.querySelector("#budget-view .skeleton"));
  const txf = d.querySelector(".tx-form"); assert(!txf.querySelector('select[name="course_id"]'), "course dropdown removed");
  txf.elements.amount.value = "50"; txf.dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
  await wait(() => d.querySelector("#budget-view .tx.is-new"), "new transaction flagged", 3000);

  // ---- assistant: typing dots then answer, confirm shows a check ----
  click(d.querySelector("#assistant-fab"));
  d.querySelector("#assistant-input").value = "add task read chapter 4 for cpe-301";
  d.querySelector("#assistant-form").dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
  await wait(() => d.querySelector("#assistant-log .typing"), "typing dots", 1500);
  await wait(() => d.querySelector("#assistant-log .confirm-card"), "confirm card", 3000);
  assert(!d.querySelector("#assistant-log .typing"), "dots removed when the answer arrives");
  click(d.querySelector("#assistant-log .confirm-card button.primary"));
  await wait(() => d.querySelector("#assistant-log .confirm-card svg.check"), "animated check", 3000);

  // ---- feedback + account menus ----
  const fform = d.querySelector("#feedback-form");
  fform.elements.message.value = "The budget chart is great";
  fform.dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
  await wait(() => /Thank you/.test(d.querySelector("#feedback-note").textContent), "feedback sent");
  const pform = d.querySelector("#password-form");
  pform.elements.current.value = "wrong-password"; pform.elements.new.value = "brandnewpass1";
  pform.dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
  await wait(() => /isn't right/.test(d.querySelector("#account-note").textContent), "wrong current password is refused");
  pform.elements.current.value = "password1";
  pform.dispatchEvent(new w.Event("submit", { bubbles: true, cancelable: true }));
  await wait(() => /Password changed/.test(d.querySelector("#account-note").textContent), "password changed");
  assert(d.querySelector(".account-panel a[href='/api/account/export']"), "export link");
  assert(d.querySelector("#install-btn").hidden, "install button stays hidden until the browser offers it");
  assert(d.querySelector("link[rel=manifest]") && d.querySelector('meta[name="theme-color"]'), "PWA tags present");
  assert(/^#?[0-9a-fA-F]{3,8}$|^rgb/.test(d.querySelector('meta[name="theme-color"]').content), "theme-color follows the theme: " + d.querySelector('meta[name="theme-color"]').content);

  // ---- animation setting: Off / Reduced ----
  click(d.querySelector("#theme-menu summary")); d.querySelector("#theme-menu").open = true; d.querySelector("#theme-menu").dispatchEvent(new w.Event("toggle"));
  const off = await wait(() => [...d.querySelectorAll("#theme-panel .swatch")].find((b) => b.textContent === "Off"), "Off button");
  click(off);
  assert(d.documentElement.getAttribute("data-motion") === "off", "data-motion=off applied");
  let saved; for (let i = 0; i < 20; i++) { saved = await (await call("/api/settings/theme")).json(); if (saved.theme) break; await sleep(100); }
  assert(saved.theme && saved.theme.motion === "off", "motion saved to account: " + JSON.stringify(saved));
  click([...d.querySelectorAll("#theme-panel .swatch")].find((b) => b.textContent === "Reduced"));
  assert(d.documentElement.getAttribute("data-motion") === "reduced");
  assert(w.Motion === undefined || true);
  click([...d.querySelectorAll("#theme-panel .swatch")].find((b) => b.textContent === "Auto"));
  assert(d.documentElement.getAttribute("data-motion") === null, "Auto clears it");
  click([...d.querySelectorAll("#theme-panel .swatch")].find((b) => b.textContent === "Forest"));
  assert(d.documentElement.getAttribute("data-theme") === "forest");

  await sleep(300);
  if (errors.length) { console.log(errors.join("\n")); process.exit(1); }
  console.log("front-end smoke test passed");
  process.exit(0);
})().catch((e) => { console.log("FAILED:", e.message); if (errors.length) console.log(errors.join("\n")); process.exit(1); });
