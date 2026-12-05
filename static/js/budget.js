// Budget page: month/week summary, quick-add, category budgets, course spending, savings goals, recurring income.
const budgetState = { fresh: null, period: "month", anchor: null, summary: null, goals: [], recurring: [], kind: "expense", date: null };

const isFreshBudget = (kind, id) => budgetState.fresh && budgetState.fresh[kind].has(id);
const peso = (n) => "₱" + Number(n).toLocaleString("en-PH", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const isoLocal = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const fromISO = (s) => new Date(s + "T00:00:00");
const shortDate = (iso) => fromISO(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });

async function loadBudget() {
  if (!budgetState.anchor) budgetState.anchor = budgetState.date = todayISO();
  Motion.skeleton($("#budget-view"), 4);
  try {
    const q = new URLSearchParams({ period: budgetState.period, anchor: budgetState.anchor });
    [budgetState.summary, budgetState.goals, budgetState.recurring] = await Promise.all([
      api("/api/budget/summary?" + q), api("/api/budget/goals"), api("/api/budget/recurring")]);
    showError(null);
    const s = budgetState.summary;
    budgetState.fresh = {
      tx: Motion.track(`tx:${budgetState.period}:${budgetState.anchor}`, s.transactions.map((t) => t.id)),
      cat: Motion.track("bcat", s.categories.map((c) => c.id)),
      goal: Motion.track("goal", budgetState.goals.map((g) => g.id)),
      rec: Motion.track("rec", budgetState.recurring.map((r) => r.id)),
    };
    renderBudget();
    budgetState.fresh = null;
  } catch (e) { showError(e); }
}

async function budgetAction(fn) {
  try { await fn(); showError(null); await loadBudget(); } catch (e) { showError(e); }
}

function shiftPeriod(dir) {
  const d = fromISO(budgetState.anchor);
  if (budgetState.period === "month") { d.setDate(1); d.setMonth(d.getMonth() + dir); } else d.setDate(d.getDate() + 7 * dir);
  budgetState.anchor = isoLocal(d);
  loadBudget();
}

function renderBudget() {
  const s = budgetState.summary;
  $("#budget-view").replaceChildren(
    periodBar(s), totals(s), addTransactionForm(s), categorySection(s), courseSpending(s),
    transactionList(s), goalsSection(), recurringSection());
}

function periodBar(s) {
  const seg = (p, label) => el("button", { type: "button", "aria-pressed": String(budgetState.period === p),
    onclick: () => { budgetState.period = p; loadBudget(); } }, label);
  const label = budgetState.period === "month"
    ? fromISO(s.range.start).toLocaleDateString(undefined, { month: "long", year: "numeric" })
    : `${shortDate(s.range.start)} – ${shortDate(s.range.end)}, ${fromISO(s.range.end).getFullYear()}`;
  return el("div", { class: "period-bar" },
    el("div", { class: "view-tabs seg" }, seg("month", "Month"), seg("week", "Week")),
    el("button", { class: "icon", "aria-label": "Previous " + budgetState.period, onclick: () => shiftPeriod(-1) }, "‹"),
    el("strong", { class: "period-label" }, label),
    el("button", { class: "icon", "aria-label": "Next " + budgetState.period, onclick: () => shiftPeriod(1) }, "›"),
    el("button", { class: "link", onclick: () => { budgetState.anchor = todayISO(); loadBudget(); } }, "Today"));
}

function totals(s) {
  const box = (cap, value, cls, key) => {
    const n = el("span", { class: "num" });
    Motion.count(n, value, { key, format: peso });
    return el("div", { class: "total " + cls }, el("span", { class: "cap" }, cap), n);
  };
  const row = el("section", { class: "totals" }, box("Income", s.income, "", "b:income"), box("Spent", s.spent, "", "b:spent"),
    box("Balance", s.balance, s.balance < 0 ? "neg" : "", "b:balance"));
  if (s.budget_left_per_day !== null) row.append(box("Budget left per day", s.budget_left_per_day, "mark", "b:perday"));
  return row;
}

function addTransactionForm(s) {
  const kind = el("select", { name: "kind", "aria-label": "Type" },
    new Option("Expense", "expense"), new Option("Income", "income"));
  kind.value = budgetState.kind;
  const cat = el("select", { name: "category_id", "aria-label": "Category" }, new Option("No category", ""),
    ...s.categories.map((c) => new Option(c.name, c.id)));
  const sync = () => { cat.disabled = kind.value === "income"; };
  kind.addEventListener("change", sync); sync();
  return el("form", { class: "tx-form", onsubmit: (e) => {
    e.preventDefault();
    const f = e.target.elements;
    budgetState.kind = f.kind.value; budgetState.date = f.date.value;
    budgetAction(() => api("/api/budget/transactions", { method: "POST", body: {
      kind: f.kind.value, amount: f.amount.value, category_id: f.category_id.value,
      date: f.date.value, note: f.note.value } }));
  } },
    kind,
    el("input", { name: "amount", type: "number", step: "0.01", min: "0.01", placeholder: "₱ Amount", required: "", "aria-label": "Amount", autofocus: "" }),
    cat,
    el("input", { name: "date", type: "date", value: budgetState.date, required: "", "aria-label": "Date" }),
    el("input", { name: "note", placeholder: "Note (optional)", "aria-label": "Note", maxlength: "200" }),
    el("button", { class: "primary" }, "Add"));
}

