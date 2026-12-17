# -*- coding: utf-8 -*-
"""两种输出模式的命名与重名后缀规则。"""
from __future__ import annotations

from pathlib import Path
from typing import Optional, Set


def digits_for_count(count: int) -> int:
    """序号位数：默认两位，超过 99 自动升位。"""
    return max(2, len(str(max(1, int(count)))))


def index_text(k: int, count: int) -> str:
    return f"{k:0{digits_for_count(count)}d}"


def group_folder_name(first_stem: str, k: int, count: int) -> str:
    """成套输出的文件夹名：<首张原图名>_<两位序号>。"""
    return f"{first_stem}_{index_text(k, count)}"


IMAGE_FOLDER_SUFFIX = "_按图"


def image_folder_name(stem: str) -> str:
    """按图输出的文件夹名：<原图名>_按图。"""
    return f"{stem}{IMAGE_FOLDER_SUFFIX}"


def resolve_unique_dir(parent: Path | str, base: str, reserved: Optional[Set[Path]] = None) -> Path:
    """返回 parent 下不存在的目录路径：已存在或已预留则追加 " (2)"、" (3)"…"""
    parent_path = Path(parent)
    i = 1
    while True:
        name = base if i == 1 else f"{base} ({i})"
        candidate = parent_path / name
        if not candidate.exists() and (reserved is None or candidate not in reserved):
            if reserved is not None:
                reserved.add(candidate)
            return candidate
        i += 1


def resolve_unique_file(folder: Path | str, stem: str, suffix: str = ".jpg",
                        reserved: Optional[Set[Path]] = None) -> Path:
    """返回 folder 下不存在的文件路径：已存在或已预留则追加 " (2)"、" (3)"…"""
    folder_path = Path(folder)
    i = 1
    while True:
        base = stem if i == 1 else f"{stem} ({i})"
        candidate = folder_path / f"{base}{suffix}"
        if not candidate.exists() and (reserved is None or candidate not in reserved):
            if reserved is not None:
                reserved.add(candidate)
            return candidate
        i += 1
