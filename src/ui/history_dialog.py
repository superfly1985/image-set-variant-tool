# -*- coding: utf-8 -*-
"""更新履历弹窗：首屏显示内嵌最近 20 条，在线拉取完整 history.json。"""
from __future__ import annotations

import html
from typing import Dict, List, Optional

from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPushButton, QTextBrowser,
                               QVBoxLayout)

from core import app_version
from core.app_version import VersionManifest
from ui.worker import FetchHistoryThread


def render_history_html(entries: List[Dict]) -> str:
    parts = [
        '<html><body style="font-family: \'Microsoft YaHei UI\', sans-serif; color: #1f2937;">'
    ]
    if not entries:
        parts.append('<p style="color:#6b7280;">暂无更新履历</p>')
    for entry in entries:
        v = entry.get("v", "")
        semver = html.escape(str(entry.get("semver", "")))
        date = html.escape(str(entry.get("date", "")))
        title = html.escape(str(entry.get("title", "")))
        parts.append('<div style="margin: 0 0 18px 0;">')
        parts.append(f'<div style="font-size: 16px; font-weight: 700; color: #111827;">{title}</div>')
        parts.append(f'<div style="color: #6b7280; font-size: 12px; margin: 2px 0 6px 0;">'
                     f'v{semver}（{v}） · {date}</div>')
        parts.append('<ul style="margin: 0; padding-left: 18px;">')
        for detail in entry.get("details", []):
            h = html.escape(str(detail.get("h", "")))
            t = html.escape(str(detail.get("t", "")))
            parts.append(f'<li style="margin-bottom: 4px;"><b>{h}</b>：{t}</li>')
        parts.append('</ul></div>')
    parts.append('</body></html>')
    return "".join(parts)


class HistoryDialog(QDialog):
    def __init__(self, version: VersionManifest, update_url: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("更新履历")
        self.resize(680, 640)
        self._thread: Optional[FetchHistoryThread] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(8)

        head = QLabel(f"当前版本：{version.label}")
        head.setStyleSheet("font-size: 15px; font-weight: 600; color: #111827;")
        root.addWidget(head)

        self._browser = QTextBrowser()
        root.addWidget(self._browser, 1)

        bottom = QHBoxLayout()
        self._note = QLabel("")
        self._note.setStyleSheet("color: #6b7280;")
        close_btn = QPushButton("关闭")
        close_btn.setFixedWidth(76)
        close_btn.clicked.connect(self.accept)
        bottom.addWidget(self._note, 1)
        bottom.addWidget(close_btn)
        root.addLayout(bottom)

        embedded = app_version.load_embedded_history()
        self._render(embedded, "离线：显示最近 20 条")

        if update_url:
            self._thread = FetchHistoryThread(update_url, self)
            self._thread.done.connect(self._on_loaded)
            self._thread.start()

    def _render(self, entries: List[Dict], note: str) -> None:
        self._browser.setHtml(render_history_html(entries))
        self._note.setText(note)

    def _on_loaded(self, entries) -> None:
        if entries:
            self._render(entries, "已加载完整履历")
        else:
            self._note.setText("离线：显示最近 20 条")

    def closeEvent(self, event) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._thread.wait(5500)
        super().closeEvent(event)
