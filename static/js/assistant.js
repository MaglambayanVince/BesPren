// Chat panel for the BesPren assistant. The answers come from /api/assistant/chat (plain Python on the server).
const bot = { context: {}, busy: false, open: false };
const STARTERS = ["What's due this week?", "Plan my week", "How much did I spend this month?", "Any flashcards due?", "Ano ang due bukas?"];

function botLog() { return $("#assistant-log"); }

function addMessage(who, ...children) {
  const box = el("div", { class: "msg " + who }, ...children);
  botLog().append(box);
  botLog().scrollTop = botLog().scrollHeight;
  return box;
}

function setAssistant(open) {
  bot.open = open;
  $("#assistant-panel").hidden = !open;
  $("#assistant-fab").hidden = open;
  $("#assistant-fab").setAttribute("aria-expanded", String(open));
  if (open) {
    if (!botLog().children.length) {
      addMessage("bot", el("p", {}, `${greeting()}! Ask me about your deadlines, grades, budget, flashcards, or notes. I understand English and Taglish.`));
    }
    $("#assistant-input").focus();
  } else {
    $("#assistant-fab").focus();
  }
}

async function sendToAssistant(text, echo = true) {
  text = text.trim();
  if (!text || bot.busy) return;
  bot.busy = true;
  if (echo) addMessage("user", el("p", {}, text));
  const typingBubble = addMessage("bot", Motion.typing());
  const started = Date.now();
  try {
    const r = await api("/api/assistant/chat", { method: "POST", body: { text, context: bot.context } });
    if (Motion.moves()) await Motion.sleep(Math.max(0, 450 - (Date.now() - started)));   // a short beat so the dots are seen
    typingBubble.remove();
    bot.context = r.context || {};
    renderAnswer(r, text);
  } catch (e) {
    typingBubble.remove();
    addMessage("bot", el("p", { class: "error" }, e.message));
  } finally {
    bot.busy = false;
  }
}

async function afterChange() {
  await refreshAll();
  if (state.page === "budget") loadBudget(); else if (state.page === "study") loadView();
}

function renderAnswer(r, userText) {
  const body = [el("p", {}, r.reply)];

  if (r.items && r.items.length) {
    body.push(el("ul", {}, ...r.items.map((i) => {
      const li = el("li", { class: i.kind || "" });
      if (i.action) li.append(el("button", { type: "button", class: "item-btn", onclick: () => runNavigate(i.action) }, i.text + "  →"));
      else li.append(i.text);
      return li;
    })));
  }

  (r.actions || []).forEach((a) => {
    if (a.type === "navigate") {
      body.push(el("div", { class: "btn-row" }, el("button", { type: "button", class: "chip-btn", onclick: () => runNavigate(a) }, a.label)));
    } else if (a.type === "confirm") {
      const card = el("div", { class: "confirm-card" });
      card.append(el("div", { class: "btn-row" },
        el("button", { type: "button", class: "primary small", onclick: () => runConfirm(a, card) }, a.label),
        el("button", { type: "button", class: "link", onclick: () => card.replaceChildren(el("span", { class: "muted" }, "Cancelled.")) }, "Cancel")));
      body.push(card);
    }
  });

  if (r.chips && r.chips.length) {
    body.push(el("div", { class: "btn-row" }, ...r.chips.map((c) =>
      el("button", { type: "button", class: "chip-btn", onclick: () => teachAndRetry(userText, c.intent) }, c.label))));
  }

  if (r.teach && r.log_id) {
    const more = el("div", { class: "feedback" });
    const ask = el("button", { type: "button", class: "link", onclick: () => {
      more.replaceChildren(el("span", { class: "muted" }, "What did you mean? "),
        ...r.teach.map((t) => el("button", { type: "button", class: "chip-btn", onclick: () => teachAndRetry(userText, t.intent) }, t.label)));
      api("/api/assistant/feedback", { method: "POST", body: { log_id: r.log_id, helpful: false } }).catch(() => {});
    } }, "Not what I meant?");
    more.append(ask);
    body.push(more);
  }
  addMessage("bot", ...body);
}

function runNavigate(a) {
  goTo({ page: a.page, course: a.course_id, view: a.view });
  if (window.matchMedia("(max-width: 760px)").matches) setAssistant(false);
}

async function runConfirm(a, card) {
  try {
    await api(a.request.url, { method: a.request.method, body: a.request.body });
    card.replaceChildren(Motion.check(), el("span", {}, "Done."));
    await afterChange();
  } catch (e) {
    card.replaceChildren(el("span", { class: "error" }, e.message));
  }
}

async function teachAndRetry(text, intent) {
  try {
    await api("/api/assistant/teach", { method: "POST", body: { text, intent } });
    addMessage("bot", el("p", {}, "Got it. I'll remember that phrase."));
    await sendToAssistant(text, false);
  } catch (e) {
    addMessage("bot", el("p", { class: "error" }, e.message));
  }
}

$("#assistant-fab").addEventListener("click", () => setAssistant(true));
$("#assistant-close").addEventListener("click", () => setAssistant(false));
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && bot.open) setAssistant(false); });
$("#assistant-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const input = $("#assistant-input");
  const text = input.value;
  input.value = "";
  sendToAssistant(text);
});
$("#assistant-chips").replaceChildren(...STARTERS.map((s) =>
  el("button", { type: "button", onclick: () => sendToAssistant(s) }, s)));
