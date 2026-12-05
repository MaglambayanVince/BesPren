"""Finds the useful pieces in a message: dates, money, numbers, courses, categories.
Plain Python, no libraries. Understands English and common Filipino/Taglish words."""
import re
from calendar import monthrange
from datetime import date, timedelta

WEEKDAYS = {"monday": 0, "mon": 0, "lunes": 0, "tuesday": 1, "tue": 1, "tues": 1, "martes": 1,
            "wednesday": 2, "wed": 2, "miyerkules": 2, "thursday": 3, "thu": 3, "thurs": 3, "huwebes": 3,
            "friday": 4, "fri": 4, "biyernes": 4, "saturday": 5, "sat": 5, "sabado": 5,
            "sunday": 6, "sun": 6, "linggo": 6}
MONTHS = {"january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4,
          "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9,
          "sept": 9, "sep": 9, "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12}
MONTH_RE = "|".join(sorted(MONTHS, key=len, reverse=True))
WEEKDAY_RE = "|".join(sorted(WEEKDAYS, key=len, reverse=True))

# words that mean a spending category (English + Filipino); mapped to a group name
CATEGORY_WORDS = {
    "food": ["food", "meal", "meals", "lunch", "dinner", "breakfast", "snack", "snacks", "pagkain", "kain", "ulam", "merienda", "coffee"],
    "transport": ["transport", "fare", "jeep", "jeepney", "bus", "grab", "pamasahe", "pasahe", "commute", "tricycle"],
    "load": ["load", "internet", "wifi", "data"],
    "supplies": ["supplies", "printing", "materials", "components", "sensors", "notebook", "kuryente"],
}
CATEGORY_LOOKUP = {w: group for group, words in CATEGORY_WORDS.items() for w in words}
HIGH_PRIORITY = re.compile(r"\b(urgent|important|high priority|asap|mahalaga|importante)\b", re.I)
MONEY = re.compile(r"(?:₱|\bphp\.?\s?|\bp(?=\d))\s?(\d[\d,]*(?:\.\d+)?)|(\d[\d,]*(?:\.\d+)?)\s?(?:pesos?\b|php\b|piso\b|₱)")
GENERIC_CODE = re.compile(r"\b(?!(?:get|got|need|reach|score|have|for|the|and|with|paid|buy|spent|spend|php|pesos|total|task|week|day|days|in|to)\b)[a-z]{2,7}(?:-?\d{2,3}[a-z]?|\s\d{3}[a-z]?)\b")
NUMBER = re.compile(r"\b\d+(?:\.\d+)?\b")


class When:
    def __init__(self, start, end, label, single, spans):
        self.start, self.end, self.label, self.single, self.spans = start, end, label, single, spans


def nice(d, today):
    if d == today: return "today"
    if d == today + timedelta(days=1): return "tomorrow"
    if d == today - timedelta(days=1): return "yesterday"
    return f"{d:%a, %b} {d.day}"


def _safe(y, m, d):
    try: return date(y, m, d)
    except ValueError: return None


def _fix_year(d, today):
    return d.replace(year=d.year + 1) if d < today - timedelta(days=60) else d


def find_when(low, today):
    """Returns a When for the first date or range in the (lowercase) text, or None."""
    nxt_mon = today + timedelta(days=7 - today.weekday())
    nxt_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
    one = lambda d, label=None: (d, d, label or f"on {nice(d, today)}", True)

    def weekday(m):
        target = WEEKDAYS[m.group(2)]
        d = today + timedelta(days=(target - today.weekday()) % 7 or 7)
        return one(d)

    def month_day(m):
        d = _safe(int(m.group(3)) if m.group(3) else today.year, MONTHS[m.group(1)], int(m.group(2)))
        return one(_fix_year(d, today) if d and not m.group(3) else d) if d else None

    def day_month(m):
        d = _safe(int(m.group(3)) if m.group(3) else today.year, MONTHS[m.group(2)], int(m.group(1)))
        return one(_fix_year(d, today) if d and not m.group(3) else d) if d else None

    def slash(m):
        year = int(m.group(3)) + (2000 if m.group(3) and len(m.group(3)) == 2 else 0) if m.group(3) else today.year
        d = _safe(year, int(m.group(1)), int(m.group(2)))
        return one(_fix_year(d, today) if d and not m.group(3) else d) if d else None

    def in_n(m):
        n = int(m.group(1)) * (7 if m.group(2) in ("week", "weeks", "linggo") else 1)
        return one(today + timedelta(days=n))

    rules = [
        (r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", lambda m: (lambda d: one(d) if d else None)(_safe(int(m.group(1)), int(m.group(2)), int(m.group(3))))),
        (rf"\b({MONTH_RE})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s*(\d{{4}}))?", month_day),
        (rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({MONTH_RE})\b(?:,?\s*(\d{{4}}))?", day_month),
        (r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", slash),
        (r"\b(?:in|after|sa loob ng)\s+(\d{1,2})\s+(days?|araw|weeks?|linggo)\b", in_n),
        (r"\b(?:sa )?(?:next week|susunod na linggo|nxt week)\b", lambda m: (nxt_mon, nxt_mon + timedelta(days=6), "next week", False)),
        (r"\b(?:this week|ngayong linggo|ngayong week|rest of the week)\b", lambda m: (today, today + timedelta(days=6), "this week", False)),
        (r"\b(?:next month|susunod na buwan)\b", lambda m: (nxt_month, nxt_month.replace(day=monthrange(nxt_month.year, nxt_month.month)[1]), "next month", False)),
        (r"\b(?:this month|ngayong buwan)\b", lambda m: (today, today.replace(day=monthrange(today.year, today.month)[1]), "this month", False)),
        (r"\b(?:tomorrow|tmrw|tomorow|bukas)\b", lambda m: one(today + timedelta(days=1), "tomorrow")),
        (r"\b(?:yesterday|kahapon)\b", lambda m: one(today - timedelta(days=1), "yesterday")),
        (r"\b(?:today|tonight|ngayong araw|ngayong gabi|ngayon)\b", lambda m: one(today, "today")),
        (rf"\b(?:(this|next|sa susunod na|sa|on|by)\s+)?({WEEKDAY_RE})\b", weekday),
    ]
    found = []
    for pattern, resolve in rules:
        for m in re.finditer(pattern, low):
            if any(m.start() < e and m.end() > s for s, e, _ in found):
                continue
            res = resolve(m)
            if res:
                found.append((m.start(), m.end(), res))
    if not found:
        return None
    found.sort(key=lambda f: f[0])
    start, end, label, single = found[0][2]
    return When(start, end, label, single, [(s, e) for s, e, _ in found])


def _loose(text):
    return r"[\s\-_]*".join(re.escape(ch) for ch in re.sub(r"[\s\-_]+", "", text))


def course_patterns(course):
    pats = []
    if course.code and course.code.strip():
        pats.append(r"\b" + _loose(course.code.lower()) + r"\b")
    name = (course.name or "").lower().strip()
    if name:
        pats.append(r"\b" + r"\s+".join(re.escape(w) for w in name.split()) + r"\b")
        pats += [r"\b" + re.escape(w) + r"\b" for w in re.findall(r"[a-z]{6,}", name)]
    return pats


class Parsed:
    def __init__(self):
        self.text = self.masked = ""
        self.when = self.money = self.course = self.category = None
        self.numbers, self.spans, self.cat_hit, self.high = [], [], False, False


def parse(text, courses=(), categories=(), today=None):
    today = today or date.today()
    low = text.lower()
    p = Parsed()
    p.text = text
    spans = p.spans                      # (start, end, placeholder)
    free = lambda s, e: all(e <= a or s >= b for a, b, _ in spans)

    p.when = find_when(low, today)
    if p.when:
        spans += [(s, e, "<date>") for s, e in p.when.spans]
    for m in MONEY.finditer(low):
        if free(m.start(), m.end()):
            p.money = p.money if p.money is not None else float((m.group(1) or m.group(2)).replace(",", ""))
            spans.append((m.start(), m.end(), "<money>"))
    for course in courses:
        for pat in course_patterns(course):
            m = next((m for m in re.finditer(pat, low) if free(m.start(), m.end())), None)
            if m:
                p.course = p.course or course
                spans.append((m.start(), m.end(), "<course>"))
                break
    for m in GENERIC_CODE.finditer(low):
        if free(m.start(), m.end()):
            spans.append((m.start(), m.end(), "<course>"))
    for m in NUMBER.finditer(low):
        if free(m.start(), m.end()):
            p.numbers.append(float(m.group()))
            spans.append((m.start(), m.end(), "<num>"))
    if p.money is not None:
        p.numbers.insert(0, p.money)

    cat_words = dict(CATEGORY_LOOKUP)
    for c in categories:
        for w in re.findall(r"[a-zñ]{3,}", c.name.lower()):
            cat_words.setdefault(w, w)
    hits = []
    for m in re.finditer(r"[a-zñ]+", low):
        if m.group() in cat_words and free(m.start(), m.end()):
            hits.append(m.group())
            spans.append((m.start(), m.end(), "<cat>"))
    p.cat_hit = bool(hits)
    for c in categories:
        name = c.name.lower()
        name_words = re.findall(r"[a-zñ]{3,}", name)
        if name in low or any(w in hits for w in name_words) or any(CATEGORY_LOOKUP.get(h) in name_words or CATEGORY_LOOKUP.get(h) in name for h in hits if CATEGORY_LOOKUP.get(h)):
            p.category = c
            break
    p.high = bool(HIGH_PRIORITY.search(text))

    masked, pos = [], 0
    for s, e, ph in sorted(spans):
        masked += [low[pos:s], ph]
        pos = e
    masked.append(low[pos:])
    p.masked = "".join(masked)
    return p
