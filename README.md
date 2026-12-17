# Attendance Assistant

**Can I skip this class?** Canvas knows your deadlines but not whether you
went to class. This app knows both, so it can answer that question using
your class's own attendance rule (read from its syllabus), what's due that
day, and how much that work is worth to your grade.

It tracks attendance, imports deadlines from Canvas, and shows a daily
briefing in your Mac's menu bar. Built in Python with only the standard
library (pytest is needed for the tests; pypdf is optional, for PDF syllabi).

## Features

- **Attendance math**: percentage per subject, classes you can safely skip, and
  classes you need to attend in a row to recover to 75%
- **Status labels**: `OK`, `WARNING` (under 80%), `DANGER` (under 75%)
- **Plain-English summary** of what to do for each subject
- **Deadlines** sorted by date, with `OVERDUE`, `due TODAY`, and a 48-hour warning
- **Weekly timetable**: assign subjects to weekdays, then mark all of today's
  classes in one go
- **Canvas sync**: imports every unsubmitted assignment due date from Canvas,
  labelled with its course code (like `MATH 1241`), updates changed dates, and
  clears ones you have submitted
- **Syllabus attendance rules**: reads each course's syllabus on Canvas (the
  page, plus linked Word, PDF or web files) and finds rules like "each student
  has 3 absences total". It shows you the exact sentence and asks before using
  it, then tracks you against that limit instead of 75%
- **Can I skip?**: pick a class and a day ("Fri") and get yes / careful / no,
  with reasons: absences left, a quiz or test due that day, other work due
- **Grade-weighted deadlines**: every Canvas deadline shows how much of the
  course grade it's worth, and the week-ahead view points out your heaviest week
- **Attendance habits**: once you've logged a few classes, shows which day
  and which class you miss most
- **Daily briefing**: today's classes and absences left, what's due today and
  tomorrow, and the biggest item this week. Shown when the app opens and in
  the Mac menu bar
- **Saved automatically** to a local `data.json` file

## How to use it

```
python3 main.py
```

1. **Once:** add the classes you attend as subjects, using their course codes
   (`MATH 1241`), and put them on your timetable (option 8). If the Canvas
   sync found attendance rules in your syllabi, review them with option 16:
   accepting one adds that class with its absence limit.
2. **Every class day:** option 9 marks today's classes in one go.
3. **When you're tempted to skip:** option 13, "Can I skip?".
4. **Planning:** option 14 shows the next four weeks by grade weight.

Example:

```
[DANGER] Maths: 2/3 (66.7%) | can skip: 0 | need to attend: 1
[OK] Physics: 9/10 (90.0%) | can skip: 2 | need to attend: 0

- Attend the next 1 Maths class(es) in a row to get back to 75%.
- You can safely skip 2 Physics class(es).
```

## Connect Canvas (optional)

1. In Canvas, go to Account > Settings > Approved Integrations >
   **+ New Access Token**, and copy the token.
2. Save it in a file that Git ignores (the token is as private as a password):

   ```
   read -s CANVAS_TOKEN
   printf '%s' "$CANVAS_TOKEN" > canvas_token.txt
   chmod 600 canvas_token.txt
   ```

3. That's it: the app syncs with Canvas every time it opens. You can also
   sync again from the menu (option 11) or run `python3 canvas_sync.py`.
   If Canvas can't be reached, the app says so and opens anyway.

Syncing only adds deadlines. It doesn't add attendance subjects, because
Canvas also lists things you don't attend, like orientation modules. To track
attendance for a class, add it as a subject with its course code (for example
`MATH 1241`) so it matches its Canvas deadlines.

To read PDF syllabi, install pypdf once: `python3 -m pip install pypdf`.
Without it, Word and web syllabi still work and PDFs are skipped. The token
is only ever sent to your Canvas site, never to other websites a syllabus
links to.

The Canvas address is set by `BASE_URL` at the top of `canvas_sync.py`.
Times from Canvas are in UTC and are converted to your local date, so an
11:59 PM deadline shows on the right day.

## Mac menu bar and desktop widget

`widget.py` prints today's briefing. It syncs with Canvas first if the last
sync was over 30 minutes ago.

**Menu bar (SwiftBar):** install [SwiftBar](https://swiftbar.app), pick a
plugins folder, then put this in it as `attendance.30m.sh` and run
`chmod +x` on it:

```
#!/bin/bash
exec python3 /full/path/to/attendance-assistant/widget.py --swiftbar
```

The menu bar shows a one-line summary like `🎓 2 classes · 1 due today`,
refreshed every 30 minutes; click it for the full briefing, the next two
weeks, and a button that opens the app.

**Desktop widget (Shortcuts, nothing to install):** in the Shortcuts app,
make a shortcut with a *Run Shell Script* action
(`python3 /full/path/to/attendance-assistant/widget.py`) followed by
*Show Result*. Then right-click the desktop, choose *Edit Widgets*, and add
the Shortcuts widget with that shortcut.

## How the skip calculator works

If you have attended `a` of `t` classes and skip `x` more, you stay at or above
75% while `a / (t + x) >= 0.75`. Solving for `x` gives `x = floor(a / 0.75 - t)`.
To recover, the smallest `y` with `(a + y) / (t + y) >= 0.75` is `3t - 4a`
(never below 0). The code uses a loop for readability, and the tests check it
against known values.

## Project structure

```
logic.py          all the rules and calculations (no input/print)
storage.py        loading and saving data.json
canvas_sync.py    importing deadlines, grade weights and syllabi from Canvas
syllabus.py       finding the attendance rule in a syllabus's text
widget.py         the daily briefing for the Mac menu bar or a widget
main.py           the terminal menu
test_logic.py     tests for the rules
test_storage.py   tests for saving and loading
test_canvas_sync.py  tests for the Canvas import, using a fake Canvas
test_syllabus.py  tests for the syllabus rule finder
test_widget.py    tests for the widget
```

`logic.py` never talks to the user and never touches a file. Every function takes
the data dictionary as an argument. That keeps the rules reusable: the terminal
menu is just one front end, and a web app or chat bot could call the same
functions. `storage.py` is the only file that knows data lives in JSON, so
switching to a database later means changing that one file.

## Run the tests

```
pip install pytest
python3 -m pytest
```

## Roadmap

- [ ] Web version (Streamlit first, then Flask)
- [ ] SQLite storage and one account per user
- [x] Per-subject attendance requirement (read from the syllabus)
- [ ] In-class exams from the Canvas calendar in "Can I skip?"
- [ ] Attendance chart with matplotlib
- [ ] Telegram reminders for deadlines and today's classes

## What I learned

- Splitting a program into logic, storage, and interface layers
- Reading and writing JSON, and keeping old save files working
- Working with dates (`datetime`) and validating user input
- Writing tests with pytest, including edge cases like zero classes held
- Using Git and GitHub with small commits
- Calling a real REST API (Canvas) with token authentication and pagination
- Pulling structured facts out of messy text (syllabus attendance rules)
  with regular expressions, and keeping a human in the loop to confirm them
- Reading Word files with zipfile, and keeping a secret token from leaking
  to other sites
