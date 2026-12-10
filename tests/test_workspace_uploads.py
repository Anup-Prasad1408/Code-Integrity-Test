from pathlib import Path
import hashlib

from utils.file_handler import (
    add_unique_record,
    process_new_uploads,
    record_content_hash,
    validate_and_process_file,
)


class FakeUpload:
    def __init__(self, name, content):
        self.name = name
        self._content = content

    def getvalue(self):
        return self._content


def _upload(tmp_path, name, content):
    path = tmp_path / f"{len(list(tmp_path.iterdir()))}_{Path(name).name}"
    path.write_bytes(content)
    return FakeUpload(name, path.read_bytes())


def _record(tmp_path, name, content):
    result = validate_and_process_file(_upload(tmp_path, name, content))
    assert result["valid"]
    return result


def test_workspace_record_hash_is_sha256_of_uploaded_bytes(tmp_path):
    raw = b"print('stable')\n"
    record = _record(tmp_path, "main.py", raw)
    assert record["sha256"] == hashlib.sha256(raw).hexdigest()
    assert record_content_hash(record) == record["sha256"]


def test_repeated_selection_skips_already_accepted_files_without_reprocessing(tmp_path, monkeypatch):
    selected = [_upload(tmp_path, "one.py", b"print(1)"), _upload(tmp_path, "two.py", b"print(2)")]
    first, rejected, skipped = process_new_uploads(selected)
    assert len(first) == 2 and not rejected and skipped == 0

    def unexpected_processing(*args, **kwargs):
        raise AssertionError("Previously accepted bytes should be skipped before validation")

    monkeypatch.setattr("utils.file_handler.validate_and_process_file", unexpected_processing)
    for _ in range(3):
        accepted, rejected, skipped = process_new_uploads(selected, existing_records=first)
        assert accepted == []
        assert rejected == []
        assert skipped == 2
        assert len(first) == 2


def test_same_filename_with_different_content_is_accepted(tmp_path):
    accepted, rejected, skipped = process_new_uploads([
        _upload(tmp_path, "same.py", b"print(1)"),
        _upload(tmp_path, "same.py", b"print(2)"),
    ])
    assert [item["name"] for item in accepted] == ["same.py", "same.py"]
    assert accepted[0]["sha256"] != accepted[1]["sha256"]
    assert not rejected and skipped == 0


def test_different_filenames_with_identical_content_are_deduplicated(tmp_path):
    accepted, rejected, skipped = process_new_uploads([
        _upload(tmp_path, "first.py", b"print('same')"),
        _upload(tmp_path, "renamed.py", b"print('same')"),
    ])
    assert [item["name"] for item in accepted] == ["first.py"]
    assert not rejected and skipped == 1


def test_mixed_batch_skips_existing_and_adds_new_files_in_order(tmp_path):
    existing = [_record(tmp_path, "a.py", b"a = 1"), _record(tmp_path, "b.py", b"b = 2")]
    accepted, rejected, skipped = process_new_uploads([
        _upload(tmp_path, "a-copy.py", b"a = 1"),
        _upload(tmp_path, "b-copy.py", b"b = 2"),
        _upload(tmp_path, "c.py", b"c = 3"),
        _upload(tmp_path, "d.py", b"d = 4"),
    ], existing_records=existing)
    assert [item["name"] for item in accepted] == ["c.py", "d.py"]
    assert not rejected and skipped == 2
    assert [item["name"] for item in existing] == ["a.py", "b.py"]


def test_removing_record_allows_same_content_to_be_uploaded_again(tmp_path):
    file_bytes = b"value = 7"
    existing = [_record(tmp_path, "again.py", file_bytes)]
    accepted, rejected, skipped = process_new_uploads(
        [_upload(tmp_path, "again.py", file_bytes)], existing_records=[]
    )
    assert len(accepted) == 1 and not rejected and skipped == 0
    assert existing[0]["sha256"] == accepted[0]["sha256"]


def test_add_unique_record_is_idempotent_across_repeated_reruns(tmp_path):
    record = _record(tmp_path, "once.py", b"answer = 42")
    workspace, added = add_unique_record([], record)
    assert added and len(workspace) == 1
    for _ in range(3):
        workspace, added = add_unique_record(workspace, record)
        assert not added
        assert len(workspace) == 1


def test_deduplication_counts_match_added_and_skipped_files(tmp_path):
    existing = [_record(tmp_path, "old.py", b"old = 1")]
    accepted, rejected, skipped = process_new_uploads([
        _upload(tmp_path, "old-again.py", b"old = 1"),
        _upload(tmp_path, "new.py", b"new = 2"),
    ], existing_records=existing)
    assert len(accepted) == 1
    assert skipped == 1
    assert len(rejected) == 0


def test_duplicate_detection_is_scoped_to_each_workspace(tmp_path):
    record = _record(tmp_path, "private.py", b"session_value = 9")
    workspace_a, added_a = add_unique_record([], record)
    workspace_b, added_b = add_unique_record([], record)
    assert added_a and added_b
    assert len(workspace_a) == len(workspace_b) == 1

    retry_a, added_retry_a = add_unique_record(workspace_a, record)
    retry_b, added_retry_b = add_unique_record(workspace_b, record)
    assert not added_retry_a and not added_retry_b
    assert len(retry_a) == len(retry_b) == 1


def test_streamlit_repeated_validate_clicks_are_idempotent_and_mixed_uploads_work(tmp_path):
    from streamlit.testing.v1 import AppTest

    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(str(app_path)).run()
    app.radio(key="page_navigation").set_value("Upload & Analyze")
    app = app.run()

    original = [
        ("one.py", _write_upload(tmp_path, "one.py", b"print(1)"), "text/x-python"),
        ("two.py", _write_upload(tmp_path, "two.py", b"print(2)"), "text/x-python"),
    ]
    app.file_uploader(key="uploads_0").set_value(original)
    app = app.run()

    for attempt in range(4):
        next(button for button in app.button if "Validate" in button.label).click()
        app = app.run()
        assert len(app.session_state["uploaded_files"]) == 2
        assert len(app.exception) == 0
        if attempt == 0:
            assert "2 files added successfully" in app.success[0].value
        else:
            assert "2 duplicate files skipped" in app.info[0].value

    mixed = original + [
        ("three.py", _write_upload(tmp_path, "three.py", b"print(3)"), "text/x-python")
    ]
    app.file_uploader(key="uploads_0").set_value(mixed)
    app = app.run()
    next(button for button in app.button if "Validate" in button.label).click()
    app = app.run()
    assert len(app.session_state["uploaded_files"]) == 3
    assert [record["name"] for record in app.session_state["uploaded_files"]] == [
        "one.py", "two.py", "three.py"
    ]
    assert "1 file added successfully" in app.success[0].value
    assert "2 duplicate files skipped" in app.success[0].value

    next(button for button in app.button if "Clear all submissions" in button.label).click()
    app = app.run()
    assert app.session_state["uploaded_files"] == []
    app.file_uploader(key="uploads_1").set_value(original[:1])
    app = app.run()
    next(button for button in app.button if "Validate" in button.label).click()
    app = app.run()
    assert len(app.session_state["uploaded_files"]) == 1
    assert app.session_state["uploaded_files"][0]["name"] == "one.py"


def _write_upload(tmp_path, name, content):
    path = tmp_path / f"app_{len(list(tmp_path.iterdir()))}_{Path(name).name}"
    path.write_bytes(content)
    return path.read_bytes()
