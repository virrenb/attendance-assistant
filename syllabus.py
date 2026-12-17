"""Find a class's attendance rule in its syllabus.

Syllabi say this in many different ways, for example:
  "each student has 3 absences total this semester"
  "more than four unexcused absences will lower your grade"
  "There is no attendance policy"
So this only finds a suggestion, and keeps the sentence it came from: the app
shows you that sentence and asks before using the number.

Reads plain text, HTML, Word (.docx) and, if the optional pypdf package is
installed, PDF files.
"""

import html
import io
import re
import zipfile

WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
         "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
         "eleven": 11, "twelve": 12}
NUM = r"(\d{1,2}|" + "|".join(WORDS) + r")"
ABS = r"(?:unexcused |excused or unexcused |free |total )?(?:absences|absence)"

# (pattern, how to turn the number found into "absences allowed")
LIMIT_PATTERNS = [
    (rf"\b{NUM} or more {ABS}", lambda n: n - 1),
    (rf"\b(?:more than|in excess of|exceeding|over) {NUM} {ABS}", lambda n: n),
    (rf"\b(?:after|beyond) {NUM} {ABS}", lambda n: n),
    (rf"\b(?:allowed|permitted|up to|maximum of|max of|a total of) {NUM} {ABS}",
     lambda n: n),
    (rf"\b{NUM} {ABS} (?:total|allowed|permitted|without (?:penalty|"
     rf"grade penalty)|are allowed|are permitted)", lambda n: n),
    (rf"\blowest {NUM} attendance (?:grades|scores|days|marks)", lambda n: n),
    (rf"\bmiss(?:es|ing)? more than {NUM} (?:classes|class sessions|"
     rf"class meetings|meetings|lectures)", lambda n: n),
]
NO_POLICY = re.compile(
    r"\bno (?:formal |mandatory |required )?attendance (?:policy|requirement)"
    r"|\battendance (?:is not|isn't) (?:required|mandatory|taken|graded)",
    re.IGNORECASE)


def to_number(text):
    text = text.lower()
    return int(text) if text.isdigit() else WORDS[text]


def sentences(text):
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    for part in re.split(r"(?<=[.!?])\s+|\n{2,}|\n(?=[•\-\*\u2022])", text):
        part = " ".join(part.split())
        if part:
            yield part


def find_absence_policy(text):
    """Return {"max_absences": int or None, "sentence": str}, or None.

    max_absences None with a sentence means "this class has no attendance
    policy". None overall means nothing was found.
    """
    no_policy = None
    for sentence in sentences(text or ""):
        for pattern, allowed in LIMIT_PATTERNS:
            match = re.search(pattern, sentence, re.IGNORECASE)
            if match:
                return {"max_absences": max(0, allowed(to_number(match.group(1)))),
                        "sentence": shorten(sentence)}
        if no_policy is None and NO_POLICY.search(sentence):
            no_policy = {"max_absences": None, "sentence": shorten(sentence)}
    return no_policy


def shorten(sentence, limit=240):
    return sentence if len(sentence) <= limit else sentence[:limit - 1] + "…"


# ---------- getting text out of files ----------

def html_to_text(markup):
    markup = re.sub(r"(?is)<(script|style).*?</\1>", " ", markup or "")
    markup = re.sub(r"(?i)<br\s*/?>|</(p|li|div|h\d|tr)>", "\n", markup)
    return html.unescape(re.sub(r"<[^>]+>", " ", markup))


def docx_to_text(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", " ", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def pdf_to_text(data):
    """Needs pypdf (pip install pypdf). Returns None if it isn't installed."""
    try:
        import pypdf
    except ImportError:
        return None
    reader = pypdf.PdfReader(io.BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def file_to_text(name, data):
    name = name.lower()
    if name.endswith(".docx"):
        return docx_to_text(data)
    if name.endswith(".pdf"):
        return pdf_to_text(data)
    if name.endswith((".html", ".htm")):
        return html_to_text(data.decode("utf-8", "replace"))
    if name.endswith(".txt"):
        return data.decode("utf-8", "replace")
    return None
