"""Core attendance logic.

Nothing in this file calls input() or print(), so the same functions can be
used by the terminal menu today and by a website or bot later. Every function
takes the data dictionary as its first argument instead of using globals, so
a web app can keep one data dictionary per user.
"""

from datetime import date, datetime
from math import floor

REQUIRED = 0.75       # minimum attendance (75%)
WARN_BELOW = 0.80     # show a WARNING label under 80%
DATE_FORMAT = "%Y-%m-%d"
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"]


def new_data():
    """An empty data dictionary. This is the whole state of the app."""
    return {
        "subjects": {},
        "deadlines": [],
        "timetable": {},
        "meta": {"last_marked": ""},
    }


# ---------- subjects ----------

def get_subject(data, name):
    """Return a subject's counts, or raise ValueError if it doesn't exist."""
    if name not in data["subjects"]:
        raise ValueError(f"Subject '{name}' doesn't exist.")
    return data["subjects"][name]


def add_subject(data, name):
    name = name.strip()
    if not name:
        raise ValueError("Subject name can't be empty.")
    if name in data["subjects"]:
        raise ValueError(f"{name} already exists.")
    data["subjects"][name] = {"attended": 0, "total": 0}
    return name


def remove_subject(data, name):
    get_subject(data, name)
    del data["subjects"][name]
    for day in data["timetable"]:
        if name in data["timetable"][day]:
            data["timetable"][day].remove(name)


def mark_class(data, name, present):
    subject = get_subject(data, name)
    subject["total"] += 1
    if present:
        subject["attended"] += 1


# ---------- attendance maths ----------

def percentage(data, name):
    subject = get_subject(data, name)
    if subject["total"] == 0:
        return 0
    return subject["attended"] / subject["total"] * 100


def can_skip(data, name):
    """How many more classes can be missed while staying at 75% or above."""
    subject = get_subject(data, name)
    skip = floor(subject["attended"] / REQUIRED - subject["total"])
    return max(0, skip)


def classes_needed(data, name):
    """How many classes in a row must be attended to reach 75%."""
    subject = get_subject(data, name)
    attended = subject["attended"]
    total = subject["total"]
    if total == 0:
        return 0
    y = 0
    while (attended + y) / (total + y) < REQUIRED:
        y += 1
    return y


def status_label(data, name):
    if get_subject(data, name)["total"] == 0:
        return "NO DATA"
    pct = percentage(data, name)
    if pct < REQUIRED * 100:
        return "DANGER"
    elif pct < WARN_BELOW * 100:
        return "WARNING"
    return "OK"


def subject_stats(data, name):
    """Everything a front end needs to display one subject."""
    subject = get_subject(data, name)
    return {
        "attended": subject["attended"],
        "total": subject["total"],
        "percentage": percentage(data, name),
        "can_skip": can_skip(data, name),
        "classes_needed": classes_needed(data, name),
        "status": status_label(data, name),
    }


def summary_lines(data):
    lines = []
    for name, subject in data["subjects"].items():
        if subject["total"] == 0:
            continue
        needed = classes_needed(data, name)
        skip = can_skip(data, name)
        if needed > 0:
            lines.append(f"Attend the next {needed} {name} class(es) "
                         f"in a row to get back to 75%.")
        elif skip > 0:
            lines.append(f"You can safely skip {skip} {name} class(es).")
        else:
            lines.append(f"{name} is right on the edge. "
                         f"Don't miss the next class.")
    return lines


# ---------- deadlines ----------

def parse_date(text):
    try:
        return datetime.strptime(text, DATE_FORMAT).date()
    except ValueError:
        raise ValueError("Invalid date. Use YYYY-MM-DD, for example 2026-12-20.")


def add_deadline(data, title, subject, due_text):
    title = title.strip()
    if not title:
        raise ValueError("Deadline title can't be empty.")
    get_subject(data, subject)
    parse_date(due_text)
    data["deadlines"].append(
        {"title": title, "subject": subject, "due": due_text})


def deadline_status(due_text, today=None):
    today = today or date.today()
    days_left = (parse_date(due_text) - today).days
    if days_left < 0:
        return f"OVERDUE by {-days_left} day(s)"
    elif days_left == 0:
        return "due TODAY"
    elif days_left <= 2:
        return f"!! due in {days_left} day(s) !!"
    return f"due in {days_left} day(s)"


def deadline_lines(data, today=None):
    lines = []
    for d in sorted(data["deadlines"], key=lambda d: d["due"]):
        status = deadline_status(d["due"], today)
        lines.append(f"{d['title']} ({d['subject']}) - {d['due']} - {status}")
    return lines



def find_deadline(data, source_id):
    """Find a deadline that was imported from somewhere else (like Canvas)."""
    for d in data["deadlines"]:
        if d.get("source_id") == source_id:
            return d
    return None


def sync_deadline(data, source_id, title, subject, due_text):
    """Add or update an imported deadline, without making duplicates.

    The subject is just a label here: it doesn't have to be one of your
    attendance subjects. Returns "added", "updated" or "unchanged".
    """
    parse_date(due_text)
    existing = find_deadline(data, source_id)
    if existing is None:
        data["deadlines"].append({"title": title, "subject": subject,
                                  "due": due_text, "source_id": source_id})
        return "added"
    if (existing["title"], existing["subject"], existing["due"]) == \
            (title, subject, due_text):
        return "unchanged"
    existing.update({"title": title, "subject": subject, "due": due_text})
    return "updated"


def remove_deadlines_by_source(data, prefix, keep_ids):
    """Remove imported deadlines whose id starts with prefix and isn't in keep_ids.

    Deadlines you typed in yourself have no source_id, so they are never removed.
    Returns how many were removed.
    """
    before = len(data["deadlines"])
    data["deadlines"] = [
        d for d in data["deadlines"]
        if not str(d.get("source_id", "")).startswith(prefix)
        or d["source_id"] in keep_ids
    ]
    return before - len(data["deadlines"])

# ---------- timetable ----------

def add_to_timetable(data, day, subject):
    day = day.strip().capitalize()
    if day not in DAYS:
        raise ValueError("That's not a day of the week.")
    get_subject(data, subject)
    classes = data["timetable"].setdefault(day, [])
    if subject not in classes:
        classes.append(subject)
    return day


def timetable_lines(data):
    lines = []
    for day in DAYS:
        if data["timetable"].get(day):
            lines.append(f"{day}: {', '.join(data['timetable'][day])}")
    return lines


def todays_subjects(data, today=None):
    today = today or date.today()
    day = DAYS[today.weekday()]
    return [s for s in data["timetable"].get(day, []) if s in data["subjects"]]


def already_marked_today(data, today=None):
    today = today or date.today()
    return data["meta"].get("last_marked") == today.isoformat()


def mark_today_done(data, today=None):
    today = today or date.today()
    data["meta"]["last_marked"] = today.isoformat()
