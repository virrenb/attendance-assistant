import io
import zipfile

import pytest

import syllabus


@pytest.mark.parametrize("text, expected", [
    # real wording from a UNC Charlotte syllabus
    ("The lowest 3 attendance grades will be dropped at the end of the semester, "
     "meaning that each student has 3 absences total this semester.", 3),
    ("More than four unexcused absences will lower your final grade.", 4),
    ("Students with 5 or more absences will fail the course.", 4),
    ("You are allowed 2 absences without penalty.", 2),
    ("After three absences, each further absence costs 2%.", 3),
    ("A student who misses more than 6 classes may be dropped.", 6),
    ("You may have up to ten absences.", 10),
])
def test_finds_absence_limit(text, expected):
    found = syllabus.find_absence_policy("Welcome to the course.\n\n" + text)
    assert found["max_absences"] == expected
    assert found["sentence"] in text


def test_no_attendance_policy():
    found = syllabus.find_absence_policy(
        "• There is no attendance policy, but you are SOLELY responsible for "
        "missed notes and assignments.")
    assert found["max_absences"] is None
    assert "no attendance policy" in found["sentence"]


def test_a_number_beats_no_policy_sentence():
    text = ("Attendance is not graded in lab. "
            "In lecture, more than 3 absences lowers your grade.")
    assert syllabus.find_absence_policy(text)["max_absences"] == 3


def test_nothing_found():
    assert syllabus.find_absence_policy("Office hours are on Tuesdays.") is None
    assert syllabus.find_absence_policy("") is None
    # absences mentioned, but no rule
    assert syllabus.find_absence_policy(
        "Excused absences need documentation from SASS.") is None


def test_html_to_text():
    text = syllabus.html_to_text(
        "<p>More than&nbsp;2 absences</p><script>x=1</script><li>fails</li>")
    assert "More than\xa02 absences" in text and "x=1" not in text


def test_docx_to_text():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("word/document.xml",
                   "<w:document><w:p><w:r><w:t>Each student has 3 absences "
                   "total.</w:t></w:r></w:p></w:document>")
    text = syllabus.file_to_text("Syllabus.DOCX", buffer.getvalue())
    assert syllabus.find_absence_policy(text)["max_absences"] == 3


def test_unknown_file_type_is_skipped():
    assert syllabus.file_to_text("slides.pptx", b"...") is None
