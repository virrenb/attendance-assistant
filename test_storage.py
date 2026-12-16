import json

import logic
import storage


def test_save_and_load_round_trip(tmp_path):
    path = tmp_path / "data.json"
    data = logic.new_data()
    logic.add_subject(data, "Maths")
    logic.mark_class(data, "Maths", True)
    storage.save_data(data, path)
    assert storage.load_data(path) == data


def test_missing_file_gives_empty_data(tmp_path):
    assert storage.load_data(tmp_path / "nope.json") == logic.new_data()


def test_old_format_file_still_loads(tmp_path):
    path = tmp_path / "old.json"
    path.write_text(json.dumps({"Maths": {"attended": 2, "total": 3}}))
    data = storage.load_data(path)
    assert data["subjects"]["Maths"] == {"attended": 2, "total": 3}
    assert data["deadlines"] == []
