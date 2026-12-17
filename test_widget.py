from datetime import datetime

import canvas_sync
import logic
import storage
import widget


def test_needs_sync():
    now = datetime(2026, 12, 16, 9, 0)
    data = logic.new_data()
    assert widget.needs_sync(data, now)
    data["meta"]["last_synced"] = "2026-12-16T08:45"
    assert not widget.needs_sync(data, now)
    data["meta"]["last_synced"] = "2026-12-16T08:00"
    assert widget.needs_sync(data, now)
    data["meta"]["last_synced"] = "garbage"
    assert widget.needs_sync(data, now)


def test_refresh_keeps_attendance_marked_during_sync(monkeypatch, tmp_path):
    path = str(tmp_path / "data.json")
    monkeypatch.setattr(storage, "DEFAULT_PATH", path)
    monkeypatch.setattr(storage.load_data, "__defaults__", (path,))
    monkeypatch.setattr(storage.save_data, "__defaults__", (path,))
    monkeypatch.setattr(canvas_sync, "get_token", lambda: "t")

    start = logic.new_data()
    logic.add_subject(start, "A")
    storage.save_data(start)

    def fake_sync(data, token):
        # while Canvas is syncing, the app marks a class and saves
        app = storage.load_data()
        logic.mark_class(app, "A", True)
        storage.save_data(app)
        data["deadlines"] = [{"title": "Lab", "subject": "A", "due": "2026-12-20",
                              "source_id": "canvas:1"}]
        data["meta"]["last_synced"] = "2026-12-16T09:00"

    monkeypatch.setattr(canvas_sync, "sync", fake_sync)
    data = storage.load_data()
    assert widget.refresh(data) is None
    saved = storage.load_data()
    assert saved["subjects"]["A"] == {"attended": 1, "total": 1}
    assert saved["deadlines"][0]["title"] == "Lab"


def test_refresh_reports_canvas_errors(monkeypatch):
    monkeypatch.setattr(canvas_sync, "get_token", lambda: "t")

    def broken(data, token):
        raise canvas_sync.CanvasError("Couldn't reach Canvas.")

    monkeypatch.setattr(canvas_sync, "sync", broken)
    assert widget.refresh(logic.new_data()) == "Couldn't reach Canvas."


def test_swiftbar_format():
    data = logic.new_data()
    logic.sync_deadline(data, "c:1", "Lab | 4", "A", "2027-01-01", 3)
    out = widget.swiftbar(data, "Couldn't reach Canvas.").splitlines()
    assert out[0].startswith("🎓 ")
    assert out[1] == "---"
    assert any("color=red" in line for line in out)
    assert out[-1] == "Refresh | refresh=true"
    # a | inside text would break SwiftBar's format
    assert all(line.count("|") <= 1 for line in out if "Lab" in line)


def test_plain_mentions_pending_rules():
    data = logic.new_data()
    data["policies"]["X"] = {"status": "suggested", "max_absences": 2}
    assert "syllabus attendance rules" in widget.plain(data, None)
