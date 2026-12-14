from math import floor 
subjects = {}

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

add_subject("Maths")
mark_class("Maths", True)
mark_class("Maths", True)
mark_class("Maths", False)
print("Maths attendance:", percentage("Maths"))
def can_skip(name):
    data = subjects[name]
    skip = floor(data["attended"] / 0.75 - data["total"])
    return max(0, skip)
def classes_needed(name):
    data = subjects[name]
    attended = data["attended"]
    total = data["total"]
    y = 0
    while (attended + y) / (total + y) < 0.75:
        y += 1
    return y
