"""Core attendance logic.

Nothing in this file calls input() or print(), so the same functions can be
used by the terminal menu today and by a website or bot later. Every function
takes the data dictionary as its first argument instead of using globals, so
a web app can keep one data dictionary per user.
"""

import re
from datetime import date, datetime, timedelta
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
        "log": [],          # one entry per class marked: date, subject, present
        "policies": {},     # attendance rules found in Canvas syllabi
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


def mark_class(data, name, present, when=None):
    subject = get_subject(data, name)
    subject["total"] += 1
    if present:
        subject["attended"] += 1
    when = when or date.today()
    data["log"].append({"date": when.isoformat(), "subject": name,
                        "present": bool(present)})


def set_absence_limit(data, name, limit):
    """Use the class's own rule: limit = absences allowed without penalty.

    limit=None goes back to the default 75% rule.
    """
    subject = get_subject(data, name)
    if limit is None:
        subject.pop("max_absences", None)
        return
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
        raise ValueError("The absence limit must be a whole number, 0 or more.")
    subject["max_absences"] = limit


def absences(data, name):
    subject = get_subject(data, name)
    return subject["total"] - subject["attended"]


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


def absences_left(data, name):
    """How many more classes can be missed without penalty.

    Uses the class's own absence limit if you set one, otherwise the 75% rule.
    Negative means you are already over the limit.
    """
    subject = get_subject(data, name)
    if "max_absences" in subject:
        return subject["max_absences"] - absences(data, name)
    return can_skip(data, name)


def status_label(data, name):
    subject = get_subject(data, name)
    if "max_absences" in subject:
        left = absences_left(data, name)
        if left < 0:
            return "DANGER"
        if left == 0:
            return "WARNING"
        return "OK"
    if subject["total"] == 0:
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
        "can_skip": max(0, absences_left(data, name)),
        "classes_needed": (0 if "max_absences" in subject
                           else classes_needed(data, name)),
        "absences": absences(data, name),
        "max_absences": subject.get("max_absences"),
        "status": status_label(data, name),
    }


def summary_lines(data):
    lines = []
    for name, subject in data["subjects"].items():
        if "max_absences" in subject:
            lines.append(policy_line(data, name))
            continue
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


def policy_line(data, name):
    limit = get_subject(data, name)["max_absences"]
    used = absences(data, name)
    left = limit - used
    if left < 0:
        return (f"{name}: {used} absences, {-left} over the limit of {limit}. "
                f"Talk to your instructor.")
    if left == 0:
        return (f"{name}: all {limit} allowed absences used. "
                f"The next one counts against you.")
    return f"{name}: {used} of {limit} allowed absences used, {left} left."


# ---------- attendance rules found in syllabi ----------

def pending_policies(data):
    """Syllabus attendance rules found by the Canvas sync, waiting for you."""
    return [(name, p) for name, p in sorted(data["policies"].items())
            if p.get("status") == "suggested"]


def accept_policy(data, name):
    """Use the rule found in the syllabus. Returns a message to show."""
    policy = data["policies"][name]
    policy["status"] = "accepted"
    limit = policy.get("max_absences")
    if limit is None:
        return f"{name} has no attendance rule, so there's nothing to track."
    if name not in data["subjects"]:
        add_subject(data, name)
    set_absence_limit(data, name, limit)
    return f"Tracking {name} with a limit of {limit} absence(s)."


def dismiss_policy(data, name):
    data["policies"][name]["status"] = "dismissed"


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
        lines.append(f"{d['title']} ({d['subject']}) - {d['due']} - {status}"
                     f"{weight_text(d)}")
    return lines


def weight_text(deadline):
    weight = deadline.get("weight")
    if not weight:
        return ""
    return f" - {weight:.1f}% of grade" if weight >= 0.1 else " - <0.1% of grade"



def find_deadline(data, source_id):
    """Find a deadline that was imported from somewhere else (like Canvas)."""
    for d in data["deadlines"]:
        if d.get("source_id") == source_id:
            return d
    return None


