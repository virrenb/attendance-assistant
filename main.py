from math import floor

subjects = {}

import json
import os

FILENAME = "data.json"


def save_data():
    with open(FILENAME, "w") as f:
        json.dump(subjects, f, indent=2)


def load_data():
    if os.path.exists(FILENAME):
        with open(FILENAME, "r") as f:
            subjects.update(json.load(f))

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
    while True:
        print("\n--- Attendance Assistant ---")
        print("1. Add subject")
        print("2. Mark class")
        print("3. View all")
        print("4. Remove subject")
        print("5. Quit")
        choice = input("Choose an option: ")

        if choice == "1":
            name = input("Subject name: ")
            if name in subjects:
                print(f"{name} already exists.")
            else:
                add_subject(name)
                print(f"Added {name}.")
        elif choice == "2":
            name = input("Subject name: ")
            if name not in subjects:
                print("That subject doesn't exist.")
                continue
            answer = input("Were you present? (y/n): ")
            mark_class(name, answer.lower() == "y")
            print("Saved.")
        elif choice == "3":
            show_all()
        elif choice == "4":
            name = input("Subject to remove: ")
            if name in subjects:
                del subjects[name]
                print(f"Removed {name}.")
            else:
                print("That subject doesn't exist.")
        elif choice == "5":
            print("Bye!")
            break
        else:
            print("Invalid choice, try again.")


def main():
    load_data()                         
    while True:
        print("\n--- Attendance Assistant ---")
        print("1. Add subject")
        print("2. Mark class")
        print("3. View all")
        print("4. Remove subject")
        print("5. Quit")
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
            save_data()                  
            print("Bye!")
            break
        else:
            print("Invalid choice, try again.")


main()