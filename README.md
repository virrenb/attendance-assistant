# Attendance Assistant

A command-line tool that tracks class attendance against a 75% requirement and
tells you exactly how many classes you can still skip, or how many you must
attend in a row to get back to safe. It also tracks assignment deadlines and a
weekly timetable, and saves everything between runs.

Built in Python with no external dependencies (pytest is only needed for the tests).

## Features

- **Attendance math**: percentage per subject, classes you can safely skip, and
  classes you need to attend in a row to recover to 75%
- **Status labels**: `OK`, `WARNING` (under 80%), `DANGER` (under 75%)
- **Plain-English summary** of what to do for each subject
- **Deadlines** sorted by date, with `OVERDUE`, `due TODAY`, and a 48-hour warning
- **Weekly timetable**: assign subjects to weekdays, then mark all of today's
  classes in one go
- **Saved automatically** to a local `data.json` file

## Run it

```
python3 main.py
```

Example:

```
[DANGER] Maths: 2/3 (66.7%) | can skip: 0 | need to attend: 1
[OK] Physics: 9/10 (90.0%) | can skip: 2 | need to attend: 0

- Attend the next 1 Maths class(es) in a row to get back to 75%.
- You can safely skip 2 Physics class(es).
```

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
main.py           the terminal menu
test_logic.py     tests for the rules
test_storage.py   tests for saving and loading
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
- [ ] Per-subject attendance requirement (not every course uses 75%)
- [ ] Attendance chart with matplotlib
- [ ] Telegram reminders for deadlines and today's classes

## What I learned

- Splitting a program into logic, storage, and interface layers
- Reading and writing JSON, and keeping old save files working
- Working with dates (`datetime`) and validating user input
- Writing tests with pytest, including edge cases like zero classes held
- Using Git and GitHub with small commits
