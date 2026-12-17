from datetime import timedelta, timezone

import pytest

import canvas_sync
import logic

NEW_YORK = timezone(timedelta(hours=-5))   # EST, fixed so tests don't depend on the computer


class FakeCanvas:
    """Pretends to be Canvas: returns canned data instead of using the internet."""

    def __init__(self, courses, assignments, groups=None):
        self.courses = courses
        self.assignments = assignments   # {(course_id, bucket): [...]}
        self.groups = groups or {}       # {course_id: [assignment groups]}

    def __call__(self, path, token):
        if path.startswith("courses?"):
            return self.courses
        course_id = int(path.split("/")[1])
        if "/assignment_groups" in path:
            return self.groups.get(course_id, [])
        bucket = path.split("bucket=")[1].split("&")[0]
        return self.assignments.get((course_id, bucket), [])


def assignment(id, name, due_at, state="unsubmitted"):
    return {"id": id, "name": name, "due_at": due_at,
            "submission": {"workflow_state": state, "submitted_at": None}}


def fake_syllabus(course, token):
    return course.get("syllabus_text", "")


def run(data, fake, read=fake_syllabus):
    return canvas_sync.sync(data, "fake-token", fetch=fake, tz=NEW_YORK,
                            read=read)


def basic_canvas():
    return FakeCanvas(
        courses=[{"id": 1, "name": "202680-Fall 2026-ITSC-1212-Intro to Computer Science I"},
                 {"id": 2, "name": "Old Course", "access_restricted_by_date": True}],
        assignments={
            (1, "future"): [
                assignment(10, "Lab 4", "2026-12-18T04:59:59Z"),
                assignment(11, "Quiz 2", "2026-12-20T15:00:00Z", state="submitted"),
                {"id": 12, "name": "No due date", "due_at": None},
            ],
            (1, "overdue"): [assignment(13, "Lab 3", "2026-12-10T04:59:59Z")],
            (2, "future"): [assignment(20, "Should be skipped", "2026-12-25T00:00:00Z")],
        })


def test_due_date_is_converted_to_local_time():
    # 04:59 UTC on the 18th is 11:59 PM on the 17th in New York
    assert canvas_sync.due_date_local("2026-12-18T04:59:59Z", NEW_YORK) == "2026-12-17"


def test_sync_imports_unsubmitted_dated_assignments():
    data = logic.new_data()
    counts = run(data, basic_canvas())
    assert counts["added"] == 2
    assert {d["subject"] for d in data["deadlines"]} == {"ITSC 1212"}
    titles = sorted(d["title"] for d in data["deadlines"])
    assert titles == ["Lab 3", "Lab 4"]          # submitted, undated, restricted skipped
    assert data["subjects"] == {}               # no attendance subjects created


def test_second_sync_makes_no_duplicates():
    data = logic.new_data()
    fake = basic_canvas()
    run(data, fake)
    counts = run(data, fake)
    assert counts["added"] == 0 and counts["unchanged"] == 2
    assert len(data["deadlines"]) == 2


def test_changed_due_date_is_updated():
    data = logic.new_data()
    fake = basic_canvas()
    run(data, fake)
    fake.assignments[(1, "future")][0]["due_at"] = "2026-12-22T04:59:59Z"
    counts = run(data, fake)
    assert counts["updated"] == 1
    assert logic.find_deadline(data, "canvas:10")["due"] == "2026-12-21"


def test_submitted_later_is_removed_but_manual_deadlines_stay():
    data = logic.new_data()
    fake = basic_canvas()
    run(data, fake)
    logic.add_subject(data, "ITSC 1212")
    logic.add_deadline(data, "My own reminder", "ITSC 1212", "2026-12-30")
    fake.assignments[(1, "future")][0]["submission"]["workflow_state"] = "submitted"
    counts = run(data, fake)
    assert counts["removed"] == 1
    titles = sorted(d["title"] for d in data["deadlines"])
    assert titles == ["Lab 3", "My own reminder"]


def test_existing_subject_keeps_its_attendance():
    data = logic.new_data()
    logic.add_subject(data, "ITSC 1212")
    logic.mark_class(data, "ITSC 1212", True)
    run(data, basic_canvas())
    assert data["subjects"] == {"ITSC 1212": {"attended": 1, "total": 1}}


def test_failure_halfway_leaves_data_untouched():
    data = logic.new_data()

    def broken(path, token):
        if path.startswith("courses?"):
            return [{"id": 1, "name": "ITCS 1212"}]
        raise canvas_sync.CanvasError("Couldn't reach Canvas.")

    with pytest.raises(canvas_sync.CanvasError):
        run(data, broken)
    assert data == logic.new_data()


@pytest.mark.parametrize("course, expected", [
    ({"name": "202680-Fall 2026-MATH-1241-001-Calculus I"}, "MATH 1241"),
    ({"name": "202680-Fall 2026-ITSC-1212-Intro to Computer Science I_Combined"},
     "ITSC 1212"),
    ({"name": "202710-Spring 2027-Preparation Modules for CHEM 1251_Combined"},
     "CHEM 1251"),
    ({"name": "ITCS 1212"}, "ITCS 1212"),
    ({"name": "Intro Stuff", "course_code": "202680-WRDS-1103-015-12662"},
     "WRDS 1103"),
    ({"name": "202680-Fall 2026-Study Skills Workshop"}, "Study Skills Workshop"),
    ({"name": "First-Year New Student Modules"}, "First-Year New Student Modules"),
])
def test_short_course_name(course, expected):
    assert canvas_sync.short_course_name(course) == expected


