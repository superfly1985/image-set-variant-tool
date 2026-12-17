# -*- coding: utf-8 -*-
"""右侧参数区：张数、角度、明暗、色温、输出模式、输出目录。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QStandardPaths
from PySide6.QtWidgets import (QButtonGroup, QFileDialog, QGridLayout, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QRadioButton, QSlider, QSpinBox,
                               QVBoxLayout, QWidget)

from core import params
from core.generator import MODE_IMAGE, MODE_SET


def _default_output_dir() -> str:
    docs = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    if not docs:
        docs = str(Path.home())
    return str(Path(docs) / "图片成套变体输出")


class ParamsPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(340)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        # --- 生成参数 ---
        gen_box = QGroupBox("生成参数")
        grid = QGridLayout(gen_box)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(1, 1)

        grid.addWidget(QLabel("生成张数"), 0, 0)
        self._count = QSpinBox()
        self._count.setRange(params.COUNT_MIN, params.COUNT_MAX)
        self._count.setValue(params.DEFAULT_COUNT)
        self._count.setToolTip("每张原图各生成 N 张，同时就是生成 N 套")
        grid.addWidget(self._count, 0, 1, 1, 2)

        self._angle, _ = self._add_slider(
            grid, 1, "角度上限", params.ANGLE_MAX_TENTHS,
            round(params.DEFAULT_MAX_ANGLE * 10), lambda v: f"{v / 10:.1f}°")
        self._exposure, _ = self._add_slider(
            grid, 2, "明暗幅度", params.EXPOSURE_MAX_PERCENT,
            round(params.DEFAULT_EXPOSURE_AMP * 100), lambda v: f"±{v}%")
        self._wb, _ = self._add_slider(
            grid, 3, "色温幅度", params.WB_MAX_PERCENT,
            round(params.DEFAULT_WB_AMP * 100), lambda v: f"±{v}%")
        root.addWidget(gen_box)

        # --- 输出模式 ---
        mode_box = QGroupBox("输出模式")
        mode_layout = QVBoxLayout(mode_box)
        mode_layout.setSpacing(6)
        self._radio_set = QRadioButton("成套输出（一套一个文件夹）")
        self._radio_image = QRadioButton("按图输出（一张原图一个文件夹）")
        self._radio_set.setChecked(True)
        self._radio_set.setToolTip("例：A_01/ 里放 A_01.jpg B_01.jpg …，10 套就是 10 个文件夹")
        self._radio_image.setToolTip("例：A_按图/ 里放 A_01.jpg … A_10.jpg，4 张原图就是 4 个文件夹")
        self._mode_group = QButtonGroup(self)
        self._mode_group.addButton(self._radio_set, 0)
        self._mode_group.addButton(self._radio_image, 1)
        mode_layout.addWidget(self._radio_set)
        mode_layout.addWidget(self._radio_image)
        root.addWidget(mode_box)

        # --- 输出目录 ---
        out_box = QGroupBox("输出目录")
        out_layout = QVBoxLayout(out_box)
        row = QHBoxLayout()
        row.setSpacing(6)
        self._out_edit = QLineEdit()
        self._out_edit.setPlaceholderText("选择生成图片保存的位置")
        self._browse_btn = QPushButton("浏览…")
        self._browse_btn.setFixedWidth(64)
        self._browse_btn.clicked.connect(self._browse)
        row.addWidget(self._out_edit, 1)
        row.addWidget(self._browse_btn)
        out_layout.addLayout(row)
        root.addWidget(out_box)
        root.addStretch(1)

        self._out_edit.setText(_default_output_dir())

    @staticmethod
    def _add_slider(grid: QGridLayout, row: int, title: str, maximum: int, default: int, fmt):
        grid.addWidget(QLabel(title), row, 0)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, maximum)
        slider.setValue(max(0, min(maximum, default)))
        value_label = QLabel(fmt(slider.value()))
        value_label.setMinimumWidth(46)
        value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        def on_change(v: int) -> None:
            value_label.setText(fmt(v))

        slider.valueChanged.connect(on_change)
        grid.addWidget(slider, row, 1)
        grid.addWidget(value_label, row, 2)
        return slider, value_label

    def _browse(self) -> None:
        current = self._out_edit.text().strip() or _default_output_dir()
        chosen = QFileDialog.getExistingDirectory(self, "选择输出目录", current)
        if chosen:
            self._out_edit.setText(chosen)

    # --- 取值 ---
    def count(self) -> int:
        return int(self._count.value())

    def max_angle(self) -> float:
        return self._angle.value() / 10.0

    def exposure_amp(self) -> float:
        return self._exposure.value() / 100.0

    def wb_amp(self) -> float:
        return self._wb.value() / 100.0

    def mode(self) -> str:
        return MODE_SET if self._mode_group.checkedId() == 0 else MODE_IMAGE

    def output_dir(self) -> str:
        return self._out_edit.text().strip()

    # --- 设置持久化 ---
    def load_settings(self, settings) -> None:
        def _int(key: str, default: int) -> int:
            try:
                return int(settings.value(key, default))
            except (TypeError, ValueError):
                return default

        def _float(key: str, default: float) -> float:
            try:
                return float(settings.value(key, default))
            except (TypeError, ValueError):
                return default

        self._count.setValue(max(params.COUNT_MIN, min(params.COUNT_MAX, _int("params/count", params.DEFAULT_COUNT))))
        self._angle.setValue(max(0, min(params.ANGLE_MAX_TENTHS,
                                        int(round(_float("params/max_angle", params.DEFAULT_MAX_ANGLE) * 10)))))
        self._exposure.setValue(max(0, min(params.EXPOSURE_MAX_PERCENT,
                                           int(round(_float("params/exposure_amp", params.DEFAULT_EXPOSURE_AMP) * 100)))))
        self._wb.setValue(max(0, min(params.WB_MAX_PERCENT,
                                     int(round(_float("params/wb_amp", params.DEFAULT_WB_AMP) * 100)))))
        mode = str(settings.value("mode", MODE_SET))
        if mode == MODE_IMAGE:
            self._radio_image.setChecked(True)
        else:
            self._radio_set.setChecked(True)
        out_dir = str(settings.value("output_dir", "") or "").strip()
        self._out_edit.setText(out_dir or _default_output_dir())

    def save_settings(self, settings) -> None:
        settings.setValue("params/count", self.count())
        settings.setValue("params/max_angle", self.max_angle())
        settings.setValue("params/exposure_amp", self.exposure_amp())
        settings.setValue("params/wb_amp", self.wb_amp())
        settings.setValue("mode", self.mode())
        settings.setValue("output_dir", self.output_dir())
        settings.sync()
