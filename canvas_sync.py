"""Import courses and assignment deadlines from Canvas.

Uses the Canvas REST API with a personal access token. Only the Python
standard library is used, so nothing extra needs installing.

The token is read from the CANVAS_TOKEN environment variable, or from
canvas_token.txt next to this file (that file is in .gitignore and must
never be committed).

Run on its own:   python3 canvas_sync.py
Or from the menu: option 11
"""

import copy
import json
import os
import urllib.error
import urllib.request
from datetime import datetime

import logic
import storage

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


def fetch_all(path, token):
    """GET every page of a Canvas API list and return all items."""
    url = f"{BASE_URL}/api/v1/{path}"
    items = []
    while url:
        request = urllib.request.Request(
            url, headers={"Authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                items.extend(json.load(response))
                url = next_link(response.headers.get("Link"))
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
    return items


def due_date_local(due_at, tz=None):
    """Canvas gives times in UTC, e.g. 2026-12-18T04:59:59Z.

    That is 11:59 PM on Dec 17 in New York, so convert to local time first
    and then take the date. tz=None means this computer's timezone.
    """
    moment = datetime.fromisoformat(due_at.replace("Z", "+00:00"))
    return moment.astimezone(tz).date().isoformat()


def is_submitted(assignment):
    submission = assignment.get("submission") or {}
    return (submission.get("workflow_state") in ("submitted", "graded")
            or bool(submission.get("submitted_at")))


def sync(data, token, fetch=fetch_all, tz=None):
    """Update data with Canvas deadlines. Returns counts of what changed.

    Works on a copy and only writes back if everything succeeds, so a
    network error halfway through leaves your data exactly as it was.
    """
    work = copy.deepcopy(data)
    counts = {"added": 0, "updated": 0, "unchanged": 0, "removed": 0,
              "new_subjects": []}
    seen = set()

    for course in fetch("courses?enrollment_state=active&per_page=100", token):
        name = (course.get("name") or "").strip()
        if not name or course.get("access_restricted_by_date"):
            continue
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
                if name not in work["subjects"]:
                    logic.add_subject(work, name)
                    counts["new_subjects"].append(name)
                title = (a.get("name") or "").strip() or "Untitled"
                result = logic.sync_deadline(work, source_id, title, name,
                                             due_date_local(a["due_at"], tz))
                counts[result] += 1

    # Anything imported earlier that Canvas no longer lists (submitted,
    # deleted, or a finished course) gets cleaned up.
    counts["removed"] = logic.remove_deadlines_by_source(work, SOURCE_PREFIX, seen)
    work["meta"]["last_synced"] = datetime.now().isoformat(timespec="minutes")

    data.clear()
    data.update(work)
    return counts


def describe(counts):
    lines = [f"Canvas sync done: {counts['added']} new, "
             f"{counts['updated']} updated, {counts['removed']} removed, "
             f"{counts['unchanged']} unchanged."]
    if counts["new_subjects"]:
        lines.append("New subjects: " + ", ".join(counts["new_subjects"]))
    return "\n".join(lines)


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
