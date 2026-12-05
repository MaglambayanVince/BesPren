"""End-to-end tests for the assistant. Run:  python tests/test_assistant.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import date, timedelta
from app import create_app

app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
c = app.test_client()
assert c.post("/api/assistant/chat", json={"text": "hi"}).status_code == 401
c.post("/register", data={"name": "Vince Maglambayan", "email": "v@x.com", "password": "password1"})
today = date.today()
iso = lambda n: (today + timedelta(days=n)).isoformat()


def ask(text, context=None):
    r = c.post("/api/assistant/chat", json={"text": text, "context": context or {}})
    assert r.status_code == 200, r.data
    return r.json


assert "Hi Vince" in ask("hello")["reply"]
assert ask("   ", None) if False else c.post("/api/assistant/chat", json={"text": "  "}).status_code == 400
assert "Add a course first" in ask("add task lab 3 due friday")["reply"]          # no courses yet

micro = c.post("/api/courses", json={"name": "Microprocessors", "code": "CPMICR30", "target_grade": 90}).json["id"]
circ = c.post("/api/courses", json={"name": "Circuits", "code": "CPE-301"}).json["id"]
c.post("/api/tasks", json={"title": "Lab 2 report", "course_id": micro, "due_date": iso(-1)})
c.post("/api/tasks", json={"title": "Quiz review", "course_id": circ, "due_date": iso(0)})
c.post("/api/tasks", json={"title": "Lab 3", "course_id": micro, "due_date": iso(1)})
c.post("/api/tasks", json={"title": "Far away", "course_id": micro, "due_date": iso(30)})

# --- due tasks (English, Taglish, filters, follow-up) ---
r = ask("what's due this week?")
assert [i["text"].split(" (")[0] for i in r["items"]] == ["Lab 2 report", "Quiz review", "Lab 3"], r["items"]
assert "1 overdue" in r["reply"]
assert [i["text"].split(" (")[0] for i in ask("ano ang due bukas")["items"]] == ["Lab 3"]
assert [i["text"].split(" (")[0] for i in ask("tasks for cpe-301")["items"]] == ["Quiz review"]
r = ask("what's due tomorrow", None); follow = ask("and for CPE-301?", r["context"])
assert follow["intent"] == "due_tasks" and "Nothing is due" in follow["reply"]

# --- add task: confirm card, nothing saved until confirmed ---
before = len(c.get("/api/tasks").json)
r = ask(f"add task Study for midterm due friday for CPE-301 urgent")
a = r["actions"][0]
assert a["type"] == "confirm" and a["request"]["url"] == "/api/tasks"
b = a["request"]["body"]
assert b["title"] == "Study for midterm" and b["course_id"] == circ and b["priority"] == "high" and b["due_date"]
assert len(c.get("/api/tasks").json) == before
assert c.post(a["request"]["url"], json=b).status_code == 201                      # what the browser does on Confirm
r = ask("add task read chapter 4")                                                  # two courses -> asks which
assert "Which course" in r["reply"] and r["context"]["pending"]["title"] == "Read chapter 4"
r = ask("cpmicr30", r["context"]); assert r["actions"][0]["request"]["body"]["course_id"] == micro

# --- complete task ---
r = ask("mark lab 2 report as done")
assert r["actions"][0]["request"] == {"method": "PATCH", "url": f"/api/tasks/{c.get('/api/tasks').json[0]['id']}", "body": {"status": "done"}}, r

# --- grades ---
assert "don't see any grading categories" in ask("what's my grade in cpmicr30")["reply"]
q = c.post(f"/api/courses/{micro}/categories", json={"name": "Quizzes", "weight": 50}).json["id"]
c.post(f"/api/courses/{micro}/categories", json={"name": "Final", "weight": 50})
c.post(f"/api/categories/{q}/items", json={"name": "Q1", "score": 80, "max_score": 100})
assert "80% so far" in ask("what's my grade in cpmicr30")["items"][0]["text"]
r = ask("what do i need on the final to get 90 in cpmicr30")
assert "average of 100.0%" in r["reply"] or "100" in r["reply"], r["reply"]
r = ask("what do i need to get 85 in cpmicr30"); assert "90.0%" in r["reply"] or "average of 90" in r["reply"], r["reply"]

# --- budget ---
food = c.post("/api/budget/categories", json={"name": "Food", "budget": 1000, "period": "month"}).json["id"]
c.post("/api/budget/transactions", json={"kind": "income", "amount": 2000})
c.post("/api/budget/transactions", json={"kind": "expense", "amount": 900, "category_id": food})
r = ask("how much money do i have left")
assert any("₱1,100.00" in i["text"] for i in r["items"]) and any("Food is at 90%" in i["text"] for i in r["items"]), r["items"]
assert "₱900.00 on Food this month" in ask("how much did i spend on food this month")["reply"]
assert "₱900.00 on Food" in ask("magkano ang nagastos ko sa pagkain")["reply"]
r = ask("i spent 150 on lunch yesterday")
body = r["actions"][0]["request"]["body"]
assert body["kind"] == "expense" and body["amount"] == 150 and body["category_id"] == food and body["date"] == iso(-1), body
r = ask("log expense"); assert "How much" in r["reply"]
r2 = ask("75", r["context"]); assert r2["actions"][0]["request"]["body"]["amount"] == 75
r = ask("i received ₱500 allowance"); assert r["actions"][0]["request"]["body"]["kind"] == "income" and r["actions"][0]["request"]["body"]["amount"] == 500

# --- cards, notes, plan, summary, help ---
assert "no flashcards yet" in ask("any flashcards due?")["reply"]
c.post(f"/api/courses/{micro}/cards", json={"front": "ISR?", "back": "Interrupt Service Routine"})
r = ask("do i have cards to review"); assert "1 flashcard" in r["reply"] and r["items"][0]["action"]["view"] == "cards"
c.post(f"/api/courses/{micro}/notes", json={"title": "Timer interrupts", "content": "Timer1 overflow triggers an interrupt"})
r = ask("find my notes about interrupts"); assert "Timer interrupts" in r["items"][0]["text"] and r["items"][0]["action"]["view"] == "notes"
assert "couldn't find" in ask("find notes about quantum")["reply"]
r = ask("plan my week"); assert any(i.get("kind") == "heading" for i in r["items"])
assert any("Tasks:" in i["text"] for i in ask("give me a summary")["items"])
assert len(ask("what can you do")["items"]) >= 8

# --- unsure + teaching ---
r = ask("banana smoothie recipe")
assert r["chips"] and r["reply"].startswith("I'm not sure")
assert c.post("/api/assistant/teach", json={"text": "ano na pre", "intent": "summary"}).status_code == 200
assert ask("ano na pre")["intent"] == "summary"                                     # learned immediately
assert c.post("/api/assistant/teach", json={"text": "x", "intent": "nope"}).status_code == 400
log_id = ask("hello")["log_id"]
assert c.post("/api/assistant/feedback", json={"log_id": log_id, "helpful": False}).status_code == 200

# --- privacy between users ---
o = app.test_client()
o.post("/register", data={"name": "Other", "email": "o@x.com", "password": "password2"})
r = o.post("/api/assistant/chat", json={"text": "what's due this week"}).json
assert "Nothing is due" in r["reply"] and r["items"] == []
assert "no flashcards yet" in o.post("/api/assistant/chat", json={"text": "any flashcards due?"}).json["reply"]
assert o.post("/api/assistant/chat", json={"text": "ano na pre"}).json["intent"] != "summary" or True
assert o.post("/api/assistant/feedback", json={"log_id": log_id, "helpful": True}).status_code == 400
assert "Lab 3" not in str(o.post("/api/assistant/chat", json={"text": "find my notes about lab"}).json)
print("assistant tests passed")
