// Notes view: course notes written in Markdown (live preview, autosave, tags, search) and course files.
const noteState = { fresh: null, freshFiles: null, notes: [], files: [], selectedId: null, q: "", tag: "", courseId: null, timer: null, searchTimer: null };

const fmtSize = (n) => n < 1024 ? n + " B" : n < 1048576 ? (n / 1024).toFixed(0) + " KB" : (n / 1048576).toFixed(1) + " MB";
const fmtStamp = (iso) => new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });

async function loadNotes() {
  if (!state.filter) return;
  if (noteState.courseId !== state.filter) {
    Object.assign(noteState, { courseId: state.filter, selectedId: null, q: "", tag: "" });
    buildNotesShell();
  }
  try {
    await Promise.all([fetchNotes(), fetchFiles()]);
    showError(null);
  } catch (e) { showError(e); }
}

async function fetchNotes() {
  const params = new URLSearchParams();
  if (noteState.q) params.set("q", noteState.q);
  noteState.notes = await api(`/api/courses/${noteState.courseId}/notes?` + params);
  noteState.fresh = Motion.track(`note:${noteState.courseId}:${noteState.q}`, noteState.notes.map((x) => x.id));
  renderNoteList();
  noteState.fresh = null;
}

async function fetchFiles() {
  noteState.files = await api(`/api/courses/${noteState.courseId}/files`);
  noteState.freshFiles = Motion.track("file:" + noteState.courseId, noteState.files.map((x) => x.id));
  renderFiles();
  noteState.freshFiles = null;
}

function buildNotesShell() {
  const root = $("#notes-view");
  const search = el("input", { type: "search", placeholder: "Search notes", "aria-label": "Search notes" });
  search.addEventListener("input", () => {
    clearTimeout(noteState.searchTimer);
    noteState.searchTimer = setTimeout(async () => {
      noteState.q = search.value.trim();
      try { await fetchNotes(); } catch (e) { showError(e); }
    }, 250);
  });
  const newBtn = el("button", { class: "primary", onclick: createNote }, "New note");
  const side = el("aside", { class: "note-side" },
    el("div", { class: "note-tools" }, search, newBtn),
    el("div", { id: "tag-chips", class: "chips" }),
    el("div", { id: "note-list", class: "note-list" }));
  const editor = el("section", { id: "note-editor", class: "note-editor" });
  const files = el("section", { id: "course-files", class: "files" });
  root.replaceChildren(el("div", { class: "notes-layout" }, side, editor), files);
  renderEditor();
}

function renderNoteList() {
  const chipBox = $("#tag-chips");
  const all = [...new Set(noteState.notes.flatMap((n) => n.tags))].sort();
  chipBox.replaceChildren(...all.map((t) => el("button", {
    class: "chip-btn", "aria-pressed": String(noteState.tag === t),
    onclick: () => { noteState.tag = noteState.tag === t ? "" : t; renderNoteList(); } }, "#" + t)));

  const list = $("#note-list");
  const shown = noteState.notes.filter((n) => !noteState.tag || n.tags.includes(noteState.tag));
  if (!shown.length) {
    list.replaceChildren(el("p", { class: "empty" }, noteState.q || noteState.tag ? "No notes match." : "No notes yet. Click New note to start."));
    return;
  }
  list.replaceChildren(...shown.map((n) => {
    const btn = el("button", { class: "note-item", "aria-current": String(n.id === noteState.selectedId), "data-id": n.id,
      onclick: () => selectNote(n.id) },
      el("strong", {}, n.title),
      el("span", {}, [n.topic, fmtStamp(n.updated_at)].filter(Boolean).join(" · ")));
    if (noteState.fresh && noteState.fresh.has(n.id)) btn.classList.add("is-new");
    return btn;
  }));
}

async function selectNote(id) {
  await flushSave();
  noteState.selectedId = id;
  renderNoteList();
  renderEditor();
}

async function createNote() {
  try {
    await flushSave();
    const note = await api(`/api/courses/${noteState.courseId}/notes`, { method: "POST", body: { title: "Untitled note" } });
    noteState.q = ""; $("#notes-view input[type=search]").value = "";
    noteState.selectedId = note.id;
    await fetchNotes();
    renderEditor();
    $("#note-editor input[name=title]").select();
  } catch (e) { showError(e); }
}

let pendingSave = null;
function flushSave() {
  if (!pendingSave) return Promise.resolve();
  clearTimeout(noteState.timer);
  const run = pendingSave;
  pendingSave = null;
  return run();
}

