// Home dashboard: what is due, cards to review, grades, budget, and quick-add forms.
const homeState = { data: null, fresh: null };

function greeting() {
  const hour = new Date().getHours();
  const part = hour < 12 ? "morning" : hour < 18 ? "afternoon" : "evening";
  const name = ($("#home-view").dataset.name || "").trim().split(/\s+/)[0];
  return `Good ${part}${name ? ", " + name : ""}`;
}

async function goTo({ page = "study", course = null, view = "tasks" }) {
  if (typeof flushSave === "function") await flushSave();
  Object.assign(state, { page, filter: course, view });
  render();
  if (page === "budget") loadBudget();
  else if (page === "home") loadHome();
  else if (course) loadView();
}

async function loadHome() {
  Motion.skeleton($("#home-view"), 4);
  try {
    homeState.data = await api("/api/dashboard");
    homeState.fresh = Motion.track("dash-task", homeState.data.tasks.map((t) => t.id));
    showError(null);
    renderHome();
    homeState.fresh = null;
  } catch (e) { showError(e); }
}

async function refreshAll() { await load(); await loadHome(); }

function renderHome() {
  const d = homeState.data;
  const view = $("#home-view");
  view.replaceChildren(
    heroCard(d), quickAdd(d), courseCards(d),
    el("div", { class: "home-grid" }, dueCard(d), budgetCard(d)));
  if (state.homeEnter) {                       // only when you arrive on Home, not on every refresh
    state.homeEnter = false;
    Motion.stagger(view, ".hero, .quick-grid > *, .course-card, .home-grid > *");
  }
}

function quickAdd(d) {
  const hasCourses = state.courses.length > 0;
  const taskForm = el("form", { class: "hcard quick-form", onsubmit: async (e) => {
    e.preventDefault();
    const f = e.target.elements;
    try {
      await api("/api/tasks", { method: "POST", body: {
        title: f.title.value, course_id: Number(f.course_id.value), due_date: f.due_date.value || null } });
      await refreshAll();
    } catch (err) { showError(err); }
  } },
    el("h3", {}, "Add a task"),
    el("div", { class: "row" },
      el("input", { name: "title", placeholder: "What needs to be done?", required: "", "aria-label": "Task" }),
      el("select", { name: "course_id", "aria-label": "Course", required: "" }, ...state.courses.map((c) => new Option(c.code || c.name, c.id))),
      el("input", { name: "due_date", type: "date", "aria-label": "Due date" }),
      el("button", { class: "primary" }, "Add")));
  if (!hasCourses) {
    taskForm.querySelectorAll("input, select, button").forEach((x) => (x.disabled = true));
    taskForm.append(el("p", { class: "muted" }, "Add a course in the left panel first."));
  }

  const expenseForm = el("form", { class: "hcard quick-form", onsubmit: async (e) => {
    e.preventDefault();
    const f = e.target.elements;
    try {
      await api("/api/budget/transactions", { method: "POST", body: {
        kind: "expense", amount: f.amount.value, category_id: f.category_id.value, note: f.note.value, date: todayISO() } });
      await loadHome();
    } catch (err) { showError(err); }
  } },
    el("h3", {}, "Log an expense"),
    el("div", { class: "row" },
      el("input", { name: "amount", type: "number", step: "0.01", min: "0.01", placeholder: "₱ Amount", required: "", "aria-label": "Amount" }),
      el("select", { name: "category_id", "aria-label": "Category" }, new Option("No category", ""), ...d.categories.map((c) => new Option(c.name, c.id))),
      el("input", { name: "note", placeholder: "Note", "aria-label": "Note", maxlength: "200" }),
      el("button", { class: "primary" }, "Log")));
  return el("div", { class: "quick-grid" }, taskForm, expenseForm);
}

function cardHead(title, goLabel, onGo) {
  return el("div", { class: "hhead" }, el("h3", {}, title), el("button", { class: "link", onclick: onGo }, goLabel));
}

