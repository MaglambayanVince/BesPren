const state = { courses: [], tasks: [], filter: null, view: "tasks", page: "home" };
const $ = (sel) => document.querySelector(sel);

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  if (res.status === 401) { location.href = "/login"; return; }
  if (res.status === 204) {
    if (options.method === "DELETE") await Motion.afterDelete();     // the row you clicked leaves before the list refreshes
    return null;
  }
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Something went wrong.");
  return data;
}

function showError(err) {
  const box = $("#message");
  box.textContent = err ? err.message : "";
  box.hidden = !err;
}

const todayISO = () => {
  const d = new Date();
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};
const daysUntil = (iso) => Math.round((new Date(iso + "T00:00:00") - new Date(todayISO() + "T00:00:00")) / 86400000);
const courseById = (id) => state.courses.find((c) => c.id === id);

function fmtDate(iso) {
  const n = daysUntil(iso);
  if (n === 0) return "Today";
  if (n === 1) return "Tomorrow";
  if (n === -1) return "Yesterday";
  return new Date(iso + "T00:00:00").toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
}

async function load() {
  [state.courses, state.tasks] = await Promise.all([api("/api/courses"), api("/api/tasks")]);
  state.fresh = { task: Motion.track("task", state.tasks.map((t) => t.id)), course: Motion.track("course", state.courses.map((c) => c.id)) };
  render();
  state.fresh = null;
}

function render() {
  renderCourses();
  renderTasks();
  renderView();
}

function renderView() {
  const page = state.page, study = page === "study";
  if (!state.filter) state.view = "tasks";
  $("#view-tabs").hidden = !state.filter || !study;
  document.querySelectorAll("#view-tabs button").forEach((b) =>
    b.setAttribute("aria-pressed", String(b.dataset.view === state.view)));
  for (const v of ["tasks", "grades", "notes", "cards"]) $("#" + v + "-view").hidden = !study || state.view !== v;
  $("#budget-view").hidden = page !== "budget";
  $("#home-view").hidden = page !== "home";
  $("#budget-nav").setAttribute("aria-current", String(page === "budget"));
  $("#home-nav").setAttribute("aria-current", String(page === "home"));
  $("#desk-head").hidden = page === "home";
  const course = courseById(state.filter);
  if (page === "home") {
    $("#view-title").textContent = greeting();
    $("#view-sub").textContent = "Here is what needs you today.";
  } else if (page === "budget") {
    $("#view-title").textContent = "Budget";
    $("#view-sub").textContent = "Where your money goes, by month or by week.";
  } else if (state.view !== "tasks" && course) {
    const label = { grades: "Grades", notes: "Notes", cards: "Flashcards" }[state.view];
    $("#view-sub").textContent = label + " · " + [course.code, course.instructor].filter(Boolean).join(" · ");
  }

  // Animate only when the screen actually changes (not on every refresh of the same screen).
  const key = study ? `study:${state.view}:${state.filter}` : page;
  if (key !== state.lastViewKey) {
    state.lastViewKey = key;
    if (page === "home") state.homeEnter = true;                       // Home staggers its cards in once its data arrives
    else Motion.show($("#" + (study ? state.view : "budget") + "-view"));
  }
}

function loadView() {
  if (state.view === "grades") loadGrades();
  else if (state.view === "notes") loadNotes();
  else if (state.view === "cards") loadCards();
}

function renderCourses() {
  const nav = $("#course-list");
  nav.replaceChildren();
  const open = state.tasks.filter((t) => t.status === "todo");
  const make = (label, id, color, count) => {
    const b = document.createElement("button");
    b.className = "pill" + (id !== null && state.fresh && state.fresh.course.has(id) ? " is-new" : "");
    b.style.setProperty("--tab", color);
    b.setAttribute("aria-current", String(state.page === "study" && state.filter === id));
    if (id !== null) { const dot = document.createElement("span"); dot.className = "dot"; b.append(dot); }
    b.append(label);
    const small = document.createElement("small");
    small.textContent = count;
    b.append(small);
    b.onclick = async () => { if (typeof flushSave === "function") await flushSave(); state.page = "study"; state.filter = id; render(); if (id) loadView(); };
    nav.append(b);
  };
  make("All tasks", null, "var(--ink)", open.length);
  state.courses.forEach((c) =>
    make(c.code || c.name, c.id, c.color, open.filter((t) => t.course_id === c.id).length));

  const select = $("#task-form select[name=course_id]");
  const prev = select.value;
  select.replaceChildren();
  state.courses.forEach((c) => select.add(new Option(c.code || c.name, c.id)));
  if (state.filter) select.value = state.filter; else if (prev) select.value = prev;
}

