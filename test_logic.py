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