function dueCard(d) {
  const box = el("section", { class: "hcard" }, cardHead("Due soon", "All tasks", () => goTo({})));
  const groups = [
    ["Overdue", "overdue", (t) => daysUntil(t.due_date) < 0],
    ["Today", "", (t) => daysUntil(t.due_date) === 0],
    ["Next 7 days", "", (t) => daysUntil(t.due_date) > 0],
  ];
  let any = false;
  groups.forEach(([label, cls, test]) => {
    const items = d.tasks.filter(test);
    if (!items.length) return;
    any = true;
    box.append(el("h4", { class: cls }, `${label} (${items.length})`));
    items.forEach((t) => {
      let row;
      const check = el("input", { type: "checkbox", "aria-label": "Mark done: " + t.title, onchange: async () => {
        try {
          await Promise.all([api("/api/tasks/" + t.id, { method: "PATCH", body: { status: "done" } }), Motion.leave(row, "task-complete", 480)]);
          await refreshAll();
        } catch (e) { showError(e); }
      } });
      const when = el("span", { class: "due" + (daysUntil(t.due_date) < 0 ? " late" : daysUntil(t.due_date) <= 2 ? " soon" : "") }, fmtDate(t.due_date));
      row = el("div", { class: "hrow" + (homeState.fresh && homeState.fresh.has(t.id) ? " is-new" : "") }, check,
        el("span", { class: "htitle" }, t.title,
          el("small", { class: "chip", style: `--tab:${t.color}` }, t.code || t.course)), when);
      box.append(row);
    });
  });
  if (!any) box.append(el("p", { class: "empty" }, "Nothing due in the next 7 days."));
  return box;
}

function heroCard(d) {
  const tasks = d.tasks.filter((t) => daysUntil(t.due_date) <= 0).length;
  const cards = d.cards.total_due;
  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
  const text = tasks || cards
    ? `${plural(tasks, "task")} due today or overdue, and ${plural(cards, "flashcard")} waiting.`
    : "You're all caught up. Nothing is due today.";
  const next = d.cards.courses.find((r) => r.due);
  return el("section", { class: "hero" },
    (() => { const n = el("div", { class: "hero-count", "aria-hidden": "true" }); Motion.count(n, tasks + cards, { key: "hero" }); return n; })(),
    el("div", { class: "hero-text" }, el("h2", {}, greeting()), el("p", {}, text)),
    next ? el("button", { type: "button", onclick: () => goTo({ course: next.course_id, view: "cards" }) }, "Review cards") : null);
}

function gradeNote(g) {
  if (!g || g.current === null) return "No scores yet";
  if (g.target === null) return "No target set";
  if (g.needed === null) return g.current >= g.target ? "Target reached" : `Target ${fmt(g.target)}`;
  if (g.needed <= 0) return `Target ${fmt(g.target)} reached`;
  if (g.needed > 100) return `Target ${fmt(g.target)} is out of reach`;
  return `Need ${fmt(g.needed)}% on what's left for ${fmt(g.target)}`;
}

function courseCards(d) {
  const grades = new Map(d.grades.map((g) => [g.course_id, g]));
  const cards = new Map(d.cards.courses.map((r) => [r.course_id, r]));
  const wrap = el("div", { class: "course-cards" });
  state.courses.forEach((c) => {
    const g = grades.get(c.id);
    const open = state.tasks.filter((t) => t.course_id === c.id && t.status === "todo").length;
    wrap.append(el("button", { type: "button", class: "course-card", style: `--c:${c.color}`,
      onclick: () => goTo({ course: c.id }) },
      el("strong", {}, c.code || c.name),
      el("span", { class: "csub" }, c.code ? c.name : c.instructor || ""),
      (() => { const n = el("span", { class: "grade" }, "–"); if (g && g.current !== null) Motion.count(n, g.current, { key: "cc:" + c.id, format: (v) => fmt(v) + "%" }); return n; })(),
      el("span", { class: "csub" }, `${cards.has(c.id) ? cards.get(c.id).due : 0} cards due · ${open} open task${open === 1 ? "" : "s"}`),
      el("span", { class: "csub" }, g ? gradeNote(g) : "No grading categories yet")));
  });
  wrap.append(el("button", { type: "button", class: "course-card add", onclick: () => {
    const box = $(".add-course");
    box.open = true;
    box.querySelector("input").focus();
  } }, "+ Add a course"));
  return wrap;
}

function budgetCard(d) {
  const b = d.budget;
  const box = el("section", { class: "hcard" }, cardHead("Budget this month", "Open budget", () => goTo({ page: "budget" })));
  if (!b.has_activity) {
    box.append(el("p", { class: "empty" }, "Nothing recorded this month yet. Log an expense above or set up your categories."));
    return box;
  }
  const stat = (cap, value, cls, key) => {
    const n = el("span", { class: "num" });
    Motion.count(n, value, { key, format: peso });
    return el("div", { class: "total " + cls }, el("span", { class: "cap" }, cap), n);
  };
  box.append(el("div", { class: "mini-totals" },
    stat("Balance", b.balance, b.balance < 0 ? "neg" : "", "h:balance"), stat("Spent", b.spent, "", "h:spent"),
    b.left_per_day !== null ? stat("Left per day", b.left_per_day, "mark", "h:perday") : null));
  b.alerts.forEach((a) => box.append(el("p", { class: "alert-line" + (a.over ? " over" : "") },
    a.over ? `${a.name} is over budget (${fmt(a.percent)}%)` : `${a.name} is at ${fmt(a.percent)}% of its budget`)));
  return box;
}
