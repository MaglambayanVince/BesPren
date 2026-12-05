// Cards view: flashcards with spaced repetition (SM-2). Cards accept Markdown, so code blocks work.
const cardState = { fresh: null, busy: false, enter: false, courseId: null, cards: [], summary: { total: 0, due: 0 },
  reviewing: false, queue: [], done: 0, total: 0, revealed: false };

async function loadCards() {
  if (!state.filter) return;
  if (cardState.courseId !== state.filter) {
    Object.assign(cardState, { courseId: state.filter, reviewing: false, queue: [] });
    buildCardsShell();
  }
  try { await fetchCards(); showError(null); } catch (e) { showError(e); }
}

async function fetchCards() {
  const data = await api(`/api/courses/${cardState.courseId}/cards`);
  cardState.cards = data.cards;
  cardState.summary = data.summary;
  cardState.fresh = Motion.track("card:" + cardState.courseId, data.cards.map((x) => x.id));
  renderCardSummary();
  renderCardList();
  cardState.fresh = null;
}

function buildCardsShell() {
  $("#cards-view").replaceChildren(
    el("section", { id: "card-summary", class: "card-summary" }),
    el("section", { id: "card-review", class: "review", hidden: "" }),
    el("form", { id: "card-add", class: "card-add", onsubmit: addCard },
      el("h3", {}, "Add a card"),
      el("label", {}, "Front (question)", el("textarea", { name: "front", rows: "2", required: "" })),
      el("label", {}, "Back (answer)", el("textarea", { name: "back", rows: "3", required: "" })),
      el("button", { class: "primary" }, "Add card"),
      el("p", { class: "muted" }, "Tip: in a note, write Q: question then A: answer on the next line, or term :: definition, then use Make flashcards in the note editor.")),
    el("section", { id: "card-list", class: "card-list" }));
  renderReview();
}

function renderCardSummary() {
  const { total, due } = cardState.summary;
  const start = el("button", { class: "primary", onclick: startReview }, due ? `Start review (${due})` : "Start review");
  if (!due) start.disabled = true;
  $("#card-summary").replaceChildren(
    el("div", { class: "big" }, (() => { const n = el("span", { class: "num" }); Motion.count(n, due, { key: "cards-due:" + cardState.courseId }); return n; })(), el("span", { class: "cap" }, due === 1 ? "card due today" : "cards due today")),
    el("p", {}, total ? `${total} card${total === 1 ? "" : "s"} in this course.` : "No cards yet. Add one below or make them from a note."),
    start);
}

function renderCardList() {
  const box = $("#card-list");
  if (!cardState.cards.length) { box.replaceChildren(); return; }
  box.replaceChildren(el("h3", {}, "All cards"), ...cardState.cards.map((c) => {
    const n = daysUntil(c.due_date);
    const when = n <= 0 ? "Due now" : n === 1 ? "Due tomorrow" : `Due in ${n} days`;
    return el("div", { class: "card-row" + (cardState.fresh && cardState.fresh.has(c.id) ? " is-new" : "") },
      el("span", { class: "front" }, c.front),
      el("span", { class: "muted" }, when),
      el("button", { class: "del", "aria-label": "Delete card", onclick: async () => {
        if (!confirm("Delete this card?")) return;
        try { await api("/api/cards/" + c.id, { method: "DELETE" }); await fetchCards(); } catch (e) { showError(e); }
      } }, "×"));
  }));
}

async function addCard(e) {
  e.preventDefault();
  const f = e.target.elements;
  try {
    await api(`/api/courses/${cardState.courseId}/cards`, { method: "POST", body: { front: f.front.value, back: f.back.value } });
    e.target.reset(); showError(null); await fetchCards(); f.front.focus();
  } catch (err) { showError(err); }
}

async function startReview() {
  try {
    const due = await api(`/api/courses/${cardState.courseId}/cards/due`);
    if (!due.length) return;
    Object.assign(cardState, { reviewing: true, queue: due, done: 0, total: due.length, revealed: false });
    renderReview();
  } catch (e) { showError(e); }
}

function renderReview() {
  const box = $("#card-review");
  box.hidden = !cardState.reviewing;
  $("#card-add").hidden = cardState.reviewing;
  $("#card-list").hidden = cardState.reviewing;
  $("#card-summary").hidden = cardState.reviewing;
  if (!cardState.reviewing) return;

  const card = cardState.queue[0];
  if (!card) {
    box.replaceChildren(el("h3", {}, "Done for now"),
      el("p", {}, `You reviewed ${cardState.total} card${cardState.total === 1 ? "" : "s"}. Come back when more are due.`),
      el("button", { class: "primary", onclick: endReview }, "Back to cards"));
    return;
  }
  const face = (cls, label, md) => {
    const d = el("div", { class: "preview" });
    d.innerHTML = mdToHtml(md);
    return el("div", { class: "face " + cls }, el("span", { class: "split-label" }, label), d);
  };
  const flip = el("div", { class: "flip" + (cardState.revealed ? " flipped" : "") + (cardState.enter ? " slide-in" : "") },
    el("div", { class: "flip-inner" }, face("front", "Question", card.front), face("back", "Answer", card.back)));
  cardState.enter = false;
  box.replaceChildren(
    el("p", { class: "muted" }, `${cardState.done} of ${cardState.total} done · ${cardState.queue.length} left`),
    flip,
    el("div", { class: "controls" }, ...reviewControls(card)),
    el("button", { class: "link", onclick: endReview }, "End session"));
}

function reviewControls(card) {
  if (!cardState.revealed) return [el("button", { class: "primary", onclick: reveal }, "Show answer (Space)")];
  const rate = (key, label, n) => el("button", { class: "rate rate-" + key, onclick: () => rateCard(key) },
    el("span", {}, `${n}. ${label}`), el("small", {}, card.previews[key]));
  return [el("div", { class: "rates" }, rate("again", "Again", 1), rate("hard", "Hard", 2), rate("good", "Good", 3), rate("easy", "Easy", 4))];
}

function reveal() {
  const card = cardState.queue[0];
  if (!card || cardState.revealed) return;
  cardState.revealed = true;
  const flip = $("#card-review .flip");
  if (flip) flip.classList.add("flipped");               // the same element stays on screen, so the flip animates
  $("#card-review .controls").replaceChildren(...reviewControls(card));
}

async function rateCard(rating) {
  const card = cardState.queue[0];
  if (!card || cardState.busy) return;
  cardState.busy = true;
  try {
    const updated = await api(`/api/cards/${card.id}/review`, { method: "POST", body: { rating } });
    await Motion.leave($("#card-review .flip"), "slide-out", 280);
    cardState.queue.shift();
    if (rating === "again") cardState.queue.push(updated); else cardState.done++;
    cardState.revealed = false;
    cardState.enter = true;
    renderReview();
  } catch (e) { showError(e); } finally { cardState.busy = false; }
}

async function endReview() {
  cardState.reviewing = false;
  renderReview();
  try { await fetchCards(); } catch (e) { showError(e); }
}

document.addEventListener("keydown", (e) => {
  if (!cardState.reviewing || cardState.busy || state.view !== "cards" || state.page !== "study" || e.ctrlKey || e.metaKey || e.altKey) return;
  if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
  if (!cardState.queue.length) return;
  if (!cardState.revealed && (e.key === " " || e.key === "Enter")) { e.preventDefault(); reveal(); }
  else if (cardState.revealed && "1234".includes(e.key) && e.key) rateCard(["again", "hard", "good", "easy"][Number(e.key) - 1]);
});
