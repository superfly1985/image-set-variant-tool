# -*- coding: utf-8 -*-
"""主窗口：套列表、参数区、进度、版本号入口、更新检查。"""
from __future__ import annotations

import os
import threading
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QEvent, QSettings, QThread, QTimer, Qt
from PySide6.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow,
                               QMessageBox, QProgressBar, QPushButton, QVBoxLayout, QWidget)

from core import app_version, update_service
from core.app_version import VersionManifest
from ui.history_dialog import HistoryDialog
from ui.params_panel import ParamsPanel
from ui.set_list import SetListWidget
from ui.worker import FetchVersionThread, RenderWorker

SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


class MainWindow(QMainWindow):
    def __init__(self, settings=None):
        super().__init__()
        self.setWindowTitle("图片成套变体生成工具")
        self.resize(1080, 720)
        self.setMinimumSize(940, 640)
        self.setAcceptDrops(True)

        self._version: VersionManifest = app_version.load_manifest()
        self._settings = settings if settings is not None else QSettings(
            QSettings.Format.IniFormat, QSettings.Scope.UserScope,
            "AwesomeProject", "PhotoSetVariant")

        self._thread = None
        self._worker = None
        self._cancel_event = None
        self._running = False
        self._running_out_root = ""
        self._last_output_root = None

        self._update_thread = None
        self._notified_ids = set()
        self._last_input_dir = str(self._settings.value("last_input_dir", "") or "")

        self._build_ui()
        self._params.load_settings(self._settings)
        self._on_sets_changed()
        QTimer.singleShot(300, self._check_for_update)

    # ---------- 界面搭建 ----------
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # 顶栏
        header = QHBoxLayout()
        title = QLabel("图片成套变体生成工具")
        title.setStyleSheet("font-size: 16px; font-weight: 700; color: #111827;")
        self._version_btn = QPushButton(self._version.label)
        self._version_btn.setObjectName("versionBtn")
        self._version_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._version_btn.setToolTip("点击查看更新履历")
        self._version_btn.setStyleSheet(
            "#versionBtn { border: none; background: transparent; color: #2563eb; "
            "font-weight: 600; padding: 4px 8px; } "
            "#versionBtn:hover { text-decoration: underline; }")
        self._version_btn.clicked.connect(self._open_history)
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self._version_btn)
        root.addLayout(header)

        # 主体：左套列表 + 右参数
        body = QHBoxLayout()
        body.setSpacing(12)

        left = QVBoxLayout()
        left.setSpacing(8)

        drop_zone = QFrame()
        drop_zone.setObjectName("dropZone")
        drop_zone.setFixedHeight(58)
        drop_zone.setStyleSheet(
            "#dropZone { border: 2px dashed #9aa7b8; border-radius: 8px; background: #f7f9fc; }")
        dz_layout = QVBoxLayout(drop_zone)
        dz_layout.setContentsMargins(8, 4, 8, 4)
        dz_label = QLabel("拖拽图片到这里（一次拖入 = 一套）")
        dz_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dz_label.setStyleSheet("color: #4b5563;")
        dz_layout.addWidget(dz_label)
        left.addWidget(drop_zone)

        list_head = QHBoxLayout()
        list_title = QLabel("已添加的套")
        list_title.setStyleSheet("font-weight: 600; color: #374151;")
        self._add_btn = QPushButton("添加一套")
        self._add_btn.clicked.connect(self._on_add_clicked)
        self._clear_btn = QPushButton("清空")
        self._clear_btn.clicked.connect(self._on_clear_clicked)
        list_head.addWidget(list_title)
        list_head.addStretch(1)
        list_head.addWidget(self._add_btn)
        list_head.addWidget(self._clear_btn)
        left.addLayout(list_head)

        self._set_list = SetListWidget()
        self._set_list.sets_changed.connect(self._on_sets_changed)
        left.addWidget(self._set_list, 1)

        body.addLayout(left, 1)
        self._params = ParamsPanel()
        body.addWidget(self._params)
        root.addLayout(body, 1)

        # 底部：状态 + 进度 + 按钮
        self._status = QLabel("就绪")
        self._status.setStyleSheet("color: #374151;")
        root.addWidget(self._status)

        bottom = QHBoxLayout()
        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._progress.setFormat("%v / %m")
        self._progress.setFixedHeight(22)
        self._open_btn = QPushButton("打开输出目录")
        self._open_btn.setEnabled(False)
        self._open_btn.clicked.connect(self._open_output_dir)
        self._start_btn = QPushButton("开始生成")
        self._start_btn.setObjectName("startBtn")
        self._start_btn.setStyleSheet(
            "#startBtn { background: #2563eb; color: #ffffff; font-weight: 600; "
            "padding: 6px 18px; border-radius: 4px; border: none; } "
            "#startBtn:hover { background: #1d4ed8; } "
            "#startBtn:disabled { background: #9db8e8; }")
        self._start_btn.clicked.connect(self._on_start)
        bottom.addWidget(self._progress, 1)
        bottom.addWidget(self._open_btn)
        bottom.addWidget(self._start_btn)
        root.addLayout(bottom)

    # ---------- 拖拽与选图 ----------
    def dragEnterEvent(self, event) -> None:
        mime = event.mimeData()
        if self._running or not mime.hasUrls():
            event.ignore()
            return
        for url in mime.urls():
            if url.isLocalFile() and Path(url.toLocalFile()).suffix.lower() in SUPPORTED_EXTS:
                event.acceptProposedAction()
                return
        event.ignore()

    def dropEvent(self, event) -> None:
        if self._running:
            event.ignore()
            return
        paths = [u.toLocalFile() for u in event.mimeData().urls()
                 if u.isLocalFile() and Path(u.toLocalFile()).suffix.lower() in SUPPORTED_EXTS]
        if paths:
            self._add_set(paths)
            event.acceptProposedAction()
        else:
            event.ignore()

    def _on_add_clicked(self) -> None:
        if self._running:
            return
        start_dir = self._last_input_dir or str(Path.home())
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择一套图片", start_dir, "图片 (*.jpg *.jpeg *.png *.webp *.bmp)")
        if paths:
            self._add_set(paths)

    def _add_set(self, paths) -> None:
        valid, invalid = [], []
        for path in paths:
            try:
                with Image.open(path) as im:
                    im.verify()
                valid.append(path)
            except Exception:  # noqa: BLE001 - 无效文件跳过并提示
                invalid.append(os.path.basename(path))
        if invalid:
            listed = "\n".join(invalid[:10]) + ("\n…" if len(invalid) > 10 else "")
            QMessageBox.warning(self, "部分文件无法读取",
                                "以下文件不是有效图片，已跳过：\n" + listed)
        if not valid:
            return
        self._set_list.add_set(valid)
        self._last_input_dir = os.path.dirname(valid[0])
        self._settings.setValue("last_input_dir", self._last_input_dir)

    def _on_clear_clicked(self) -> None:
        if not self._running:
            self._set_list.clear_sets()

    def _on_sets_changed(self) -> None:
        if self._running:
            return
        count = self._set_list.count_sets()
        if count == 0:
            self._status.setText("就绪")
        else:
            self._status.setText(f"已添加 {count} 套，共 {self._set_list.total_images()} 张原图")

    # ---------- 生成 ----------
    def _on_start(self) -> None:
        if self._running:
            return
        sets = self._set_list.sets()
        if not sets:
            QMessageBox.information(self, "提示", "请先添加至少一套图片。")
            return
        out_root = self._params.output_dir()
        if not out_root:
            QMessageBox.information(self, "提示", "请先选择输出目录。")
            return
        out_path = Path(out_root)
        try:
            out_path.mkdir(parents=True, exist_ok=True)
            probe = out_path / f".write_test_{os.getpid()}.tmp"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
        except OSError as exc:
            QMessageBox.critical(self, "输出目录不可用", f"无法写入输出目录：\n{out_root}\n\n{exc}")
            return

        self._params.save_settings(self._settings)
        self._last_output_root = out_root
        self._running_out_root = out_root

        count = self._params.count()
        total = sum(len(s) for s in sets) * count
        self._progress.setRange(0, max(1, total))
        self._progress.setValue(0)
        self._status.setText(f"准备生成：{len(sets)} 套，共 {total} 张…")

        self._cancel_event = threading.Event()
        self._thread = QThread(self)
        self._worker = RenderWorker(
            sets, out_root, count, self._params.max_angle(),
            self._params.exposure_amp(), self._params.wb_amp(),
            self._params.mode(), self._cancel_event,
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.failed.connect(self._on_worker_failed)
        self._set_running(True)
        self._thread.start()

    def _set_running(self, running: bool) -> None:
        self._running = running
        self._params.setEnabled(not running)
        self._set_list.setEnabled(not running)
        self._add_btn.setEnabled(not running)
        self._clear_btn.setEnabled(not running)
        self._start_btn.setEnabled(not running)
        self._open_btn.setEnabled((not running) and (self._last_output_root is not None))

    def _on_progress(self, done: int, _total: int, text: str) -> None:
        self._progress.setValue(min(done, self._progress.maximum()))
        self._status.setText(text)

    def _teardown_thread(self) -> None:
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait(5000)
            self._thread.deleteLater()
            self._thread = None
        if self._worker is not None:
            self._worker.deleteLater()
            self._worker = None

    def _on_worker_finished(self, result) -> None:
        out_root = self._running_out_root
        self._teardown_thread()
        self._last_output_root = out_root
        self._set_running(False)
        if result.cancelled:
            self._status.setText(f"已取消：已生成 {result.success} 张")
            return
        self._progress.setValue(self._progress.maximum())
        self._status.setText(f"完成：共生成 {result.success} 张，输出到 {out_root}")
        if result.failures:
            shown = "\n".join(result.failures[:8])
            more = f"\n…另有 {len(result.failures) - 8} 条" if len(result.failures) > 8 else ""
            QMessageBox.warning(self, "部分图片生成失败",
                                f"有 {len(result.failures)} 张未生成：\n{shown}{more}")

    def _on_worker_failed(self, message: str) -> None:
        self._teardown_thread()
        self._set_running(False)
        self._status.setText("生成失败")
        QMessageBox.critical(self, "生成失败", message)

    def _open_output_dir(self) -> None:
        path = self._last_output_root or self._params.output_dir()
        if not path or not Path(path).exists():
            QMessageBox.information(self, "提示", "输出目录还不存在，先生成一次。")
            return
        try:
            os.startfile(path)  # type: ignore[attr-defined]
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "无法打开输出目录", str(exc))

    # ---------- 版本与更新 ----------
    def _open_history(self) -> None:
        dialog = HistoryDialog(self._version, update_service.get_update_url(), self)
        dialog.exec()

    def _check_for_update(self) -> None:
        if self._update_thread is not None:
            return
        try:
            url = update_service.get_update_url()
        except Exception:  # noqa: BLE001
            return
        if not url:
            return
        self._update_thread = FetchVersionThread(url, self)
        self._update_thread.done.connect(self._on_update_checked)
        self._update_thread.finished.connect(self._on_update_thread_finished)
        self._update_thread.start()

    def _on_update_checked(self, manifest) -> None:
        if not isinstance(manifest, dict):
            return
        new_id = str(manifest.get("id", ""))
        if not new_id or new_id == self._version.id:
            return
        if new_id in self._notified_ids:
            return
        self._notified_ids.add(new_id)
        label = str(manifest.get("label") or new_id)
        ret = QMessageBox.question(
            self, "发现新版本",
            f"发现新版本 {label}，当前版本 {self._version.label}。\n是否打开更新位置？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if ret == QMessageBox.StandardButton.Yes:
            update_service.open_update_location(update_service.get_update_url())

    def _on_update_thread_finished(self) -> None:
        if self._update_thread is not None:
            self._update_thread.deleteLater()
            self._update_thread = None

    def changeEvent(self, event) -> None:
        if event.type() == QEvent.Type.WindowActivate:
            QTimer.singleShot(0, self._check_for_update)
        super().changeEvent(event)

    def closeEvent(self, event) -> None:
        if self._running and self._thread is not None:
            ret = QMessageBox.question(
                self, "正在生成", "正在生成图片，确定要退出吗？\n已生成的图片会保留。",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ret != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            if self._cancel_event is not None:
                self._cancel_event.set()
            self._thread.quit()
            if not self._thread.wait(15000):
                self._thread.terminate()
                self._thread.wait(1000)
        if self._update_thread is not None and self._update_thread.isRunning():
            self._update_thread.wait(5500)
        self._params.save_settings(self._settings)
        event.accept()
