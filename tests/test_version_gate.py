# -*- coding: utf-8 -*-
import json
import subprocess

import pytest

import version_gate


def _entry(v=1, semver="1.0.0", date="2026-12-17", title="首个版本", details=None):
    return {
        "v": v,
        "semver": semver,
        "date": date,
        "title": title,
        "details": details if details is not None else [{"h": "新增", "t": "首个功能"}],
    }


def test_validate_ok():
    entries = version_gate.validate_changelog({"history": [_entry()]})
    assert len(entries) == 1


@pytest.mark.parametrize("bad", [
    None,
    {},
    {"history": []},
    {"history": [{}]},
    {"history": [{**_entry(), "v": 0}]},
    {"history": [_entry(), _entry()]},
    {"history": [{**_entry(), "semver": "1.0"}]},
    {"history": [{**_entry(), "date": "2026/12/17"}]},
    {"history": [{**_entry(), "date": "2026-13-40"}]},
    {"history": [{**_entry(), "title": ""}]},
    {"history": [{**_entry(), "title": "x" * 31}]},
    {"history": [{**_entry(), "details": []}]},
    {"history": [{**_entry(), "details": [{"h": "", "t": "t"}]}]},
    {"history": [{**_entry(), "details": [{"h": "h", "t": " "}]}]},
])
def test_validate_rejects(bad):
    with pytest.raises(version_gate.GateError):
        version_gate.validate_changelog(bad)


def test_check_gap():
    assert version_gate.check_gap(5, 5) == 0
    assert version_gate.check_gap(6, 5) == 1
    with pytest.raises(version_gate.GateError, match="履历落后"):
        version_gate.check_gap(4, 5)
    with pytest.raises(version_gate.GateError, match="v 超前"):
        version_gate.check_gap(7, 5)


def _git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                   text=True, encoding="utf-8", errors="replace")


def _init_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "tester")
    _git(repo, "config", "user.email", "tester@example.com")
    return repo


def _write_changelog(repo, entries):
    (repo / "changelog.json").write_text(
        json.dumps({"history": entries}, ensure_ascii=False, indent=2), encoding="utf-8")


def test_run_gate_end_to_end(tmp_path):
    repo = _init_repo(tmp_path)
    (repo / "a.txt").write_text("a", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "c1")

    # 提交计数 1，履历 v=1 -> gap 0 通过，并生成产物
    _write_changelog(repo, [_entry(v=1)])
    manifest = version_gate.run_gate(repo, repo / "发布", repo / "build")
    assert manifest["id"] == "1.0.0+1"
    assert manifest["label"] == "v1.0.0（1）"
    assert manifest["v"] == 1
    assert manifest["_count"] == 1
    assert manifest["_gap"] == 0
    assert manifest["builtAt"].endswith("Z")
    version = json.loads((repo / "发布" / "version.json").read_text(encoding="utf-8"))
    assert version == {k: manifest[k] for k in ("id", "v", "label", "builtAt")}
    history = json.loads((repo / "发布" / "history.json").read_text(encoding="utf-8"))
    assert history["history"][0]["v"] == 1
    recent = json.loads((repo / "build" / "history-recent.json").read_text(encoding="utf-8"))
    assert recent["history"][0]["v"] == 1

    # 履历 v=2、提交计数 1 -> gap 1 放行（履历先写、提交未落）
    _write_changelog(repo, [_entry(v=1), _entry(v=2, semver="1.1.0")])
    manifest = version_gate.run_gate(repo, repo / "发布", repo / "build")
    assert manifest["_gap"] == 1
    assert manifest["label"] == "v1.1.0（2）"

    # 提交后计数 2 -> gap 0
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "c2")
    manifest = version_gate.run_gate(repo, repo / "发布", repo / "build")
    assert manifest["_count"] == 2 and manifest["_gap"] == 0

    # 又有两笔提交但没写履历 -> gap -2 履历落后
    for i in range(2):
        (repo / "b.txt").write_text(str(i), encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-m", f"c{3 + i}")
    with pytest.raises(version_gate.GateError, match="履历落后"):
        version_gate.run_gate(repo, repo / "发布", repo / "build")

    # v=5（计数 4 + 1）-> gap 1 放行
    _write_changelog(repo, [_entry(v=1), _entry(v=2, semver="1.1.0"), _entry(v=5, semver="1.2.0")])
    manifest = version_gate.run_gate(repo, repo / "发布", repo / "build")
    assert manifest["_gap"] == 1

    # v=6（计数 4 + 2）-> gap 2 超前
    _write_changelog(repo, [_entry(v=1), _entry(v=2, semver="1.1.0"), _entry(v=6, semver="1.2.0")])
    with pytest.raises(version_gate.GateError, match="v 超前"):
        version_gate.run_gate(repo, repo / "发布", repo / "build")


def test_recent_history_limited_to_20(tmp_path):
    repo = _init_repo(tmp_path)
    (repo / "a.txt").write_text("a", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "c1")
    entries = [_entry(v=1)]
    for i in range(2, 25):
        entries.append(_entry(v=i, semver="1.0.0", title=f"第{i}版"))
    _write_changelog(repo, entries)
    # 最新 v=24, count=1 -> 超前，先验证会拦
    with pytest.raises(version_gate.GateError, match="v 超前"):
        version_gate.run_gate(repo, repo / "发布", repo / "build")


def test_cli_reports_failure(tmp_path, capsys):
    repo = _init_repo(tmp_path)
    (repo / "a.txt").write_text("a", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "c1")
    (repo / "changelog.json").write_text(json.dumps({"history": [_entry(v=5)]}), encoding="utf-8")
    code = version_gate.main(["--repo-root", str(repo)])
    assert code == 1
    captured = capsys.readouterr()
    assert "构建失败" in captured.out and "v 超前" in captured.out
