# -*- coding: utf-8 -*-
"""读取 config.json 的 UpdateUrl，拉取 version.json / history.json 并打开更新位置。"""
from __future__ import annotations

import json
import os
import sys
import webbrowser
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse, unquote
from urllib.request import Request, urlopen

from core.app_version import normalize_history

TIMEOUT_SECONDS = 5.0
DEFAULT_CONFIG = {"UpdateUrl": ""}


def app_dir() -> Path:
    """打包后为 exe 所在目录；源码运行时为仓库根目录。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def load_config(config_path: Optional[Path | str] = None) -> Dict:
    """读取 config.json；缺失时生成默认配置（写不了也不报错）。"""
    path = Path(config_path) if config_path is not None else app_dir() / "config.json"
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            if isinstance(data, dict):
                merged = dict(DEFAULT_CONFIG)
                merged.update(data)
                return merged
        except (OSError, ValueError):
            pass
        return dict(DEFAULT_CONFIG)
    try:
        path.write_text(json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError:
        pass
    return dict(DEFAULT_CONFIG)


def get_update_url(config_path: Optional[Path | str] = None) -> str:
    url = load_config(config_path).get("UpdateUrl", "")
    return str(url).strip() if url is not None else ""


def combine(base: str, filename: str) -> str:
    """把 UpdateUrl 与文件名拼接：支持 http/https/file 与本地目录。"""
    base = (base or "").strip()
    if not base:
        return ""
    lowered = base.lower()
    if lowered.startswith(("http://", "https://", "file://")):
        return base.rstrip("/") + "/" + filename
    return str(Path(base) / filename)


def fetch_text(location: str, timeout: float = TIMEOUT_SECONDS) -> str:
    """读取 URL 或本地文件文本；失败返回空字符串。"""
    if not location:
        return ""
    try:
        lowered = location.lower()
        if lowered.startswith(("http://", "https://", "file://")):
            req = Request(location, headers={"User-Agent": "PhotoSetVariant"})
            with urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="replace")
        return Path(location).read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001 - 离线/超时/坏地址都静默失败
        return ""


def fetch_version(update_url: str) -> Optional[Dict]:
    """拉取 version.json，返回含 id 的字典；失败返回 None。"""
    text = fetch_text(combine(update_url, "version.json"))
    if not text:
        return None
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if isinstance(data, dict) and data.get("id"):
        return data
    return None


def fetch_history(update_url: str) -> Optional[List[Dict]]:
    """拉取 history.json 并规范为履历列表；失败返回 None。"""
    text = fetch_text(combine(update_url, "history.json"))
    if not text:
        return None
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("history"), list):
        return None
    return normalize_history(data.get("history"))


def open_update_location(update_url: str) -> None:
    """打开更新位置：http 用浏览器，本地目录/文件用资源管理器。"""
    location = (update_url or "").strip()
    if not location:
        return
    try:
        lowered = location.lower()
        if lowered.startswith(("http://", "https://")):
            webbrowser.open(location)
            return
        if lowered.startswith("file://"):
            location = unquote(urlparse(location).path)
            if os.name == "nt" and location.startswith("/") and len(location) > 2 and location[2] == ":":
                location = location[1:]
        os.startfile(location)  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001 - 打不开更新位置不影响主流程
        pass
