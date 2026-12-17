# -*- coding: utf-8 -*-
"""读取内嵌版本清单与最近 20 条履历。"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional


@dataclass(frozen=True)
class VersionManifest:
    id: str
    v: int
    label: str
    builtAt: str


FALLBACK_MANIFEST = VersionManifest(id="0.0.0+0", v=0, label="v0.0.0（0）", builtAt="")


def resource_dir() -> Path:
    """打包后为 PyInstaller 的 _MEIPASS；源码运行时为仓库 build/ 目录。"""
    meipass = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and meipass:
        return Path(meipass)
    return Path(__file__).resolve().parents[2] / "build"


def normalize_history(raw) -> List[Dict]:
    """清洗并规范履历条目，按 v 从新到旧排序。"""
    entries: List[Dict] = []
    if not isinstance(raw, list):
        return entries
    for item in raw:
        if not isinstance(item, dict):
            continue
        try:
            v = int(item.get("v", 0))
        except (TypeError, ValueError):
            continue
        details = []
        for d in item.get("details") or []:
            if isinstance(d, dict):
                details.append({"h": str(d.get("h", "")), "t": str(d.get("t", ""))})
        entries.append({
            "v": v,
            "semver": str(item.get("semver", "")),
            "date": str(item.get("date", "")),
            "title": str(item.get("title", "")),
            "details": details,
        })
    entries.sort(key=lambda e: e["v"], reverse=True)
    return entries


def load_manifest(base_dir: Optional[Path] = None) -> VersionManifest:
    """读取 version.json；缺失或损坏时回退 v0.0.0（0），不影响启动。"""
    folder = Path(base_dir) if base_dir is not None else resource_dir()
    path = folder / "version.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("id"):
            return VersionManifest(
                id=str(data["id"]),
                v=int(data.get("v", 0)),
                label=str(data.get("label", data["id"])),
                builtAt=str(data.get("builtAt", "")),
            )
    except (OSError, ValueError, TypeError):
        pass
    return FALLBACK_MANIFEST


def load_embedded_history(base_dir: Optional[Path] = None, limit: int = 20) -> List[Dict]:
    """读取内嵌的最近 20 条履历。"""
    folder = Path(base_dir) if base_dir is not None else resource_dir()
    path = folder / "history-recent.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, dict):
        return []
    return normalize_history(data.get("history"))[:limit]