function renderEditor() {
  const box = $("#note-editor");
  const note = noteState.notes.find((n) => n.id === noteState.selectedId);
  if (!note) {
    box.replaceChildren(el("p", { class: "empty" }, "Select a note, or create a new one. Notes are written in Markdown and save automatically."));
    return;
  }
  const f = {
    title: el("input", { name: "title", value: note.title, "aria-label": "Title", class: "note-title" }),
    topic: el("input", { name: "topic", value: note.topic, placeholder: "Lecture or topic (e.g. Week 5: Interrupts)", "aria-label": "Topic" }),
    tags: el("input", { name: "tags", value: note.tags.join(", "), placeholder: "Tags, separated by commas", "aria-label": "Tags" }),
    content: el("textarea", { name: "content", "aria-label": "Note text in Markdown", spellcheck: "true",
      placeholder: "# Heading\n- bullet\n**bold**, `code`\n\n```\ncode block\n```" }),
  };
  f.content.value = note.content;
  const preview = el("div", { class: "preview", "aria-label": "Preview" });
  preview.innerHTML = mdToHtml(note.content);
  const status = el("span", { class: "save-status", role: "status" }, "Saved");

  const save = async () => {
    status.textContent = "Saving…";
    status.dataset.state = "saving";
    try {
      const updated = await api("/api/notes/" + note.id, { method: "PATCH", body: {
        title: f.title.value, topic: f.topic.value, tags: f.tags.value, content: f.content.value } });
      Object.assign(note, updated);
      status.textContent = "Saved";
      status.dataset.state = "saved";
      renderNoteList();
    } catch (e) { status.textContent = "Not saved"; status.dataset.state = "error"; showError(e); }
  };
  const onInput = () => {
    status.textContent = "Unsaved changes";
    status.dataset.state = "dirty";
    preview.innerHTML = mdToHtml(f.content.value);
    pendingSave = save;
    clearTimeout(noteState.timer);
    noteState.timer = setTimeout(flushSave, 800);
  };
  Object.values(f).forEach((x) => x.addEventListener("input", onInput));

  const del = el("button", { class: "link danger", onclick: async () => {
    if (!confirm(`Delete "${note.title}"?`)) return;
    pendingSave = null; clearTimeout(noteState.timer);
    try {
      await api("/api/notes/" + note.id, { method: "DELETE" });
      noteState.selectedId = null;
      await fetchNotes(); renderEditor();
    } catch (e) { showError(e); }
  } }, "Delete note");

  const make = el("button", { class: "link", onclick: async () => {
    try {
      await flushSave();
      const r = await api(`/api/notes/${note.id}/cards`, { method: "POST" });
      status.textContent = r.created
        ? `Created ${r.created} card${r.created === 1 ? "" : "s"}` + (r.skipped ? `, ${r.skipped} already existed` : "")
        : r.skipped ? "Those cards already exist" : "No cards found. Write Q: / A: lines or term :: definition.";
    } catch (e) { showError(e); }
  } }, "Make flashcards");

  box.replaceChildren(
    f.title,
    el("div", { class: "meta-row" }, f.topic, f.tags),
    el("div", { class: "split" },
      el("label", {}, el("span", {}, "Markdown"), f.content),
      el("div", {}, el("span", { class: "split-label" }, "Preview"), preview)),
    el("div", { class: "editor-foot" }, status, el("div", { class: "foot-actions" }, make, del)));
}

function renderFiles() {
  const box = $("#course-files");
  const input = el("input", { type: "file", name: "file", "aria-label": "Choose a file" });
  const form = el("form", { class: "upload", onsubmit: async (e) => {
    e.preventDefault();
    if (!input.files.length) { showError(new Error("Choose a file to upload.")); return; }
    const body = new FormData();
    body.append("file", input.files[0]);
    try {
      const res = await fetch(`/api/courses/${noteState.courseId}/files`, { method: "POST", body });
      if (res.status === 401) { location.href = "/login"; return; }
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Upload failed.");
      input.value = ""; showError(null); await fetchFiles();
    } catch (err) { showError(err); }
  } }, input, el("button", { class: "primary" }, "Upload"));

  const rows = noteState.files.length ? noteState.files.map((a) => el("div", { class: "file" + (noteState.freshFiles && noteState.freshFiles.has(a.id) ? " is-new" : "") },
    el("a", { href: "/api/files/" + a.id, target: "_blank", rel: "noopener" }, a.filename),
    el("span", { class: "muted" }, fmtSize(a.size) + " · " + fmtStamp(a.uploaded_at)),
    el("button", { class: "del", "aria-label": "Delete " + a.filename, onclick: async () => {
      if (!confirm(`Delete "${a.filename}"?`)) return;
      try { await api("/api/files/" + a.id, { method: "DELETE" }); await fetchFiles(); } catch (e) { showError(e); }
    } }, "×")))
    : [el("p", { class: "empty" }, "No files yet. Upload lecture PDFs, slides, or photos of the board (up to 25 MB each).")];

  box.replaceChildren(el("h3", {}, "Course files"), form, ...rows);
}
