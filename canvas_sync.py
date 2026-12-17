"""Import courses and assignment deadlines from Canvas.

Uses the Canvas REST API with a personal access token. Only the Python
standard library is used, so nothing extra needs installing.

The token is read from the CANVAS_TOKEN environment variable, or from
canvas_token.txt next to this file (that file is in .gitignore and must
never be committed).

Run on its own:   python3 canvas_sync.py
Or from the menu: option 11 (it also syncs when the app opens)
"""

import copy
import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime

import logic
import storage
import syllabus

BASE_URL = "https://instructure.charlotte.edu"
TOKEN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "canvas_token.txt")
SOURCE_PREFIX = "canvas:"


class CanvasError(Exception):
    """Something went wrong talking to Canvas. The message is user-friendly."""


def get_token():
    token = os.environ.get("CANVAS_TOKEN", "").strip()
    if not token and os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE) as f:
            token = f.read().strip()
    if not token:
        raise CanvasError("No Canvas token found. Set CANVAS_TOKEN or create "
                          "canvas_token.txt (see the README).")
    return token


def next_link(link_header):
    """Canvas splits long lists into pages. The Link header says where the next page is."""
    for part in (link_header or "").split(","):
        if 'rel="next"' in part:
            return part.split(";")[0].strip().strip("<>")
    return None


def open_url(url, token=None):
    """Open a URL, turning network problems into a friendly CanvasError.

    The token is only ever sent to your Canvas site, never to other websites.
    """
    headers = {}
    if token and url.startswith(BASE_URL + "/"):
        headers["Authorization"] = f"Bearer {token}"
    try:
        return urllib.request.urlopen(
            urllib.request.Request(url, headers=headers), timeout=20)
    except urllib.error.HTTPError as error:
        if error.code == 401:
            raise CanvasError("Canvas rejected the token. It may be wrong "
                              "or expired, so generate a new one.")
        raise CanvasError(f"Canvas returned an error ({error.code}).")
    except urllib.error.URLError as error:
        reason = str(error.reason)
        if "CERTIFICATE_VERIFY_FAILED" in reason:
            raise CanvasError(
                "Python can't verify Canvas's security certificate. On a "
                "Mac with Python from python.org, open the 'Install "
                "Certificates.command' file in Applications > Python 3.x, "
                "then try again.")
        raise CanvasError(f"Couldn't reach Canvas ({reason}).")
    except OSError as error:      # e.g. the connection timed out
        raise CanvasError(f"Couldn't reach Canvas ({error}).")


def fetch_all(path, token):
    """GET every page of a Canvas API list and return all items."""
    url = f"{BASE_URL}/api/v1/{path}"
    items = []
    while url:
        with open_url(url, token) as response:
            items.extend(json.load(response))
            url = next_link(response.headers.get("Link"))
    return items


def due_date_local(due_at, tz=None):
    """Canvas gives times in UTC, e.g. 2026-12-18T04:59:59Z.

    That is 11:59 PM on Dec 17 in New York, so convert to local time first
    and then take the date. tz=None means this computer's timezone.
    """
    moment = datetime.fromisoformat(due_at.replace("Z", "+00:00"))
    return moment.astimezone(tz).date().isoformat()


COURSE_CODE = re.compile(r"\b([A-Z]{2,5})[ -](\d{4})(?!\d)")
TERM_PREFIX = re.compile(r"^\d{6}-(?:(?:Spring|Summer|Fall|Winter)[^-]*\d{4}-)?")


def short_course_name(course):
    """Turn Canvas's long course name into something readable.

    '202680-Fall 2026-MATH-1241-001-Calculus I' becomes 'MATH 1241'.
    If there is no course code, just drop the term prefix from the name.
    """
    name = (course.get("name") or "").strip()
    for text in (name, course.get("course_code") or ""):
        match = COURSE_CODE.search(text)
        if match:
            return f"{match.group(1)} {match.group(2)}"
    return TERM_PREFIX.sub("", name).strip() or name


def grade_weights(groups, weighted):
    """Percent of the course grade each assignment is worth.

    groups is Canvas's assignment groups list (with assignments included).
    If the course uses weighted groups (e.g. Tests 45%, Homework 10%), an
    assignment is worth its group's weight times its share of the group's
    points. Otherwise it's simply its share of all the course's points.
    """
    def counted(a):
        return (a.get("points_possible") or 0) > 0 \
            and not a.get("omit_from_final_grade")

    weights = {}
    group_points = {g["id"]: sum(a["points_possible"] for a in
                                 g.get("assignments", []) if counted(a))
                    for g in groups}
    if weighted:
        total_weight = sum(g.get("group_weight") or 0 for g in groups
                           if group_points[g["id"]])
        if not total_weight:
            return weights
        for g in groups:
            for a in g.get("assignments", []):
                if counted(a):
                    weights[a["id"]] = ((g.get("group_weight") or 0)
                                        / total_weight * 100
                                        * a["points_possible"]
                                        / group_points[g["id"]])
    else:
        total = sum(group_points.values())
        for g in groups:
            for a in g.get("assignments", []):
                if counted(a) and total:
                    weights[a["id"]] = a["points_possible"] / total * 100
    return weights


