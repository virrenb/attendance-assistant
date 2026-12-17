"""Terminal front end for the Attendance Assistant.

This file only talks to the user. All the real work happens in logic.py,
and saving/loading happens in storage.py.
"""

from datetime import date

import canvas_sync
import logic
import storage

MENU = """
--- Attendance Assistant ---
1. Add subject
2. Mark class
3. View all
4. Remove subject
5. Add deadline
6. View deadlines
7. Summary
8. Add to timetable
9. Mark today's classes
10. View timetable
11. Sync from Canvas
--- Smart tools ---
12. Today's briefing
13. Can I skip?
14. Week ahead (by grade weight)
15. My attendance habits
16. Syllabus attendance rules
17. Set an absence limit
18. Quit"""


def print_lines(lines, empty_message):
    if not lines:
        print(empty_message)
    for line in lines:
        print(line)


def show_all(data):
    if not data["subjects"]:
        print("No subjects yet.")
        return
    for name in data["subjects"]:
        s = logic.subject_stats(data, name)
        line = (f"[{s['status']}] {name}: {s['attended']}/{s['total']} "
                f"({s['percentage']:.1f}%) | can skip: {s['can_skip']}")
        if s["max_absences"] is not None:
            line += f" | absences: {s['absences']}/{s['max_absences']} allowed"
        else:
            line += f" | need to attend: {s['classes_needed']}"
        print(line)


def mark_todays_classes(data):
    today = date.today()
    todays = logic.todays_subjects(data, today)
    day = logic.DAYS[today.weekday()]
    if not todays:
        print(f"No classes in your timetable for {day}.")
        return
    if logic.already_marked_today(data, today):
        again = input("You already marked today's classes. Mark again? (y/n): ")
        if again.lower() != "y":
            return
    print(f"Today is {day}. For each class: y = attended, "
          f"n = missed, s = no class today.")
    for name in todays:
        answer = input(f"{name}: ").lower()
        if answer == "y":
            logic.mark_class(data, name, True, today)
        elif answer == "n":
            logic.mark_class(data, name, False, today)
        # anything else (like "s") skips this subject
    logic.mark_today_done(data, today)
    storage.save_data(data)
    print("Done.")


def sync_canvas(data):
    """Pull deadlines from Canvas and save. Problems are printed, not raised."""
    try:
        counts = canvas_sync.sync(data, canvas_sync.get_token())
    except canvas_sync.CanvasError as error:
        print(error)
        return
    storage.save_data(data)
    print(canvas_sync.describe(counts))


def show_briefing(data):
    b = logic.briefing(data)
    print(f"\n=== {b['headline']} ===")
    print_lines(b["lines"], "")


def ask_skip(data):
    name = input("Which class? ")
    logic.get_subject(data, name)
    day = logic.parse_day(input("Which day? (today, tomorrow, Fri, "
                                "or YYYY-MM-DD): "))
    result = logic.skip_check(data, name, day)
    answer = {"yes": "Yes, you can skip it.",
              "careful": "You can, but be careful.",
              "no": "No, go to this one."}[result["verdict"]]
    print(f"{name} on {day:%A %b %d}: {answer}")
    for reason in result["reasons"]:
        print(f"- {reason}")


def review_policies(data):
    pending = logic.pending_policies(data)
    if not pending:
        accepted = [(n, p) for n, p in sorted(data["policies"].items())
                    if p.get("status") == "accepted"]
        print("No new rules to review. Sync from Canvas to check syllabi.")
        for name, p in accepted:
            if p.get("max_absences") is None:
                print(f"- {name}: no attendance rule")
            else:
                print(f"- {name}: {p['max_absences']} absence(s) allowed")
        return
    for name, policy in pending:
        print(f"\n{name} syllabus says:")
        print(f'  "{policy["sentence"]}"')
        if policy.get("max_absences") is None:
            question = "So no attendance rule for this class. Right? (y/n): "
        else:
            question = (f"Use a limit of {policy['max_absences']} absence(s) "
                        f"for {name}? (y/n, Enter to decide later): ")
        answer = input(question).strip().lower()
        if answer == "y":
            print(logic.accept_policy(data, name))
        elif answer == "n":
            logic.dismiss_policy(data, name)
            print("OK, ignored. You can set a limit yourself with option 17.")
    storage.save_data(data)


def set_limit(data):
    name = input("Subject: ")
    logic.get_subject(data, name)
    text = input("Absences allowed without penalty "
                 "(blank = use the 75% rule): ").strip()
    if not text:
        logic.set_absence_limit(data, name, None)
        print(f"{name} now uses the 75% rule.")
    else:
        if not text.isdigit():
            raise ValueError("Type a whole number, like 3.")
        logic.set_absence_limit(data, name, int(text))
        print(f"{name}: {text} absence(s) allowed.")
    storage.save_data(data)


def main():
    data = storage.load_data()
    # Sync on startup, but only if Canvas is set up: without a token the app
    # works exactly as before. If Canvas can't be reached, the menu still opens.
    try:
        canvas_sync.get_token()
    except canvas_sync.CanvasError:
        pass
    else:
        print("Syncing with Canvas...")
        sync_canvas(data)
    show_briefing(data)
    while True:
        print(MENU)
        choice = input("Choose an option: ").strip()
        try:
            if choice == "1":
                name = logic.add_subject(data, input("Subject name: "))
                storage.save_data(data)
                print(f"Added {name}.")
            elif choice == "2":
                name = input("Subject name: ")
                logic.get_subject(data, name)
                present = input("Were you present? (y/n): ").lower() == "y"
                logic.mark_class(data, name, present)
                storage.save_data(data)
                print("Saved.")
            elif choice == "3":
                show_all(data)
            elif choice == "4":
                name = input("Subject to remove: ")
                logic.remove_subject(data, name)
                storage.save_data(data)
                print(f"Removed {name}.")
            elif choice == "5":
                title = input("Deadline title: ")
                subject = input("Subject: ")
                logic.get_subject(data, subject)
                due = input("Due date (YYYY-MM-DD): ")
                logic.add_deadline(data, title, subject, due)
                storage.save_data(data)
                print("Deadline added.")
            elif choice == "6":
                print_lines(logic.deadline_lines(data), "No deadlines yet.")
            elif choice == "7":
                lines = [f"- {line}" for line in logic.summary_lines(data)]
                print_lines(lines, "Nothing to summarise yet.")
            elif choice == "8":
                day = input("Day of the week (e.g. Monday): ")
                subject = input("Subject: ")
                day = logic.add_to_timetable(data, day, subject)
                storage.save_data(data)
                print(f"Added {subject} to {day}.")
            elif choice == "9":
                mark_todays_classes(data)
            elif choice == "10":
                print_lines(logic.timetable_lines(data), "No timetable yet.")
            elif choice == "11":
                sync_canvas(data)
            elif choice == "12":
                show_briefing(data)
            elif choice == "13":
                ask_skip(data)
            elif choice == "14":
                print_lines(logic.week_load_lines(data),
                            "Nothing due in the next 4 weeks.")
            elif choice == "15":
                print_lines(logic.habit_lines(data), "")
            elif choice == "16":
                review_policies(data)
            elif choice == "17":
                set_limit(data)
            elif choice == "18":
                storage.save_data(data)
                print("Bye!")
                break
            else:
                print("Invalid choice, try again.")
        except ValueError as error:
            print(error)


if __name__ == "__main__":
    main()
