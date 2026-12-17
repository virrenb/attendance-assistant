from datetime import date

import pytest

import logic

WEDNESDAY = date(2026, 12, 16)


def data_with(name, attended, total):
    data = logic.new_data()
    logic.add_subject(data, name)
    data["subjects"][name] = {"attended": attended, "total": total}
    return data


# ---------- percentage ----------

def test_percentage():
    data = data_with("Maths", 2, 3)
    assert logic.percentage(data, "Maths") == pytest.approx(66.667, abs=0.01)


def test_percentage_with_no_classes_is_zero():
    assert logic.percentage(data_with("Maths", 0, 0), "Maths") == 0


# ---------- can_skip ----------

def test_can_skip_is_zero_when_below_75():
    assert logic.can_skip(data_with("Maths", 2, 3), "Maths") == 0


def test_can_skip_when_well_above_75():
    # 9 attended of 10: 9 / 0.75 = 12, minus 10 classes held = 2
    assert logic.can_skip(data_with("Maths", 9, 10), "Maths") == 2


# ---------- classes_needed ----------

@pytest.mark.parametrize("attended,total,expected", [
    (2, 3, 1),    # one more class makes 3/4 = 75%
    (0, 4, 12),   # 12/16 = 75%
    (3, 4, 0),    # already exactly 75%
    (9, 10, 0),   # already above
    (0, 0, 0),    # no classes yet: must not divide by zero
])
def test_classes_needed(attended, total, expected):
    data = data_with("Maths", attended, total)
    assert logic.classes_needed(data, "Maths") == expected


# ---------- status labels ----------

@pytest.mark.parametrize("attended,total,expected", [
    (0, 0, "NO DATA"),
    (2, 3, "DANGER"),
    (3, 4, "WARNING"),   # exactly 75% is safe but close
    (7, 9, "WARNING"),
    (9, 10, "OK"),
])
def test_status_label(attended, total, expected):
    data = data_with("Maths", attended, total)
    assert logic.status_label(data, "Maths") == expected


# ---------- subjects ----------

def test_add_duplicate_subject_raises():
    data = logic.new_data()
    logic.add_subject(data, "Maths")
    with pytest.raises(ValueError):
        logic.add_subject(data, "Maths")


def test_add_empty_subject_raises():
    with pytest.raises(ValueError):
        logic.add_subject(logic.new_data(), "   ")


def test_mark_class_counts():
    data = logic.new_data()
    logic.add_subject(data, "Maths")
    logic.mark_class(data, "Maths", True)
    logic.mark_class(data, "Maths", False)
    assert data["subjects"]["Maths"] == {"attended": 1, "total": 2}


def test_mark_missing_subject_raises():
    with pytest.raises(ValueError):
        logic.mark_class(logic.new_data(), "Ghost", True)


def test_remove_subject_also_clears_timetable():
    data = logic.new_data()
    logic.add_subject(data, "Maths")
    logic.add_to_timetable(data, "Monday", "Maths")
    logic.remove_subject(data, "Maths")
    assert "Maths" not in data["subjects"]
    assert data["timetable"]["Monday"] == []


# ---------- summary ----------

def test_summary_lines():
    data = data_with("Maths", 2, 3)
    assert "Attend the next 1 Maths" in logic.summary_lines(data)[0]


def test_summary_skips_subjects_with_no_classes():
    assert logic.summary_lines(data_with("Maths", 0, 0)) == []


# ---------- deadlines ----------

@pytest.mark.parametrize("due,expected", [
    ("2026-12-14", "OVERDUE by 2 day(s)"),
    ("2026-12-16", "due TODAY"),
    ("2026-12-17", "!! due in 1 day(s) !!"),
    ("2026-12-18", "!! due in 2 day(s) !!"),
    ("2026-12-26", "due in 10 day(s)"),
])
def test_deadline_status(due, expected):
    assert logic.deadline_status(due, today=WEDNESDAY) == expected


def test_add_deadline_rejects_bad_date():
    data = data_with("Maths", 0, 0)
    with pytest.raises(ValueError):
        logic.add_deadline(data, "Lab", "Maths", "20-12-2026")


def test_add_deadline_rejects_unknown_subject():
    with pytest.raises(ValueError):
        logic.add_deadline(logic.new_data(), "Lab", "Ghost", "2026-12-20")


def test_deadlines_are_sorted_by_date():
    data = data_with("Maths", 0, 0)
    logic.add_deadline(data, "Later", "Maths", "2026-12-30")
    logic.add_deadline(data, "Sooner", "Maths", "2026-12-18")
    lines = logic.deadline_lines(data, today=WEDNESDAY)
    assert lines[0].startswith("Sooner")
    assert lines[1].startswith("Later")


# ---------- timetable ----------

def test_timetable_rejects_bad_day():
    data = data_with("Maths", 0, 0)
    with pytest.raises(ValueError):
        logic.add_to_timetable(data, "Funday", "Maths")