function renderTasks() {
  const course = courseById(state.filter);
  $("#view-title").textContent = course ? course.name : "All tasks";
  $("#view-sub").textContent = course
    ? [course.code, course.instructor].filter(Boolean).join(" · ")
    : "Everything you have to do, soonest first.";

  const tasks = state.tasks.filter((t) => !state.filter || t.course_id === state.filter);
  const groups = [
    ["Overdue", "overdue", (t) => t.status === "todo" && t.due_date && daysUntil(t.due_date) < 0],
    ["Today", "", (t) => t.status === "todo" && t.due_date && daysUntil(t.due_date) === 0],
    ["Next 7 days", "", (t) => t.status === "todo" && t.due_date && daysUntil(t.due_date) >= 1 && daysUntil(t.due_date) <= 7],
    ["Later", "", (t) => t.status === "todo" && t.due_date && daysUntil(t.due_date) > 7],
    ["No due date", "", (t) => t.status === "todo" && !t.due_date],
    ["Done", "", (t) => t.status === "done"],
  ];

  const root = $("#groups");
  root.replaceChildren();
  if (!state.courses.length) {
    root.innerHTML = '<p class="empty">Add your first course in the left panel, then add tasks to it.</p>';
    return;
  }
  if (!tasks.length) {
    root.innerHTML = '<p class="empty">No tasks yet. Add one above.</p>';
    return;
  }
  groups.forEach(([label, cls, test]) => {
    const items = tasks.filter(test);
    if (!items.length) return;
    const section = document.createElement("section");
    section.className = "group " + cls;
    section.innerHTML = `<h3>${label}<span>${items.length}</span></h3>`;
    items.forEach((t) => section.append(taskRow(t)));
    root.append(section);
  });
}

function taskRow(t) {
  const c = courseById(t.course_id);
  const row = document.createElement("div");
  row.className = "task" + (t.status === "done" ? " done" : "") + (state.fresh && state.fresh.task.has(t.id) ? " is-new" : "");

  const check = document.createElement("input");
  check.type = "checkbox";
  check.checked = t.status === "done";
  check.setAttribute("aria-label", "Mark done: " + t.title);
  check.onchange = () => update(t.id, { status: check.checked ? "done" : "todo" }, row);

  const title = document.createElement("div");
  title.className = "title";
  title.textContent = t.title;
  const chip = document.createElement("div");
  chip.className = "chip";
  chip.style.setProperty("--tab", c ? c.color : "var(--rule)");
  chip.textContent = c ? c.code || c.name : "";
  const left = document.createElement("div");
  left.className = "meta";
  left.append(title, chip);

  const right = document.createElement("div");
  right.className = "due";
  if (t.due_date) {
    const n = daysUntil(t.due_date);
    right.textContent = fmtDate(t.due_date);
    if (t.status === "todo" && n < 0) right.classList.add("late");
    else if (t.status === "todo" && n <= 2) right.classList.add("soon");
  }
  if (t.priority === "high" && t.status === "todo") {
    const p = document.createElement("div");
    p.className = "prio"; p.textContent = "High priority";
    right.append(p);
  }

  const del = document.createElement("button");
  del.className = "del"; del.textContent = "×";
  del.setAttribute("aria-label", "Delete task: " + t.title);
  del.onclick = async () => { await api("/api/tasks/" + t.id, { method: "DELETE" }); load(); };

  row.append(check, left, right, del);
  return row;
}

async function update(id, body, row) {
  try {
    const exit = row ? Motion.leave(row, body.status === "done" ? "task-complete" : "leaving", body.status === "done" ? 480 : 280) : null;
    await Promise.all([api("/api/tasks/" + id, { method: "PATCH", body }), exit]);
    showError(null);
    load();
  } catch (e) { showError(e); }
}

$("#task-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  try {
    await api("/api/tasks", { method: "POST", body: {
      title: f.get("title"), course_id: Number(f.get("course_id")),
      due_date: f.get("due_date") || null, priority: f.get("priority") } });
    e.target.title.value = ""; e.target.due_date.value = "";
    showError(null); load();
  } catch (err) { showError(err); }
});

$("#course-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = Object.fromEntries(new FormData(e.target));
  try {
    const course = await api("/api/courses", { method: "POST", body: f });
    e.target.reset(); e.target.closest("details").open = false;
    state.page = "study"; state.filter = course.id; showError(null); load();
  } catch (err) { showError(err); }
});

document.querySelectorAll("#view-tabs button").forEach((b) =>
  b.addEventListener("click", () => {
    state.view = b.dataset.view;
    render();
    loadView();
  }));

$("#budget-nav").addEventListener("click", () => goTo({ page: "budget" }));
$("#home-nav").addEventListener("click", () => goTo({ page: "home" }));

// Start only after every script file has loaded (home.js, grades.js ... come after this file).
document.addEventListener("DOMContentLoaded", () => load().then(() => loadHome()));