def test_next_link_parsing():
    header = ('<https://x/api/v1/courses?page=1>; rel="current",'
              '<https://x/api/v1/courses?page=2>; rel="next"')
    assert canvas_sync.next_link(header) == "https://x/api/v1/courses?page=2"
    assert canvas_sync.next_link('<https://x/p1>; rel="current"') is None
    assert canvas_sync.next_link(None) is None


def test_missing_token_gives_friendly_error(monkeypatch, tmp_path):
    monkeypatch.delenv("CANVAS_TOKEN", raising=False)
    monkeypatch.setattr(canvas_sync, "TOKEN_FILE", str(tmp_path / "none.txt"))
    with pytest.raises(canvas_sync.CanvasError):
        canvas_sync.get_token()


def test_token_read_from_file(monkeypatch, tmp_path):
    monkeypatch.delenv("CANVAS_TOKEN", raising=False)
    token_file = tmp_path / "canvas_token.txt"
    token_file.write_text("abc123\n")
    monkeypatch.setattr(canvas_sync, "TOKEN_FILE", str(token_file))
    assert canvas_sync.get_token() == "abc123"


# ---------- grade weights ----------

def test_weighted_groups():
    groups = [
        {"id": 1, "group_weight": 60, "assignments": [
            {"id": 10, "points_possible": 100}, {"id": 11, "points_possible": 100}]},
        {"id": 2, "group_weight": 40, "assignments": [
            {"id": 20, "points_possible": 10},
            {"id": 21, "points_possible": 0},                       # ungraded
            {"id": 22, "points_possible": 30, "omit_from_final_grade": True}]},
        {"id": 3, "group_weight": 0, "assignments": []},
    ]
    w = canvas_sync.grade_weights(groups, weighted=True)
    assert w == {10: 30.0, 11: 30.0, 20: 40.0}


def test_weights_are_rescaled_when_groups_are_empty():
    # Only one group has assignments yet, so it counts for everything so far
    groups = [{"id": 1, "group_weight": 25, "assignments": [
                  {"id": 10, "points_possible": 50}]},
              {"id": 2, "group_weight": 75, "assignments": []}]
    assert canvas_sync.grade_weights(groups, weighted=True) == {10: 100.0}


def test_unweighted_course_uses_points():
    groups = [{"id": 1, "group_weight": 0, "assignments": [
                  {"id": 10, "points_possible": 25}, {"id": 11, "points_possible": 75}]}]
    assert canvas_sync.grade_weights(groups, weighted=False) == {10: 25.0, 11: 75.0}


def test_sync_stores_grade_weight_on_deadlines():
    fake = basic_canvas()
    fake.courses[0]["apply_assignment_group_weights"] = True
    fake.groups = {1: [{"id": 1, "group_weight": 100, "assignments": [
        {"id": 10, "points_possible": 30}, {"id": 13, "points_possible": 70}]}]}
    data = logic.new_data()
    run(data, fake)
    assert logic.find_deadline(data, "canvas:10")["weight"] == 30.0
    assert logic.find_deadline(data, "canvas:13")["weight"] == 70.0


# ---------- syllabus attendance rules ----------

def test_sync_suggests_policy_but_does_not_apply_it():
    fake = basic_canvas()
    fake.courses[0]["syllabus_body"] = "<p>v1</p>"
    fake.courses[0]["syllabus_text"] = "Each student has 3 absences total."
    data = logic.new_data()
    counts = run(data, fake)
    assert counts["new_policies"] == ["ITSC 1212"]
    assert data["policies"]["ITSC 1212"]["max_absences"] == 3
    assert data["subjects"] == {}                 # nothing used until you accept
    assert "Review them" in canvas_sync.describe(counts)


def test_syllabus_is_not_read_again_until_it_changes():
    fake = basic_canvas()
    fake.courses[0]["syllabus_body"] = "<p>v1</p>"
    reads = []

    def counting_reader(course, token):
        reads.append(course["id"])
        return "No attendance policy."

    data = logic.new_data()
    run(data, fake, counting_reader)
    run(data, fake, counting_reader)
    assert reads.count(1) == 1
    fake.courses[0]["syllabus_body"] = "<p>v2</p>"
    run(data, fake, counting_reader)
    assert reads.count(1) == 2


def test_accepted_policy_is_never_overwritten():
    fake = basic_canvas()
    fake.courses[0]["syllabus_body"] = "<p>v1</p>"
    fake.courses[0]["syllabus_text"] = "More than 4 absences lowers your grade."
    data = logic.new_data()
    run(data, fake)
    logic.accept_policy(data, "ITSC 1212")
    fake.courses[0]["syllabus_body"] = "<p>v2</p>"
    fake.courses[0]["syllabus_text"] = "Each student has 1 absence total."
    run(data, fake)
    assert data["subjects"]["ITSC 1212"]["max_absences"] == 4


def test_unreadable_syllabus_does_not_break_sync():
    def broken_reader(course, token):
        raise canvas_sync.CanvasError("Couldn't reach Canvas.")

    data = logic.new_data()
    counts = run(data, basic_canvas(), broken_reader)
    assert counts["added"] == 2


def test_token_is_only_sent_to_canvas(monkeypatch):
    sent = {}

    def fake_urlopen(request, timeout):
        sent[request.full_url] = request.get_header("Authorization")
        return None

    monkeypatch.setattr(canvas_sync.urllib.request, "urlopen", fake_urlopen)
    canvas_sync.open_url(canvas_sync.BASE_URL + "/api/v1/x", "secret")
    canvas_sync.open_url("https://example.com/syllabus.pdf", "secret")
    canvas_sync.open_url(canvas_sync.BASE_URL + ".evil.com/x", "secret")
    assert sent[canvas_sync.BASE_URL + "/api/v1/x"] == "Bearer secret"
    assert sent["https://example.com/syllabus.pdf"] is None
    assert sent[canvas_sync.BASE_URL + ".evil.com/x"] is None
