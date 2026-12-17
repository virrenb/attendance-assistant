#!/usr/bin/env python3
"""Today's briefing for your Mac: menu bar (SwiftBar) or a Shortcuts widget.

    python3 widget.py              plain text (for a Shortcut, or the terminal)
    python3 widget.py --swiftbar   SwiftBar menu bar format

It syncs with Canvas first if the last sync was more than 30 minutes ago,
so the widget stays fresh without you opening the app. See the README.
"""

import os
import sys
from datetime import datetime, timedelta

import canvas_sync
import logic
import storage

RESYNC_AFTER = timedelta(minutes=30)
HERE = os.path.dirname(os.path.abspath(__file__))


def needs_sync(data, now=None):
    now = now or datetime.now()
    last = data["meta"].get("last_synced")
    if not last:
        return True
    try:
        return now - datetime.fromisoformat(last) > RESYNC_AFTER
    except ValueError:
        return True


def refresh(data):
    """Sync with Canvas if it's due. Returns an error message or None.

    The app might be open and saving at the same time, so the sync result is
    merged into a fresh copy of the file: only the Canvas parts are replaced,
    and attendance you marked meanwhile is kept.
    """
    try:
        token = canvas_sync.get_token()
    except canvas_sync.CanvasError:
        return None                      # Canvas isn't set up: that's fine
    if not needs_sync(data):
        return None
    try:
        canvas_sync.sync(data, token)
    except canvas_sync.CanvasError as error:
        return str(error)
    fresh = storage.load_data()
    fresh["deadlines"] = data["deadlines"]
    fresh["policies"] = data["policies"]
    fresh["meta"]["last_synced"] = data["meta"]["last_synced"]
    storage.save_data(fresh)
    data.clear()
    data.update(fresh)
    return None


def plain(data, error):
    b = logic.briefing(data)
    lines = [b["headline"], ""] + b["lines"]
    if logic.pending_policies(data):
        lines.append("New syllabus attendance rules to review in the app.")
    if error:
        lines.append(f"(Canvas: {error})")
    return "\n".join(lines)


def swiftbar(data, error):
    b = logic.briefing(data)
    icon = "⚠️" if "absence alert" in b["headline"] else "🎓"
    out = [f"{icon} {b['headline']}", "---"]
    for line in b["lines"]:
        out.append(line.replace("|", "/") + " | font=Menlo size=12")
    week = logic.week_load_lines(data, weeks=2)
    if week:
        out.append("---")
        out.append("Next two weeks")
        out += ["--" + line.strip().replace("|", "/") for line in week]
    if logic.pending_policies(data):
        out.append("---")
        out.append("New syllabus rules to review (option 16) | color=orange")
    out.append("---")
    if error:
        out.append(f"Canvas: {error.replace('|', '/')} | color=red")
    last = data["meta"].get("last_synced")
    if last:
        out.append(f"Synced {last.replace('T', ' ')} | size=11 color=gray")
    out.append(f"Open Attendance Assistant | bash={sys.executable} "
               f"param1={os.path.join(HERE, 'main.py')} terminal=true")
    out.append("Refresh | refresh=true")
    return "\n".join(out)


def main():
    data = storage.load_data()
    error = refresh(data)
    if "--swiftbar" in sys.argv:
        print(swiftbar(data, error))
    else:
        print(plain(data, error))


if __name__ == "__main__":
    main()