def sync_deadline(data, source_id, title, subject, due_text, weight=None):
    """Add or update an imported deadline, without making duplicates.

    The subject is just a label here: it doesn't have to be one of your
    attendance subjects. weight is the percent of the course grade, if known.
    Returns "added", "updated" or "unchanged".
    """
    parse_date(due_text)
    fields = {"title": title, "subject": subject, "due": due_text}
    if weight is not None:
        fields["weight"] = round(weight, 2)
    existing = find_deadline(data, source_id)
    if existing is None:
        data["deadlines"].append({**fields, "source_id": source_id})
        return "added"
    if all(existing.get(k) == v for k, v in fields.items()) and \
            ("weight" in fields or "weight" not in existing):
        return "unchanged"
    if weight is None:
        existing.pop("weight", None)
    existing.update(fields)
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


# ---------- can I skip? ----------

ASSESSMENT = re.compile(r"\b(quiz|quizzes|exam|test|midterm|final|presentation)",
                        re.IGNORECASE)


def parse_day(text, today=None):
    """Understand 'today', 'tomorrow', a weekday like 'fri', or YYYY-MM-DD."""
    today = today or date.today()
    text = text.strip().lower()
    if text in ("", "today"):
        return today
    if text == "tomorrow":
        return today + timedelta(days=1)
    for i, day in enumerate(DAYS):
        if len(text) >= 3 and day.lower().startswith(text):
            ahead = (i - today.weekday()) % 7
            return today + timedelta(days=ahead)
    try:
        return parse_date(text)
    except ValueError:
        raise ValueError("Use today, tomorrow, a weekday like Friday, "
                         "or a date like 2027-01-20.")


def skip_check(data, name, day):
    """Should you skip this class on this day? Returns verdict and reasons.

    verdict is "yes", "careful" or "no".
    """
    subject = get_subject(data, name)
    on_that_day = [d for d in data["deadlines"]
                   if d["subject"] == name and d["due"] == day.isoformat()]
    tests = [d for d in on_that_day if ASSESSMENT.search(d["title"])]
    left_after = absences_left(data, name) - 1
    if "max_absences" not in subject:
        # recompute with the 75% rule as if this class happened and you missed it
        trial = {"attended": subject["attended"], "total": subject["total"] + 1}
        left_after = floor(trial["attended"] / REQUIRED - trial["total"])
        rule = "the 75% rule"
    else:
        rule = f"your limit of {subject['max_absences']} absences"
    reasons = []
    verdict = "yes"
    for d in tests:
        reasons.append(f"{d['title']} is due that day{weight_text(d)}. "
                       f"If it happens in class, you'd miss it.")
        verdict = "no"
    if left_after < 0:
        reasons.append(f"You'd be over {rule}.")
        verdict = "no"
    elif left_after == 0:
        reasons.append(f"That would use your last free absence under {rule}.")
        if verdict == "yes":
            verdict = "careful"
    else:
        reasons.append(f"You'd still have {left_after} absence(s) left "
                       f"under {rule}.")
    for d in on_that_day:
        if d not in tests:
            reasons.append(f"Also due that day: {d['title']}{weight_text(d)}.")
    class_days = [d for d in DAYS if name in data["timetable"].get(d, [])]
    if class_days and DAYS[day.weekday()] not in class_days:
        reasons.append(f"Note: {name} isn't on your timetable for "
                       f"{day.strftime('%A')}s.")
    return {"verdict": verdict, "reasons": reasons}


# ---------- workload by grade weight ----------

def week_start(day):
    return day - timedelta(days=day.weekday())


def week_load(data, today=None, weeks=4):
    """Deadlines grouped by week, with how much of your grades they carry.

    Returns a list of {"week", "count", "weight", "items"} for the coming weeks.
    """
    today = today or date.today()
    first = week_start(today)
    result = []
    for i in range(weeks):
        start = first + timedelta(weeks=i)
        end = start + timedelta(days=6)
        items = [d for d in data["deadlines"]
                 if max(start, today) <= parse_date(d["due"]) <= end]
        items.sort(key=lambda d: -(d.get("weight") or 0))
        result.append({"week": start, "count": len(items),
                       "weight": sum(d.get("weight") or 0 for d in items),
                       "items": items})
    return result


