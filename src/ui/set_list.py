# -*- coding: utf-8 -*-
"""套列表：每个卡片展示一套原图的缩略图与文件名，支持移除。"""
from __future__ import annotations

import os
from typing import List, Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics, QPixmap
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

THUMB_W, THUMB_H = 84, 68
NAME_W = 84


class SetCard(QFrame):
    remove_clicked = Signal(int)

    def __init__(self, index: int, paths: Sequence[str], parent=None):
        super().__init__(parent)
        self.setObjectName("setCard")
        self.setStyleSheet("#setCard { border: 1px solid #d9dee6; border-radius: 8px; background: #ffffff; }")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 8, 10, 10)
        outer.setSpacing(6)

        head = QHBoxLayout()
        title = QLabel(f"第 {index + 1} 套 · {len(paths)} 张")
        title.setStyleSheet("font-weight: 600; color: #223047;")
        remove_btn = QPushButton("移除")
        remove_btn.setFixedWidth(64)
        remove_btn.clicked.connect(lambda _=False, i=index: self.remove_clicked.emit(i))
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(remove_btn)
        outer.addLayout(head)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setFixedHeight(THUMB_H + 34)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        inner = QWidget()
        row = QHBoxLayout(inner)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        for path in paths:
            cell = QVBoxLayout()
            cell.setSpacing(2)
            thumb = QLabel()
            thumb.setFixedSize(THUMB_W, THUMB_H)
            thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
            thumb.setStyleSheet("background: #eef1f5; border-radius: 4px; color: #9aa7b8;")
            pixmap = QPixmap(path)
            if pixmap.isNull():
                thumb.setText("无法预览")
            else:
                thumb.setPixmap(pixmap.scaled(THUMB_W, THUMB_H, Qt.AspectRatioMode.KeepAspectRatio,
                                              Qt.TransformationMode.SmoothTransformation))
            name_label = QLabel()
            name_label.setFixedWidth(NAME_W)
            name_label.setStyleSheet("color: #5a6577; font-size: 11px;")
            name_label.setToolTip(path)
            name_label.setText(QFontMetrics(name_label.font()).elidedText(
                os.path.basename(path), Qt.TextElideMode.ElideMiddle, NAME_W))
            cell.addWidget(thumb, 0, Qt.AlignmentFlag.AlignHCenter)
            cell.addWidget(name_label, 0, Qt.AlignmentFlag.AlignHCenter)
            row.addLayout(cell)
        row.addStretch(1)
        scroll.setWidget(inner)
        outer.addWidget(scroll)


class SetListWidget(QScrollArea):
    sets_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._sets: List[List[str]] = []
        self._container = QWidget()
        self._layout = QVBoxLayout(self._container)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(8)
        self.setWidget(self._container)
        self._rebuild()

    def sets(self) -> List[List[str]]:
        return [list(s) for s in self._sets]

    def count_sets(self) -> int:
        return len(self._sets)

    def total_images(self) -> int:
        return sum(len(s) for s in self._sets)

    def add_set(self, paths: Sequence[str]) -> None:
        paths = [str(p) for p in paths]
        if not paths:
            return
        self._sets.append(paths)
        self._rebuild()
        self.sets_changed.emit()

    def remove_set(self, index: int) -> None:
        if 0 <= index < len(self._sets):
            del self._sets[index]
            self._rebuild()
            self.sets_changed.emit()

    def clear_sets(self) -> None:
        if not self._sets:
            return
        self._sets = []
        self._rebuild()
        self.sets_changed.emit()

    def _rebuild(self) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if not self._sets:
            empty = QLabel("还没有添加图片。\n把一组图片拖进窗口（一次拖入 = 一套），或点右侧“添加一套”。")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet("color: #7b8794; padding: 40px 12px;")
            self._layout.addWidget(empty)
        else:
            for index, paths in enumerate(self._sets):
                card = SetCard(index, paths)
                card.remove_clicked.connect(self.remove_set)
                self._layout.addWidget(card)
        self._layout.addStretch(1)
