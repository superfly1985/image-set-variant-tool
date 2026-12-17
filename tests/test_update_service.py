# -*- coding: utf-8 -*-
import json

from core import update_service


def _write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def test_config_defaults_and_update_url(tmp_path):
    cfg = tmp_path / "config.json"
    assert update_service.get_update_url(cfg) == ""
    assert cfg.exists()
    assert json.loads(cfg.read_text(encoding="utf-8")) == {"UpdateUrl": ""}

    cfg.write_text(json.dumps({"UpdateUrl": "   "}), encoding="utf-8")
    assert update_service.get_update_url(cfg) == ""

    cfg.write_text(json.dumps({"UpdateUrl": "/some/dir"}), encoding="utf-8")
    assert update_service.get_update_url(cfg) == "/some/dir"

    cfg.write_text("{bad json", encoding="utf-8")
    assert update_service.get_update_url(cfg) == ""


def test_load_config_accepts_bom(tmp_path):
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"UpdateUrl": "abc"}), encoding="utf-8-sig")
    assert update_service.get_update_url(cfg) == "abc"


def test_combine():
    assert update_service.combine("https://example.com/rel/", "version.json") == \
        "https://example.com/rel/version.json"
    assert update_service.combine("https://example.com/rel", "version.json") == \
        "https://example.com/rel/version.json"
    assert update_service.combine("file:///C:/rel", "version.json") == "file:///C:/rel/version.json"
    assert update_service.combine("", "version.json") == ""
    assert update_service.combine(r"C:\rel", "version.json").endswith("version.json")


def test_fetch_from_local_dir(tmp_path):
    _write(tmp_path / "version.json", {"id": "1.2.0+5", "v": 5, "label": "v1.2.0（5）", "builtAt": "x"})
    _write(tmp_path / "history.json", {"history": [
        {"v": 4, "semver": "1.1.0", "date": "2026-12-16", "title": "旧", "details": [{"h": "a", "t": "b"}]},
        {"v": 5, "semver": "1.2.0", "date": "2026-12-17", "title": "新", "details": [{"h": "c", "t": "d"}]},
    ]})
    url = str(tmp_path)
    version = update_service.fetch_version(url)
    assert version["id"] == "1.2.0+5"
    history = update_service.fetch_history(url)
    assert [e["v"] for e in history] == [5, 4]
    assert history[0]["details"] == [{"h": "c", "t": "d"}]


def test_fetch_bad_returns_none(tmp_path):
    (tmp_path / "version.json").write_text("{bad", encoding="utf-8")
    (tmp_path / "history.json").write_text('{"history": 1}', encoding="utf-8")
    assert update_service.fetch_version(str(tmp_path)) is None
    assert update_service.fetch_history(str(tmp_path)) is None
    assert update_service.fetch_version("") is None
    assert update_service.fetch_history(str(tmp_path / "missing")) is None


def test_open_update_location_empty_noop():
    update_service.open_update_location("")