def test_timetable_normalises_day_name_and_avoids_duplicates():
    data = data_with("Maths", 0, 0)
    assert logic.add_to_timetable(data, " monday ", "Maths") == "Monday"
    logic.add_to_timetable(data, "Monday", "Maths")
    assert data["timetable"]["Monday"] == ["Maths"]


def test_todays_subjects_uses_the_weekday():
    data = data_with("Maths", 0, 0)
    logic.add_to_timetable(data, "Wednesday", "Maths")
    assert logic.todays_subjects(data, today=WEDNESDAY) == ["Maths"]
    assert logic.todays_subjects(data, today=date(2026, 12, 17)) == []


def test_already_marked_today_guard():
    data = logic.new_data()
    assert not logic.already_marked_today(data, today=WEDNESDAY)
    logic.mark_today_done(data, today=WEDNESDAY)
    assert logic.already_marked_today(data, today=WEDNESDAY)


# ---------- absence limits from the syllabus ----------

def test_absence_limit_replaces_75_rule():
    data = data_with("ITSC 1600", 8, 10)          # 2 absences
    logic.set_absence_limit(data, "ITSC 1600", 3)
    assert logic.absences(data, "ITSC 1600") == 2
    assert logic.absences_left(data, "ITSC 1600") == 1
    assert logic.status_label(data, "ITSC 1600") == "OK"
    logic.mark_class(data, "ITSC 1600", False, WEDNESDAY)
    assert logic.status_label(data, "ITSC 1600") == "WARNING"
    logic.mark_class(data, "ITSC 1600", False, WEDNESDAY)
    assert logic.absences_left(data, "ITSC 1600") == -1
    assert logic.status_label(data, "ITSC 1600") == "DANGER"
    assert "over the limit" in logic.summary_lines(data)[0]


def test_removing_limit_goes_back_to_75_rule():
    data = data_with("Maths", 3, 4)
    logic.set_absence_limit(data, "Maths", 5)
    logic.set_absence_limit(data, "Maths", None)
    assert logic.absences_left(data, "Maths") == logic.can_skip(data, "Maths")


@pytest.mark.parametrize("bad", [-1, 2.5, "3", True])
def test_bad_absence_limit(bad):
    data = data_with("Maths", 0, 0)
    with pytest.raises(ValueError):
        logic.set_absence_limit(data, "Maths", bad)


def test_accept_policy_creates_subject_with_limit():
    data = logic.new_data()
    data["policies"]["ITSC 1600"] = {"status": "suggested", "max_absences": 3,
                                     "sentence": "3 absences total."}
    assert logic.pending_policies(data)[0][0] == "ITSC 1600"
    logic.accept_policy(data, "ITSC 1600")
    assert data["subjects"]["ITSC 1600"]["max_absences"] == 3
    assert logic.pending_policies(data) == []


def test_accept_no_policy_adds_nothing():
    data = logic.new_data()
    data["policies"]["CJUS 1511"] = {"status": "suggested", "max_absences": None,
                                     "sentence": "No attendance policy."}
    assert "nothing to track" in logic.accept_policy(data, "CJUS 1511")
    assert data["subjects"] == {}


def test_dismiss_policy():
    data = logic.new_data()
    data["policies"]["X"] = {"status": "suggested", "max_absences": 2}
    logic.dismiss_policy(data, "X")
    assert logic.pending_policies(data) == []


# ---------- can I skip? ----------

FRIDAY = date(2026, 12, 18)


@pytest.mark.parametrize("text, expected", [
    ("today", WEDNESDAY), ("", WEDNESDAY), ("tomorrow", date(2026, 12, 17)),
    ("Fri", FRIDAY), ("friday", FRIDAY), ("wed", WEDNESDAY),
    ("Monday", date(2026, 12, 21)), ("2027-01-20", date(2027, 1, 20)),
])
def test_parse_day(text, expected):
    assert logic.parse_day(text, WEDNESDAY) == expected


@pytest.mark.parametrize("text", ["fr", "someday", "2027-13-01"])
def test_parse_day_rejects_nonsense(text):
    with pytest.raises(ValueError):
        logic.parse_day(text, WEDNESDAY)


def test_skip_yes_with_absences_to_spare():
    data = data_with("ITSC 1600", 10, 10)
    logic.set_absence_limit(data, "ITSC 1600", 3)
    result = logic.skip_check(data, "ITSC 1600", FRIDAY)
    assert result["verdict"] == "yes"
    assert "2 absence(s) left" in result["reasons"][0]


def test_skip_careful_on_last_absence():
    data = data_with("ITSC 1600", 8, 10)
    logic.set_absence_limit(data, "ITSC 1600", 3)
    assert logic.skip_check(data, "ITSC 1600", FRIDAY)["verdict"] == "careful"


