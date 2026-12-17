# -*- coding: utf-8 -*-
import json

from core import app_version


def test_fallback_when_missing(tmp_path):
    manifest = app_version.load_manifest(tmp_path)
    assert manifest.label == "v0.0.0（0）"
    assert manifest.id == "0.0.0+0"
    assert app_version.load_embedded_history(tmp_path) == []


def test_fallback_when_corrupt(tmp_path):
    (tmp_path / "version.json").write_text("{bad", encoding="utf-8")
    (tmp_path / "history-recent.json").write_text("[]", encoding="utf-8")
    assert app_version.load_manifest(tmp_path).label == "v0.0.0（0）"
    assert app_version.load_embedded_history(tmp_path) == []


def test_load_manifest_and_history(tmp_path):
    (tmp_path / "version.json").write_text(json.dumps({
        "id": "1.1.0+5", "v": 5, "label": "v1.1.0（5）", "builtAt": "2026-12-17T00:00:00Z",
    }), encoding="utf-8")
    history = {"history": [
        {"v": i, "semver": "1.0.0", "date": "2026-12-17", "title": f"t{i}",
         "details": [{"h": "h", "t": "x"}]}
        for i in (3, 1, 2)
    ]}
    (tmp_path / "history-recent.json").write_text(json.dumps(history, ensure_ascii=False), encoding="utf-8")

    manifest = app_version.load_manifest(tmp_path)
    assert manifest.id == "1.1.0+5"
    assert manifest.v == 5
    assert manifest.label == "v1.1.0（5）"
    entries = app_version.load_embedded_history(tmp_path)
    assert [e["v"] for e in entries] == [3, 2, 1]


def test_history_limit(tmp_path):
    history = {"history": [
        {"v": i, "semver": "1.0.0", "date": "2026-12-17", "title": f"t{i}",
         "details": [{"h": "h", "t": "x"}]}
        for i in range(1, 26)
    ]}
    (tmp_path / "history-recent.json").write_text(json.dumps(history, ensure_ascii=False), encoding="utf-8")
    entries = app_version.load_embedded_history(tmp_path, limit=20)
    assert len(entries) == 20
    assert entries[0]["v"] == 25 and entries[-1]["v"] == 6


def test_history_html_escapes():
    from ui.history_dialog import render_history_html

    html = render_history_html([{
        "v": 1, "semver": "1.0.0", "date": "2026-12-17", "title": "<b>x</b>",
        "details": [{"h": "<i>h</i>", "t": "<script>alert(1)</script>"}],
    }])
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "&lt;b&gt;x&lt;/b&gt;" in html
    assert "v1.0.0（1）" in html
