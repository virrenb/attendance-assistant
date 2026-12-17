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
12. Quit"""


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
        print(f"[{s['status']}] {name}: {s['attended']}/{s['total']} "
              f"({s['percentage']:.1f}%) | can skip: {s['can_skip']} | "
              f"need to attend: {s['classes_needed']}")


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
            logic.mark_class(data, name, True)
        elif answer == "n":
            logic.mark_class(data, name, False)
        # anything else (like "s") skips this subject
    logic.mark_today_done(data, today)
    storage.save_data(data)
    print("Done.")


def main():
    data = storage.load_data()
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
                try:
                    counts = canvas_sync.sync(data, canvas_sync.get_token())
                except canvas_sync.CanvasError as error:
                    print(error)
                    continue
                storage.save_data(data)
                print(canvas_sync.describe(counts))
            elif choice == "12":
                storage.save_data(data)
                print("Bye!")
                break
            else:
                print("Invalid choice, try again.")
        except ValueError as error:
            print(error)


if __name__ == "__main__":
    main()