def week_load_lines(data, today=None, weeks=4):
    load = week_load(data, today, weeks)
    if not any(w["count"] for w in load):
        return []
    heaviest = max(load, key=lambda w: (w["weight"], w["count"]))
    lines = []
    for w in load:
        label = "This week" if w is load[0] else f"Week of {w['week']:%b %d}"
        line = f"{label}: {w['count']} due"
        if w["weight"]:
            line += f", {w['weight']:.1f}% of your course grades in total"
        if w is heaviest and w["count"]:
            line += "  <- heaviest"
        lines.append(line)
        for d in w["items"][:3]:
            lines.append(f"    {d['title']} ({d['subject']}), {d['due']}"
                         f"{weight_text(d)}")
        if w["count"] > 3:
            lines.append(f"    ...and {w['count'] - 3} more")
    return lines


# ---------- habits ----------

MIN_HISTORY = 6


def habit_lines(data):
    """Patterns in when you miss class, from the attendance log."""
    log = data["log"]
    if len(log) < MIN_HISTORY:
        return [f"Not enough history yet: mark {MIN_HISTORY - len(log)} more "
                f"class(es) and patterns will show up here."]
    lines = []
    overall = sum(not e["present"] for e in log) / len(log)
    lines.append(f"Overall you've missed {overall:.0%} of {len(log)} classes "
                 f"logged.")

    def worst(group_of):
        groups = {}
        for e in log:
            groups.setdefault(group_of(e), []).append(e)
        rates = {k: (sum(not e["present"] for e in v) / len(v), len(v))
                 for k, v in groups.items() if len(v) >= 3}
        if len(rates) < 2:
            return None
        key = max(rates, key=lambda k: rates[k][0])
        return key, rates[key]

    by_day = worst(lambda e: DAYS[parse_date(e["date"]).weekday()])
    if by_day and by_day[1][0] > overall and by_day[1][0] > 0:
        day, (rate, n) = by_day
        lines.append(f"{day}s are your weak spot: you missed {rate:.0%} "
                     f"of {n} {day} classes.")
    by_subject = worst(lambda e: e["subject"])
    if by_subject and by_subject[1][0] > overall and by_subject[1][0] > 0:
        name, (rate, n) = by_subject
        lines.append(f"You miss {name} the most: {rate:.0%} of {n} classes.")
    if len(lines) == 1:
        lines.append("No weak spots: you miss about the same everywhere.")
    return lines


# ---------- daily briefing (for the menu and the Mac widget) ----------

def briefing(data, today=None):
    """A short summary of today. Returns {"headline", "lines"}."""
    today = today or date.today()
    lines = []
    todays = todays_subjects(data, today)
    if todays:
        lines.append(f"Today ({DAYS[today.weekday()]}):")
        for name in todays:
            left = absences_left(data, name)
            if left < 0:
                note = "over the absence limit"
            elif left == 0:
                note = "no free absences left, go"
            else:
                note = f"{left} free absence(s) left"
            lines.append(f"  {name}: {note}")
        if not already_marked_today(data, today):
            lines.append("  Not marked yet today.")
    else:
        lines.append(f"No classes on your timetable today "
                     f"({DAYS[today.weekday()]}).")

    soon = sorted((d for d in data["deadlines"]
                   if 0 <= (parse_date(d["due"]) - today).days <= 1),
                  key=lambda d: d["due"])
    overdue = [d for d in data["deadlines"] if parse_date(d["due"]) < today]
    for d in soon:
        when = "today" if d["due"] == today.isoformat() else "tomorrow"
        lines.append(f"Due {when}: {d['title']} ({d['subject']})"
                     f"{weight_text(d)}")
    if overdue:
        lines.append(f"Overdue: {len(overdue)} item(s).")

    week = week_load(data, today, weeks=1)[0]
    if week["items"] and week["items"][0].get("weight"):
        top = week["items"][0]
        lines.append(f"Biggest this week: {top['title']} ({top['subject']}, "
                     f"{top['weight']:.1f}% of grade), due {top['due']}")

    risky = [n for n in data["subjects"] if absences_left(data, n) <= 0
             and data["subjects"][n]["total"] > 0]
    if risky:
        lines.append("No absences left: " + ", ".join(risky))

    due_today = sum(d["due"] == today.isoformat() for d in data["deadlines"])
    parts = []
    if todays:
        parts.append(f"{len(todays)} class{'es' if len(todays) != 1 else ''}")
    if due_today:
        parts.append(f"{due_today} due today")
    elif soon:
        parts.append(f"{len(soon)} due tomorrow")
    if risky:
        parts.append("absence alert")
    headline = " · ".join(parts) or "All clear"
    return {"headline": headline, "lines": lines}