function bar(percent, key) {
  const cls = percent > 100 ? " over" : percent >= 80 ? " warn" : "";
  const fill = el("div", { class: "fill" + cls });
  Motion.bar(fill, percent, key);
  return el("div", { class: "bar", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(Math.min(100, Math.round(percent))) }, fill);
}

function categorySection(s) {
  const sec = el("section", { class: "bsec" }, el("h3", {}, "Category budgets"));
  if (!s.categories.length) sec.append(el("p", { class: "empty" }, "No categories yet. Add ones like Food, Transport, Load/Internet, or Project materials."));
  s.categories.forEach((c) => {
    const text = c.period_budget
      ? `${peso(c.spent)} of ${peso(c.period_budget)}` + (c.remaining < 0 ? ` · ${peso(-c.remaining)} over` : ` · ${peso(c.remaining)} left`)
      : `${peso(c.spent)} spent · no budget`;
    const edit = el("form", { class: "inline-form", onsubmit: (e) => {
      e.preventDefault();
      const f = e.target.elements;
      budgetAction(() => api("/api/budget/categories/" + c.id, { method: "PATCH", body: { budget: f.budget.value, period: f.period.value } }));
    } },
      el("input", { name: "budget", type: "number", min: "0", step: "0.01", value: c.budget || "", placeholder: "Budget", "aria-label": c.name + " budget" }),
      Object.assign(el("select", { name: "period", "aria-label": "Budget period" }, new Option("per month", "month"), new Option("per week", "week")), { value: c.period }),
      el("button", { class: "link" }, "Save"));
    sec.append(el("div", { class: "cat-row" + (isFreshBudget("cat", c.id) ? " is-new" : "") },
      el("div", { class: "cat-line" }, el("strong", {}, c.name), el("span", { class: "muted" }, text),
        el("button", { class: "del", "aria-label": "Delete category " + c.name, onclick: () => {
          if (confirm(`Delete "${c.name}"? Past spending stays, but becomes uncategorized.`)) budgetAction(() => api("/api/budget/categories/" + c.id, { method: "DELETE" }));
        } }, "×")),
      c.percent !== null ? bar(c.percent, "cat:" + c.id) : null,
      el("details", {}, el("summary", {}, "Edit budget"), edit)));
  });
  if (s.uncategorized) sec.append(el("p", { class: "muted" }, `Uncategorized spending: ${peso(s.uncategorized)}`));
  sec.append(el("form", { class: "inline-form add", onsubmit: (e) => {
    e.preventDefault();
    const f = e.target.elements;
    budgetAction(() => api("/api/budget/categories", { method: "POST", body: { name: f.name.value, budget: f.budget.value, period: f.period.value } }));
  } },
    el("input", { name: "name", placeholder: "New category (e.g. Food)", required: "", "aria-label": "Category name" }),
    el("input", { name: "budget", type: "number", min: "0", step: "0.01", placeholder: "Budget (optional)", "aria-label": "Budget" }),
    el("select", { name: "period", "aria-label": "Budget period" }, new Option("per month", "month"), new Option("per week", "week")),
    el("button", { class: "primary" }, "Add category")));
  return sec;
}

function courseSpending(s) {
  if (!s.by_course.length) return el("div");
  return el("section", { class: "bsec" }, el("h3", {}, "Spending by course"),
    ...s.by_course.map((c) => el("div", { class: "line" }, el("span", {}, c.name), el("strong", {}, peso(c.spent)))));
}

function transactionList(s) {
  const sec = el("section", { class: "bsec" }, el("h3", {}, "Transactions"));
  if (!s.transactions.length) sec.append(el("p", { class: "empty" }, "Nothing recorded in this period yet."));
  s.transactions.forEach((t) => sec.append(el("div", { class: "tx" + (t.kind === "income" ? " in" : "") + (isFreshBudget("tx", t.id) ? " is-new" : "") },
    el("span", { class: "muted" }, shortDate(t.date)),
    el("span", { class: "tx-main" }, t.note || (t.kind === "income" ? "Income" : "Expense"),
      el("small", {}, [t.category, t.course, t.recurring ? "recurring" : ""].filter(Boolean).join(" · "))),
    el("strong", {}, (t.kind === "income" ? "+" : "−") + peso(t.amount)),
    el("button", { class: "del", "aria-label": "Delete transaction", onclick: () => {
      if (confirm("Delete this transaction?")) budgetAction(() => api("/api/budget/transactions/" + t.id, { method: "DELETE" }));
    } }, "×"))));
  return sec;
}

