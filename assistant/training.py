"""Example phrases the assistant learns from, in English and Filipino/Taglish.
Add more phrases here (or teach it in the chat) to make it understand you better."""

EXAMPLES = {
    "due_tasks": [
        "what assignments are still pending", "deadlines this week", "ano ang deadlines ko", "show deadlines for next week",
        "what's due this week", "what is due today", "any deadlines tomorrow", "show my tasks",
        "what do i have to do", "list my assignments due next week", "do i have anything due",
        "overdue tasks", "what's overdue", "upcoming deadlines", "tasks for cpe-301", "what are my pending tasks",
        "ano ang due ngayon", "ano ang due bukas", "may deadline ba ako ngayong linggo",
        "ano ang gagawin ko ngayon", "mga gawain ko", "ano ang mga pending ko", "ano ang mga due sa susunod na linggo",
    ],
    "add_task": [
        "add a new assignment due friday", "remind me to submit the form tomorrow", "magdagdag ka ng task sa biyernes", "add new task for cpe-301",
        "add task lab 3 due friday", "add a task submit report due tomorrow for cpe-301",
        "create assignment read chapter 4 by monday", "remind me to study for the quiz on friday",
        "new task finish project proposal", "add to my to-do list buy components", "put a task review notes due nov 15",
        "i need to submit the lab on friday add it", "add assignment circuits homework",
        "magdagdag ng task lab report bukas", "idagdag ang assignment sa cpe-301 sa biyernes",
        "gawa ng task para sa cpmicr30 due next week", "lagyan mo ng task ang quiz review",
    ],
    "complete_task": [
        "tapos na ako sa lab", "i already did the quiz review", "finished the project",
        "mark lab 2 as done", "i finished the lab report", "done with quiz review", "complete the task submit report",
        "check off lab 3", "mark finish project as complete", "i already submitted the assignment", "set lab 2 to done",
        "tapos na ang lab 2", "natapos ko na ang assignment", "tapos ko na yung report", "i-mark mo na tapos ang quiz review",
    ],
    "grade_status": [
        "what's my grade in cpe-301", "how am i doing in cpmicr30", "show my grades", "what is my current grade",
        "my standing in microprocessors", "am i passing cpe-301", "how are my grades", "grade so far", "check my grades",
        "gaano ang grade ko sa cpe-301", "ano ang grade ko", "kumusta ang grades ko", "ano ang standing ko sa cpmicr30",
    ],
    "grade_needed": [
        "what do i need on the final to get 90 in cpe-301", "what score do i need to reach 85",
        "how much do i need on the exam to get 90", "what should i get on the final", "can i still reach my target grade",
        "what do i need to pass cpmicr30", "target 90 in cpe-301 what do i need", "how many points do i need to get 95",
        "ano ang kailangan kong makuha sa final para sa 90", "kailangan kong score sa exam para 85",
        "magkano ang kailangan ko sa finals para maabot ang 90", "ano ang kailangan kong grade para pumasa",
    ],
    "budget_status": [
        "my spending this month", "how much am i spending", "whats my spending today",
        "how much money do i have left", "what's my balance", "how much did i spend this month", "budget this week",
        "how is my budget", "what's my budget left per day", "can i still spend today", "am i over budget",
        "spending summary", "income and expenses this month", "how much have i spent",
        "magkano na ang gastos ko ngayong buwan", "magkano pa ang pera ko", "ilan ang natitira sa budget ko",
        "magkano ang pwede kong gastusin ngayong araw", "kumusta ang budget ko", "magkano na nagastos ko",
    ],
    "spent_on": [
        "how much did i spend on food", "how much have i spent on food this week", "magkano ang nagastos ko sa pagkain",
        "transport spending this month", "total spent on load", "what did i spend on lunch today",
        "gaano karami gastos ko sa transport", "is my food budget okay", "how much for supplies this month",
        "magkano na ang gastos ko sa load", "spending on food", "how much on transport",
    ],
    "log_expense": [
        "record 60 pesos spent on snacks", "put 90 pesos for fare",
        "log 150 for food", "i spent 200 on lunch", "spent 50 on jeep", "add expense 300 supplies",
        "gumastos ako ng 150 sa pagkain", "nagbayad ako ng 500 sa load", "paid 120 for printing", "bought components for 450",
        "record expense 75 transport", "i spent ₱85 on snacks yesterday", "bumili ako ng materials ng 300", "nagastos ko 60 sa pamasahe",
    ],
    "log_income": [
        "add income from allowance 500", "received 1000 from allowance", "income 800 allowance",
        "i received 500 allowance", "add income 1000", "got 2000 from my parents", "log income 750",
        "i got paid 3000", "allowance of 500 received", "nakatanggap ako ng 500 allowance", "dagdag income 1000",
        "nagkaroon ako ng 800 na allowance", "record 1500 as income",
    ],
    "cards_due": [
        "ilan ang cards na i-rereview ko", "cards to review today",
        "do i have flashcards due", "any cards to review", "review my flashcards", "quiz me",
        "how many cards are due today", "start review", "flashcards for cpe-301", "test me on my cards",
        "may flashcards ba akong ire-review", "ilang cards ang due", "magreview tayo", "may i-rereview ba ako ngayon",
    ],
    "search_notes": [
        "find notes about spi", "search for adc in notes",
        "find my notes about interrupts", "search notes for timers", "do i have notes on pwm", "show notes about adc",
        "look up spi in my notes", "notes on cpmicr30", "where are my notes about uart", "find notes on registers",
        "hanapin ang notes ko tungkol sa timer", "may notes ba ako sa interrupts", "hanap ng notes about gpio", "ipakita ang notes ko sa cpe-301",
    ],
    "study_plan": [
        "gumawa ka ng plano para sa linggo", "plano ng pag-aaral ko", "help me organize my week",
        "plan my week", "make a study plan", "what should i study today", "help me plan my studies",
        "what should i focus on", "schedule my deadlines", "prioritize my tasks", "what should i do first",
        "gumawa ng study plan", "ano ang dapat kong unahin", "ano ang aaralin ko ngayon", "ayusin mo ang schedule ko",
    ],
    "summary": [
        "give me a summary", "how am i doing overall", "daily brief", "what's my status", "overview",
        "morning briefing", "catch me up", "give me an update", "what's going on today",
        "ano ang update", "buod ng araw ko", "ano ang meron ngayon", "kumusta ang lahat",
    ],
    "help": [
        "help", "what can you do", "how do you work", "commands", "what can i ask you", "how do i use this",
        "ano ang kaya mong gawin", "paano gamitin to", "ano ang pwede kong itanong",
    ],
    "greeting": ["hi", "hello", "hey", "good morning", "good evening", "kumusta", "musta", "hello po", "yo", "good afternoon"],
    "thanks": ["thanks", "thank you", "salamat", "ok thanks", "thank you so much", "salamat po", "great thanks", "ayos salamat"],
}

LABELS = {
    "due_tasks": "What's due", "add_task": "Add a task", "complete_task": "Mark a task done",
    "grade_status": "My grades", "grade_needed": "What I need to reach a grade", "budget_status": "My budget",
    "spent_on": "Spending on a category", "log_expense": "Log an expense", "log_income": "Log income",
    "cards_due": "Flashcards to review", "search_notes": "Search my notes", "study_plan": "Plan my week",
    "summary": "Daily summary", "help": "What can you do",
}