def test_skip_no_when_quiz_that_day():
    data = data_with("MATH 1241", 10, 10)
    logic.sync_deadline(data, "canvas:1", "Quiz 3", "MATH 1241", "2026-12-18", 5)
    logic.sync_deadline(data, "canvas:2", "Homework 9", "MATH 1241", "2026-12-18")
    result = logic.skip_check(data, "MATH 1241", FRIDAY)
    assert result["verdict"] == "no"
    assert "Quiz 3" in result["reasons"][0] and "5.0% of grade" in result["reasons"][0]
    assert any("Homework 9" in r for r in result["reasons"])


def test_skip_no_under_75_rule():
    data = data_with("Maths", 3, 4)        # 75% now, a miss drops to 60%
    assert logic.skip_check(data, "Maths", FRIDAY)["verdict"] == "no"


def test_skip_warns_if_class_not_on_that_day():
    data = data_with("Maths", 10, 10)
    logic.add_to_timetable(data, "Monday", "Maths")
    reasons = logic.skip_check(data, "Maths", FRIDAY)["reasons"]
    assert any("isn't on your timetable for Fridays" in r for r in reasons)


# ---------- workload ----------

def test_week_load_finds_heaviest_week():
    data = logic.new_data()
    logic.sync_deadline(data, "c:1", "HW", "A", "2026-12-17", 2)
    logic.sync_deadline(data, "c:2", "Test 1", "A", "2026-12-23", 15)
    logic.sync_deadline(data, "c:3", "Essay", "B", "2026-12-24", 10)
    logic.sync_deadline(data, "c:4", "Old", "B", "2026-12-15", 50)   # past
    load = logic.week_load(data, WEDNESDAY, weeks=2)
    assert [w["count"] for w in load] == [1, 2]
    assert load[1]["weight"] == 25
    assert load[1]["items"][0]["title"] == "Test 1"
    lines = logic.week_load_lines(data, WEDNESDAY, weeks=2)
    assert lines[0].startswith("This week: 1 due")
    assert any("Week of Dec 21" in l and "heaviest" in l for l in lines)


def test_week_load_empty():
    assert logic.week_load_lines(logic.new_data(), WEDNESDAY) == []


def test_deadline_lines_show_weight():
    data = logic.new_data()
    logic.sync_deadline(data, "c:1", "Test 1", "A", "2026-12-23", 15)
    assert logic.deadline_lines(data, WEDNESDAY)[0].endswith("15.0% of grade")


def test_sync_deadline_weight_change_is_an_update():
    data = logic.new_data()
    logic.sync_deadline(data, "c:1", "T", "A", "2026-12-23", 15)
    assert logic.sync_deadline(data, "c:1", "T", "A", "2026-12-23", 15) == "unchanged"
    assert logic.sync_deadline(data, "c:1", "T", "A", "2026-12-23", 20) == "updated"
    assert logic.sync_deadline(data, "c:1", "T", "A", "2026-12-23") == "updated"
    assert "weight" not in data["deadlines"][0]


# ---------- habits ----------

def log_week(data, day, subject, present):
    logic.add_subject(data, subject) if subject not in data["subjects"] else None
    logic.mark_class(data, subject, present, day)


def test_habits_need_history():
    data = data_with("A", 0, 0)
    logic.mark_class(data, "A", True, WEDNESDAY)
    assert "mark 5 more" in logic.habit_lines(data)[0]


def test_habits_find_weak_day_and_subject():
    data = logic.new_data()
    mondays = [date(2026, 11, 2), date(2026, 11, 9), date(2026, 11, 16)]
    wednesdays = [date(2026, 11, 4), date(2026, 11, 11), date(2026, 11, 18)]
    for d in mondays:
        log_week(data, d, "MATH 1241", False)
    for d in wednesdays:
        log_week(data, d, "ITSC 1600", True)
    lines = logic.habit_lines(data)
    assert "missed 50% of 6" in lines[0]
    assert "Mondays are your weak spot" in lines[1]
    assert "You miss MATH 1241 the most" in lines[2]


def test_mark_class_logs_the_date():
    data = data_with("A", 0, 0)
    logic.mark_class(data, "A", False, WEDNESDAY)
    assert data["log"] == [{"date": "2026-12-16", "subject": "A", "present": False}]


# ---------- briefing ----------

def test_briefing():
    data = data_with("ITSC 1600", 8, 10)
    logic.set_absence_limit(data, "ITSC 1600", 2)            # all used
    logic.add_to_timetable(data, "Wednesday", "ITSC 1600")
    logic.sync_deadline(data, "c:1", "Lab 4", "ITSC 1600", "2026-12-16", 3)
    logic.sync_deadline(data, "c:2", "Test 1", "MATH 1241", "2026-12-18", 15)
    b = logic.briefing(data, WEDNESDAY)
    assert b["headline"] == "1 class · 1 due today · absence alert"
    text = "\n".join(b["lines"])
    assert "ITSC 1600: no free absences left, go" in text
    assert "Not marked yet today." in text
    assert "Due today: Lab 4 (ITSC 1600) - 3.0% of grade" in text
    assert "Biggest this week: Test 1" in text


def test_briefing_all_clear():
    assert logic.briefing(logic.new_data(), WEDNESDAY)["headline"] == "All clear"
