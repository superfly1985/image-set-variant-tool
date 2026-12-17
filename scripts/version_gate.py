# -*- coding: utf-8 -*-
"""构建门禁：校验 changelog.json 与 git 提交计数，生成 version.json / history.json。

用法：
    python scripts/version_gate.py [--repo-root 仓库根] [--out-dir 发布] [--build-dir build]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RECENT_LIMIT = 20


class GateError(Exception):
    """门禁校验失败（构建必须停止）。"""


def validate_changelog(doc) -> List[Dict]:
    """校验 changelog.json 结构，返回原始条目列表。"""
    if not isinstance(doc, dict) or not isinstance(doc.get("history"), list):
        raise GateError("changelog.json 缺少 history 数组")
    entries = doc["history"]
    if not entries:
        raise GateError("履历落后：缺本批条目，请补写后构建（changelog.json 的 history 为空）")

    seen = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise GateError("履历条目格式不正确")
        if "v" not in entry:
            raise GateError("履历条目缺少 v")
        try:
            v = int(entry["v"])
        except (TypeError, ValueError):
            raise GateError(f"履历 v 不是整数：{entry.get('v')}")
        if v <= 0:
            raise GateError(f"履历 v 必须大于 0：{v}")
        if v in seen:
            raise GateError(f"履历 v 重复：{v}")
        seen.add(v)

        semver = str(entry.get("semver", ""))
        if not SEMVER_RE.match(semver):
            raise GateError(f"履历 semver 格式不正确：{semver}")

        date_text = str(entry.get("date", ""))
        if not DATE_RE.match(date_text):
            raise GateError(f"履历 date 格式不正确：{date_text}")
        try:
            datetime.strptime(date_text, "%Y-%m-%d")
        except ValueError:
            raise GateError(f"履历 date 不是有效日期：{date_text}")

        title = entry.get("title")
        if not isinstance(title, str) or not title.strip():
            raise GateError(f"履历 v={v} 缺少 title")
        if len(title) > 30:
            raise GateError(f"履历 v={v} 的 title 超过 30 字")

        details = entry.get("details")
        if not isinstance(details, list) or not details:
            raise GateError(f"履历 v={v} 缺少 details")
        for detail in details:
            if (not isinstance(detail, dict)
                    or not str(detail.get("h", "")).strip()
                    or not str(detail.get("t", "")).strip()):
                raise GateError(f"履历 v={v} 的 details 存在空标题或空摘要")
    return entries


def git_commit_count(repo_root: Path) -> int:
    """构建号 = git rev-list --count HEAD；仓库还没有提交时返回 0。"""
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_root), "rev-list", "--count", "HEAD"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
    except FileNotFoundError:
        raise GateError("找不到 git 命令，无法计算构建号")
    if result.returncode != 0:
        verify = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--verify", "HEAD"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if verify.returncode != 0:
            return 0
        raise GateError("无法计算 git 提交计数")
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    if not lines:
        raise GateError("无法计算 git 提交计数")
    try:
        return int(lines[0].strip())
    except ValueError:
        raise GateError("无法计算 git 提交计数")


def check_gap(latest_v: int, count: int) -> int:
    """gap = v - count：0/1 放行；<0 落后；>=2 超前。返回 gap。"""
    gap = latest_v - count
    if gap < 0:
        raise GateError(
            f"履历落后：缺本批条目，请补写后构建（最新履历 v={latest_v}，当前提交计数={count}）"
        )
    if gap >= 2:
        raise GateError(
            f"v 超前：把最新条目 v 修正为当前计数+1"
            f"（最新履历 v={latest_v}，当前提交计数={count}，应为 {count + 1}）"
        )
    return gap


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run_gate(repo_root: Path | str, out_dir: Path | str | None = None,
             build_dir: Path | str | None = None) -> Dict:
    """执行门禁并生成产物，返回 version.json 内容。失败抛 GateError。"""
    repo = Path(repo_root).resolve()
    out_path = Path(out_dir) if out_dir is not None else repo / "发布"
    build_path = Path(build_dir) if build_dir is not None else repo / "build"

    changelog_path = repo / "changelog.json"
    if not changelog_path.exists():
        raise GateError("找不到 changelog.json")
    try:
        doc = json.loads(changelog_path.read_text(encoding="utf-8-sig"))
    except ValueError as exc:
        raise GateError(f"changelog.json 不是有效 JSON：{exc}")
    entries = validate_changelog(doc)

    count = git_commit_count(repo)
    sorted_entries = sorted(entries, key=lambda e: int(e["v"]), reverse=True)
    latest = sorted_entries[0]
    latest_v = int(latest["v"])
    gap = check_gap(latest_v, count)

    semver = str(latest["semver"])
    manifest = {
        "id": f"{semver}+{latest_v}",
        "v": latest_v,
        "label": f"v{semver}（{latest_v}）",
        "builtAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    history = {"history": sorted_entries}
    recent = {"history": sorted_entries[:RECENT_LIMIT]}

    _write_json(out_path / "version.json", manifest)
    _write_json(out_path / "history.json", history)
    _write_json(build_path / "version.json", manifest)
    _write_json(build_path / "history-recent.json", recent)
    manifest["_gap"] = gap
    manifest["_count"] = count
    return manifest


def main(argv: List[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    parser = argparse.ArgumentParser(description="版本号与更新履历门禁")
    parser.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--build-dir", default=None)
    args = parser.parse_args(argv)
    try:
        manifest = run_gate(args.repo_root, args.out_dir, args.build_dir)
    except GateError as exc:
        print(f"构建失败：{exc}")
        return 1
    print(f"版本检查通过：{manifest['label']}（提交计数 {manifest['_count']}，gap {manifest['_gap']}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