def read_syllabus(course, token):
    """All the syllabus text we can get for a course.

    That's the Canvas syllabus page, plus files it links to: Canvas files
    (Word, or PDF if pypdf is installed) and web pages.
    """
    body = course.get("syllabus_body") or ""
    texts = [syllabus.html_to_text(body)]
    canvas_files = re.findall(
        r'data-api-endpoint="([^"]+/api/v1/courses/\d+/files/\d+)"', body)
    other_links = [u for u in re.findall(r'href="(https?://[^"]+)"', body)
                   if not u.startswith(BASE_URL)
                   and re.search(r"\.(html?|pdf|docx)$", u, re.IGNORECASE)]
    for endpoint in canvas_files[:3]:
        with open_url(endpoint, token) as response:
            meta = json.load(response)
        if (meta.get("size") or 0) > 15_000_000:
            continue
        with open_url(meta["url"]) as response:
            text = syllabus.file_to_text(meta.get("display_name", ""),
                                         response.read())
        if text:
            texts.append(text)
    for url in other_links[:2]:
        with open_url(url) as response:
            text = syllabus.file_to_text(url.split("?")[0], response.read())
        if text:
            texts.append(text)
    return "\n\n".join(texts)


def update_policy(work, course, name, token, read):
    """Look for an attendance rule in the course syllabus, if it changed.

    Returns True if there's a new suggestion for you to review.
    Never raises: a syllabus we can't read must not stop the deadline sync.
    """
    body = course.get("syllabus_body") or ""
    fingerprint = hashlib.sha1(body.encode()).hexdigest()[:12]
    policy = work["policies"].get(name, {})
    if policy.get("checked") == fingerprint or \
            policy.get("status") in ("accepted", "dismissed"):
        return False
    try:
        found = syllabus.find_absence_policy(read(course, token))
    except Exception:          # bad file, network hiccup, unreadable PDF...
        return False
    if found is None:
        work["policies"][name] = {"status": "none", "checked": fingerprint}
        return False
    work["policies"][name] = {"status": "suggested", "checked": fingerprint,
                              **found}
    return True


def is_submitted(assignment):
    submission = assignment.get("submission") or {}
    return (submission.get("workflow_state") in ("submitted", "graded")
            or bool(submission.get("submitted_at")))


def sync(data, token, fetch=fetch_all, tz=None, read=read_syllabus):
    """Update data with Canvas deadlines. Returns counts of what changed.

    Deadlines are labelled with the course code (like MATH 1241), but no
    attendance subjects are created: Canvas lists things you don't attend,
    like orientation modules. Add the classes you attend yourself; use the
    same name and their Canvas deadlines will line up with them.

    Works on a copy and only writes back if everything succeeds, so a
    network error halfway through leaves your data exactly as it was.
    """
    work = copy.deepcopy(data)
    counts = {"added": 0, "updated": 0, "unchanged": 0, "removed": 0,
              "new_policies": []}
    seen = set()

    courses = fetch("courses?enrollment_state=active&per_page=100"
                    "&include%5B%5D=syllabus_body", token)
    for course in courses:
        if not (course.get("name") or "").strip() \
                or course.get("access_restricted_by_date"):
            continue
        name = short_course_name(course)
        if not name:
            continue
        groups = fetch(f"courses/{course['id']}/assignment_groups"
                       f"?include%5B%5D=assignments&per_page=100", token)
        weights = grade_weights(groups,
                                course.get("apply_assignment_group_weights"))
        if update_policy(work, course, name, token, read):
            counts["new_policies"].append(name)
        for bucket in ("overdue", "future"):
            assignments = fetch(
                f"courses/{course['id']}/assignments?bucket={bucket}"
                f"&include%5B%5D=submission&per_page=100", token)
            for a in assignments:
                if not a.get("due_at") or is_submitted(a):
                    continue
                source_id = f"{SOURCE_PREFIX}{a['id']}"
                if source_id in seen:
                    continue
                seen.add(source_id)
                title = (a.get("name") or "").strip() or "Untitled"
                result = logic.sync_deadline(work, source_id, title, name,
                                             due_date_local(a["due_at"], tz),
                                             weights.get(a["id"]))
                counts[result] += 1

    # Anything imported earlier that Canvas no longer lists (submitted,
    # deleted, or a finished course) gets cleaned up.
    counts["removed"] = logic.remove_deadlines_by_source(work, SOURCE_PREFIX, seen)
    work["meta"]["last_synced"] = datetime.now().isoformat(timespec="minutes")

    data.clear()
    data.update(work)
    return counts


def describe(counts):
    text = (f"Canvas sync done: {counts['added']} new, "
            f"{counts['updated']} updated, {counts['removed']} removed, "
            f"{counts['unchanged']} unchanged.")
    if counts.get("new_policies"):
        text += ("\nFound attendance rules in the syllabus for: "
                 + ", ".join(counts["new_policies"])
                 + ". Review them from the menu (Syllabus attendance rules).")
    return text


def main():
    data = storage.load_data()
    try:
        counts = sync(data, get_token())
    except CanvasError as error:
        print(error)
        return
    storage.save_data(data)
    print(describe(counts))


if __name__ == "__main__":
    main()
