"""Measures how well the assistant understands phrases it was NOT trained on.
Run:  python tests/evaluate_intents.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from assistant.engine import base_model, confident
from assistant.entities import parse

HELD_OUT = [
    ("anything due on friday?", "due_tasks"), ("show me what's due tomorrow for cpe-301", "due_tasks"),
    ("what assignments do i still have", "due_tasks"), ("may due ba ako bukas", "due_tasks"), ("ano ang deadlines ko this week", "due_tasks"),
    ("please add task read chapter 5 due monday", "add_task"), ("add a new assignment for cpmicr30 due next friday", "add_task"),
    ("remind me to print the report tomorrow", "add_task"), ("magdagdag ka ng task quiz review sa biyernes", "add_task"),
    ("mark the lab report as done", "complete_task"), ("i finished lab 3", "complete_task"), ("tapos na ako sa quiz review", "complete_task"),
    ("what is my grade in cpe-301", "grade_status"), ("how are my grades looking", "grade_status"), ("ano ang grade ko sa microprocessors", "grade_status"),
    ("what do i need on the final for an 88", "grade_needed"), ("how much should i score on the exam to get 90", "grade_needed"),
    ("ano ang kailangan kong score para sa 85", "grade_needed"),
    ("how much money is left this month", "budget_status"), ("what's my spending this week", "budget_status"), ("magkano pa ang natitira sa pera ko", "budget_status"),
    ("how much did i spend on lunch this month", "spent_on"), ("magkano ang nagastos ko sa jeep", "spent_on"), ("what's my food spending today", "spent_on"),
    ("i spent 250 on food", "log_expense"), ("log 80 pesos for fare", "log_expense"), ("gumastos ako ng 100 sa meryenda", "log_expense"),
    ("add 500 income from allowance", "log_income"), ("i received 1200", "log_income"), ("nakatanggap ako ng 700", "log_income"),
    ("any flashcards to review today", "cards_due"), ("test me", "cards_due"), ("ilan ang cards na dapat i-review", "cards_due"),
    ("find notes about timers", "search_notes"), ("search my notes for gpio", "search_notes"), ("hanapin mo ang notes tungkol sa adc", "search_notes"),
    ("help me plan this week", "study_plan"), ("what should i work on first", "study_plan"), ("gawa ka ng plano para sa linggo ko", "study_plan"),
    ("how am i doing", "summary"), ("give me a quick update", "summary"), ("buod ng araw ko", "summary"),
    ("what can you help me with", "help"), ("hello there", "greeting"), ("good evening", "greeting"), ("thank you", "thanks"), ("maraming salamat", "thanks"),
]

FRESH = [  # written AFTER tuning, so this set gives the honest estimate
    ("what do i still need to submit", "due_tasks"), ("any deadlines coming up for cpmicr30", "due_tasks"), ("ano ang due ko sa biyernes", "due_tasks"),
    ("add task study for midterm due next monday", "add_task"), ("create a task for cpe-301 report by friday", "add_task"), ("magdagdag ng gawain para bukas", "add_task"),
    ("mark quiz review as finished", "complete_task"), ("natapos ko na ang lab 3", "complete_task"),
    ("how is my grade in cpe-301", "grade_status"), ("show me my standing in all courses", "grade_status"), ("ano ang grades ko ngayon", "grade_status"),
    ("what would i need on the finals to hit 92", "grade_needed"), ("how many points do i still need for 90 in cpmicr30", "grade_needed"),
    ("what is my balance this month", "budget_status"), ("magkano ang gastos ko ngayong linggo", "budget_status"), ("how much can i spend per day", "budget_status"),
    ("how much have i spent on transport this month", "spent_on"), ("magkano ang nagastos ko sa load", "spent_on"),
    ("i spent 120 on dinner", "log_expense"), ("paid 45 for jeepney fare", "log_expense"), ("bumili ako ng 200 na supplies", "log_expense"),
    ("log 1000 income from my allowance", "log_income"), ("received 600 allowance today", "log_income"),
    ("do i have cards to review", "cards_due"), ("may flashcards na due", "cards_due"),
    ("find my notes on interrupts", "search_notes"), ("may notes ba ako tungkol sa pwm", "search_notes"),
    ("make me a schedule for this week", "study_plan"), ("ano ang dapat kong gawin muna", "study_plan"),
    ("what is happening today", "summary"), ("quick summary please", "summary"),
    ("what do you do", "help"), ("hi", "greeting"), ("salamat", "thanks"),
]


def score(model, data):
    right, low, wrong = 0, [], []
    for text, expected in data:
        intent, conf, ranked = model.classify(parse(text).masked)
        if not confident(conf, ranked):
            low.append((text, expected, intent, conf))
        elif intent == expected:
            right += 1
        else:
            wrong.append((text, expected, intent, conf))
    return right, low, wrong


if __name__ == "__main__":
    model = base_model()
    for name, data in (("Set A (used while tuning)", HELD_OUT), ("Set B (written after tuning, honest estimate)", FRESH)):
        right, low, wrong = score(model, data)
        n = len(data)
        print(f"\n{name}: {n} phrases")
        print(f"  correct {right} ({right / n:.0%}) | unsure, so it asks (no harm) {len(low)} ({len(low) / n:.0%}) | wrong {len(wrong)} ({len(wrong) / n:.0%})")
        for t, e, i, c in low: print(f"    unsure  '{t}' wanted {e}, best guess {i} ({c:.2f})")
        for t, e, i, c in wrong: print(f"    WRONG   '{t}' wanted {e}, got {i} ({c:.2f})")
