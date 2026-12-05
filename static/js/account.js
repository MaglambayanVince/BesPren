// Top-bar menus: account (password, export, delete) and feedback. Also closes any open menu when you click away.
document.addEventListener("click", (e) => {
  document.querySelectorAll("details.pop[open]").forEach((d) => { if (!d.contains(e.target)) d.open = false; });
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") document.querySelectorAll("details.pop[open]").forEach((d) => { d.open = false; });
});

function setNote(el, text, bad = false) {
  el.textContent = text;
  el.classList.toggle("warn", bad);
}

$("#feedback-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target.elements, note = $("#feedback-note");
  try {
    await api("/api/feedback", { method: "POST", body: { kind: f.kind.value, message: f.message.value, page: `${state.page}/${state.view}` } });
    f.message.value = "";
    setNote(note, "Thank you! Your feedback was sent.");
  } catch (err) { setNote(note, err.message, true); }
});

$("#password-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target.elements, note = $("#account-note");
  try {
    await api("/api/account/password", { method: "POST", body: { current: f.current.value, new: f.new.value } });
    e.target.reset();
    setNote(note, "Password changed.");
  } catch (err) { setNote(note, err.message, true); }
});

$("#delete-account").addEventListener("click", async () => {
  if (!confirm("Delete your account and ALL your data permanently? This cannot be undone.")) return;
  const password = prompt("Type your password to confirm:");
  if (!password) return;
  try {
    await api("/api/account", { method: "DELETE", body: { password } });
    location.href = "/login";
  } catch (err) { setNote($("#account-note"), err.message, true); }
});
