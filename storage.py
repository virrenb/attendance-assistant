"""Saving and loading. Today this is a JSON file.

The rest of the app only calls load_data() and save_data(), so this file is
the one place to change when moving to a database (for example SQLite).
"""

import json
import os

import logic

# data.json lives next to this file, wherever the program is run from
DEFAULT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "data.json")


def load_data(path=DEFAULT_PATH):
    data = logic.new_data()
    if not os.path.exists(path):
        return data
    with open(path, "r") as f:
        raw = json.load(f)
    if "subjects" in raw:
        # current format
        data["subjects"].update(raw["subjects"])
        data["deadlines"].extend(raw.get("deadlines", []))
        data["timetable"].update(raw.get("timetable", {}))
        data["log"].extend(raw.get("log", []))
        data["policies"].update(raw.get("policies", {}))
        data["meta"].update(raw.get("meta", {}))
    else:
        # oldest format: the file was just the subjects dictionary
        data["subjects"].update(raw)
    return data


def save_data(data, path=DEFAULT_PATH):
    # Write to a temporary file, then swap it in, so the Mac widget (or a
    # crash) never sees a half-written data.json.
    temp = os.fspath(path) + ".tmp"
    with open(temp, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(temp, path)