function goalsSection() {
  const sec = el("section", { class: "bsec" }, el("h3", {}, "Savings goals"));
  if (!budgetState.goals.length) sec.append(el("p", { class: "empty" }, "No goals yet. Try a laptop, a project component, or tuition."));
  budgetState.goals.forEach((g) => {
    const pct = g.target ? (g.saved / g.target) * 100 : 0;
    sec.append(el("div", { class: "cat-row" + (isFreshBudget("goal", g.id) ? " is-new" : "") },
      el("div", { class: "cat-line" }, el("strong", {}, g.name),
        el("span", { class: "muted" }, `${peso(g.saved)} of ${peso(g.target)} · ${Math.min(100, Math.round(pct))}%`),
        el("button", { class: "del", "aria-label": "Delete goal " + g.name, onclick: () => {
          if (confirm(`Delete goal "${g.name}"?`)) budgetAction(() => api("/api/budget/goals/" + g.id, { method: "DELETE" }));
        } }, "×")),
      bar(Math.min(100, pct), "goal:" + g.id),
      el("form", { class: "inline-form", onsubmit: (e) => {
        e.preventDefault();
        const amount = Number(e.target.elements.amount.value) * (e.submitter && e.submitter.value === "withdraw" ? -1 : 1);
        budgetAction(() => api(`/api/budget/goals/${g.id}/deposit`, { method: "POST", body: { amount } }));
      } },
        el("input", { name: "amount", type: "number", min: "0.01", step: "0.01", placeholder: "₱ Amount", required: "", "aria-label": "Amount for " + g.name }),
        el("button", { class: "primary", value: "add" }, "Add savings"),
        el("button", { class: "link", value: "withdraw" }, "Withdraw"))));
  });
  sec.append(el("form", { class: "inline-form add", onsubmit: (e) => {
    e.preventDefault();
    const f = e.target.elements;
    budgetAction(() => api("/api/budget/goals", { method: "POST", body: { name: f.name.value, target: f.target.value } }));
  } },
    el("input", { name: "name", placeholder: "New goal (e.g. Laptop)", required: "", "aria-label": "Goal name" }),
    el("input", { name: "target", type: "number", min: "0.01", step: "0.01", placeholder: "₱ Target", required: "", "aria-label": "Target amount" }),
    el("button", { class: "primary" }, "Add goal")));
  sec.append(el("p", { class: "muted" }, "Savings you add here are tracked separately from your transactions."));
  return sec;
}

function recurringSection() {
  const sec = el("section", { class: "bsec" }, el("h3", {}, "Recurring income"));
  if (!budgetState.recurring.length) sec.append(el("p", { class: "empty" }, "Add your allowance once and it is recorded automatically each week or month."));
  budgetState.recurring.forEach((r) => sec.append(el("div", { class: "line" + (isFreshBudget("rec", r.id) ? " is-new" : "") },
    el("span", {}, `${r.name} · ${peso(r.amount)} ${r.frequency}`),
    el("span", { class: "muted" }, "next " + shortDate(r.next_date)),
    el("button", { class: "del", "aria-label": "Delete " + r.name, onclick: () => {
      if (confirm(`Stop "${r.name}"? Payments already recorded stay.`)) budgetAction(() => api("/api/budget/recurring/" + r.id, { method: "DELETE" }));
    } }, "×"))));
  sec.append(el("form", { class: "inline-form add", onsubmit: (e) => {
    e.preventDefault();
    const f = e.target.elements;
    budgetAction(() => api("/api/budget/recurring", { method: "POST", body: {
      name: f.name.value, amount: f.amount.value, frequency: f.frequency.value, start_date: f.start_date.value } }));
  } },
    el("input", { name: "name", placeholder: "Allowance", required: "", "aria-label": "Name" }),
    el("input", { name: "amount", type: "number", min: "0.01", step: "0.01", placeholder: "₱ Amount", required: "", "aria-label": "Amount" }),
    el("select", { name: "frequency", "aria-label": "How often" }, new Option("weekly", "weekly"), new Option("monthly", "monthly")),
    el("input", { name: "start_date", type: "date", value: todayISO(), required: "", "aria-label": "First payment date" }),
    el("button", { class: "primary" }, "Add")));
  sec.append(el("p", { class: "muted" }, "A first payment date in the past records the missed payments up to today."));
  return sec;
}
