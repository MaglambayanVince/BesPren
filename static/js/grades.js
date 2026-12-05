// Grades view: categories with weights, scored items, running grade, and target calculator.
const gradeState = { data: null, fresh: null };
const isFreshGrade = (k) => gradeState.fresh && gradeState.fresh.has(k);

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  Object.entries(props).forEach(([k, v]) => {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined) node.setAttribute(k, v);
  });
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}
const fmt = (n) => (n === null || n === undefined ? "–" : Number(n).toFixed(2).replace(/\.?0+$/, ""));

async function loadGrades() {
  if (!state.filter) return;
  Motion.skeleton($("#grades-view"));
  try {
    gradeState.data = await api(`/api/courses/${state.filter}/grades`);
    const ids = gradeState.data.categories.flatMap((c) => ["c" + c.id, ...c.items.map((i) => "i" + i.id)]);
    gradeState.fresh = Motion.track("grades:" + state.filter, ids);
    renderGrades();
    gradeState.fresh = null;
  } catch (e) { showError(e); }
}

async function gradeAction(fn) {
  try { await fn(); showError(null); await loadGrades(); } catch (e) { showError(e); }
}

function renderGrades() {
  const root = $("#grades-view");
  const { categories, summary } = gradeState.data;
  const course = courseById(state.filter);
  root.replaceChildren(summaryCard(summary, course));
  if (Math.abs(summary.total_weight - 100) > 0.01 && categories.length) {
    root.append(el("p", { class: "error", role: "status" },
      `Your category weights add up to ${fmt(summary.total_weight)}%, not 100%. Results are scaled to the total, but check that this is what you want.`));
  }
  if (!categories.length) {
    root.append(el("p", { class: "empty" }, "No grading categories yet. Add the parts of your grading system below, such as Quizzes 20% and Final Exam 30%."));
  }
  categories.forEach((c) => root.append(categoryCard(c)));
  root.append(addCategoryForm(course.id));
}

function summaryCard(s, course) {
  const card = el("section", { class: "grade-summary" });
  card.append(el("div", { class: "big" },
    (() => { const n = el("span", { class: "num" }, "–"); if (s.current !== null) Motion.count(n, s.current, { key: "grade:" + course.id, format: (v) => fmt(v) + "%" }); return n; })(),
    el("span", { class: "cap" }, "grade so far")));

  const lines = el("div", { class: "lines" });
  if (s.earned !== null) lines.append(el("p", {}, `${fmt(s.earned)} of 100 points earned, with ${fmt(s.remaining_weight)}% of the grade still to come.`));

  const form = el("form", { class: "target", onsubmit: (e) => {
    e.preventDefault();
    const v = e.target.elements.target.value;
    gradeAction(() => api("/api/courses/" + course.id, { method: "PATCH", body: { target_grade: v } }).then(
      (c) => { Object.assign(courseById(course.id), c); }));
  } },
    el("label", {}, "Target grade ", el("input", { name: "target", type: "number", min: "0", max: "100", step: "0.01", value: s.target ?? "", placeholder: "e.g. 90" })),
    el("button", { class: "primary" }, "Save target"));
  lines.append(form);

  if (s.target !== null && s.needed !== null) {
    const where = s.ungraded.length ? s.ungraded.join(", ") : "the remaining work";
    let msg, cls = "need";
    if (s.needed <= 0) msg = `You have already reached ${fmt(s.target)}. Anything you score from here keeps you at or above it.`;
    else if (s.needed > 100) { msg = `Reaching ${fmt(s.target)} needs ${fmt(s.needed)}% on what's left (${where}), which is above 100%. That target is out of reach, so try a lower one.`; cls += " warn"; }
    else msg = `To reach ${fmt(s.target)}, you need an average of ${fmt(s.needed)}% on what's left (${where}).`;
    lines.append(el("p", { class: cls }, msg));
  } else if (s.target !== null && s.remaining_weight === 0) {
    lines.append(el("p", { class: "need" }, `Every category has scores, so your final result is ${fmt(s.current)}%.`));
  }
  card.append(lines);
  return card;
}

function categoryCard(c) {
  const head = el("div", { class: "cat-head" },
    el("h3", {}, c.name),
    el("form", { class: "weight", onsubmit: (e) => {
      e.preventDefault();
      gradeAction(() => api("/api/categories/" + c.id, { method: "PATCH", body: { weight: e.target.elements.weight.value } }));
    } },
      el("label", {}, "Weight ", el("input", { name: "weight", type: "number", min: "0", max: "100", step: "0.01", value: c.weight, "aria-label": c.name + " weight" }), " %"),
      el("button", { class: "link" }, "Update")),
    el("span", { class: "pct" }, c.percent === null ? "No scores" : fmt(c.percent) + "%"),
    el("button", { class: "del", "aria-label": "Delete category " + c.name, onclick: () => {
      if (confirm(`Delete "${c.name}" and all its scores?`)) gradeAction(() => api("/api/categories/" + c.id, { method: "DELETE" }));
    } }, "×"));

  const list = el("div", { class: "items" });
  c.items.forEach((i) => list.append(el("div", { class: "item" + (isFreshGrade("i" + i.id) ? " is-new" : "") },
    el("span", { class: "iname" }, i.name),
    el("span", {}, `${fmt(i.score)} / ${fmt(i.max_score)}`),
    el("span", { class: "ipct" }, fmt((i.score / i.max_score) * 100) + "%"),
    el("button", { class: "del", "aria-label": "Delete " + i.name, onclick: () =>
      gradeAction(() => api("/api/items/" + i.id, { method: "DELETE" })) }, "×"))));

  const add = el("form", { class: "add-item", onsubmit: (e) => {
    e.preventDefault();
    const f = e.target;
    gradeAction(() => api(`/api/categories/${c.id}/items`, { method: "POST",
      body: { name: f.elements.name.value, score: f.elements.score.value, max_score: f.elements.max_score.value } }));
  } },
    el("input", { name: "name", placeholder: "Quiz 1", required: "", "aria-label": "Item name" }),
    el("input", { name: "score", type: "number", step: "any", min: "0", placeholder: "Score", required: "", "aria-label": "Score" }),
    el("span", {}, "out of"),
    el("input", { name: "max_score", type: "number", step: "any", min: "0.01", value: "100", required: "", "aria-label": "Maximum score" }),
    el("button", { class: "primary" }, "Add score"));

  return el("section", { class: "cat" + (isFreshGrade("c" + c.id) ? " is-new" : "") }, head, list, add);
}

function addCategoryForm(courseId) {
  return el("form", { class: "add-cat", onsubmit: (e) => {
    e.preventDefault();
    const f = e.target;
    gradeAction(() => api(`/api/courses/${courseId}/categories`, { method: "POST",
      body: { name: f.elements.name.value, weight: f.elements.weight.value } }));
  } },
    el("h3", {}, "Add a grading category"),
    el("div", { class: "row" },
      el("input", { name: "name", placeholder: "Laboratory", required: "", "aria-label": "Category name" }),
      el("input", { name: "weight", type: "number", min: "0", max: "100", step: "0.01", placeholder: "Weight %", required: "", "aria-label": "Category weight" }),
      el("button", { class: "primary" }, "Add category")));
}
