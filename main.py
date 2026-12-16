from math import floor
from datetime import date, datetime
import json
import os

subjects = {}
deadlines = []

# Save data.json next to this file, no matter where the program is run from
FILENAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")


def save_data():
    with open(FILENAME, "w") as f:
        json.dump({"subjects": subjects, "deadlines": deadlines}, f, indent=2)


def load_data():
    if not os.path.exists(FILENAME):
        return
    with open(FILENAME, "r") as f:
        data = json.load(f)
    if "subjects" in data:
        # new format: {"subjects": {...}, "deadlines": [...]}
        subjects.update(data["subjects"])
        deadlines.extend(data.get("deadlines", []))
    else:
        # old format: just the subjects dictionary
        subjects.update(data)


def add_subject(name):
    subjects[name] = {"attended": 0, "total": 0}


def mark_class(name, present):
    subjects[name]["total"] += 1
    if present:
        subjects[name]["attended"] += 1


def percentage(name):
    data = subjects[name]
    if data["total"] == 0:
        return 0
    return data["attended"] / data["total"] * 100


def can_skip(name):
    data = subjects[name]
    skip = floor(data["attended"] / 0.75 - data["total"])
    return max(0, skip)


def classes_needed(name):
    data = subjects[name]
    attended = data["attended"]
    total = data["total"]
    if total == 0:
        return 0
    y = 0
    while (attended + y) / (total + y) < 0.75:
        y += 1
    return y


def add_deadline(title, subject, due_text):
    deadlines.append({"title": title, "subject": subject, "due": due_text})


def show_deadlines():
    if not deadlines:
        print("No deadlines yet.")
        return
    today = date.today()
    for d in sorted(deadlines, key=lambda d: d["due"]):
        due = datetime.strptime(d["due"], "%Y-%m-%d").date()
        days_left = (due - today).days
        if days_left < 0:
            status = f"OVERDUE by {-days_left} day(s)"
        elif days_left == 0:
            status = "due TODAY"
        elif days_left <= 2:
            status = f"!! due in {days_left} day(s) !!"
        else:
            status = f"due in {days_left} day(s)"
        print(f"{d['title']} ({d['subject']}) - {d['due']} - {status}")


def show_all():
    if not subjects:
        print("No subjects yet.")
        return
    for name in subjects:
        data = subjects[name]
        print(f"{name}: {data['attended']}/{data['total']} "
              f"({percentage(name):.1f}%) | "
              f"can skip: {can_skip(name)} | "
              f"need to attend: {classes_needed(name)}")


def main():
    load_data()
    while True:
        print("\n--- Attendance Assistant ---")
        print("1. Add subject")
        print("2. Mark class")
        print("3. View all")
        print("4. Remove subject")
        print("5. Add deadline")
        print("6. View deadlines")
        print("7. Quit")
        choice = input("Choose an option: ")

        if choice == "1":
            name = input("Subject name: ")
            if name in subjects:
                print(f"{name} already exists.")
            else:
                add_subject(name)
                save_data()
                print(f"Added {name}.")
        elif choice == "2":
            name = input("Subject name: ")
            if name not in subjects:
                print("That subject doesn't exist.")
                continue
            answer = input("Were you present? (y/n): ")
            mark_class(name, answer.lower() == "y")
            save_data()
            print("Saved.")
        elif choice == "3":
            show_all()
        elif choice == "4":
            name = input("Subject to remove: ")
            if name in subjects:
                del subjects[name]
                save_data()
                print(f"Removed {name}.")
            else:
                print("That subject doesn't exist.")
        elif choice == "5":
            title = input("Deadline title: ")
            subject = input("Subject: ")
            if subject not in subjects:
                print("That subject doesn't exist. Add it first.")
                continue
            due_text = input("Due date (YYYY-MM-DD): ")
            try:
                datetime.strptime(due_text, "%Y-%m-%d")
            except ValueError:
                print("Invalid date. Use YYYY-MM-DD, for example 2026-12-20.")
                continue
            add_deadline(title, subject, due_text)
            save_data()
            print("Deadline added.")
        elif choice == "6":
            show_deadlines()
        elif choice == "7":
            save_data()
            print("Bye!")
            break
        else:
            print("Invalid choice, try again.")


main()