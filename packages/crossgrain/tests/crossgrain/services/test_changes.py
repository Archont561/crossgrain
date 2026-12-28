from crossgrain.services import changes


def test_change_service_delegates_base_and_root(monkeypatch, tmp_path):
    calls = []

    def adapter(root, base):
        calls.append((root, base))
        return ["src/deleted.py"]

    monkeypatch.setattr(changes, "_git_changes", adapter)
    assert changes.git_changes(tmp_path, "HEAD") == ["src/deleted.py"]
    assert calls == [(tmp_path, "HEAD")]
