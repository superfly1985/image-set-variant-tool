# -*- coding: utf-8 -*-
"""后台线程：批量生成、拉取版本清单、拉取完整履历。"""
from __future__ import annotations

import threading
from typing import List, Sequence

from PySide6.QtCore import QObject, QThread, Signal

from core import generator, update_service
from core.generator import GenerateResult


class RenderWorker(QObject):
    progress = Signal(int, int, str)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, sets: Sequence[Sequence[str]], out_root: str, count: int, max_angle: float,
                 exposure_amp: float, wb_amp: float, mode: str,
                 cancel_event: threading.Event, parent=None):
        super().__init__(parent)
        self._sets = [list(s) for s in sets]
        self._out_root = out_root
        self._count = count
        self._max_angle = max_angle
        self._exposure_amp = exposure_amp
        self._wb_amp = wb_amp
        self._mode = mode
        self._cancel_event = cancel_event

    def run(self) -> None:
        try:
            grand_total = sum(len(s) for s in self._sets) * self._count
            overall_done = 0
            total_planned = 0
            failures: List[str] = []
            output_dirs = []
            cancelled = False

            for idx, paths in enumerate(self._sets):
                if self._cancel_event.is_set():
                    cancelled = True
                    break
                offset = overall_done

                def on_progress(done: int, _total: int, text: str, idx: int = idx, offset: int = offset) -> None:
                    self.progress.emit(offset + done, grand_total,
                                       f"正在生成 第 {idx + 1}/{len(self._sets)} 套 · {text}")

                result = generator.generate_set(
                    paths, self._out_root, self._count, self._max_angle,
                    self._exposure_amp, self._wb_amp, self._mode,
                    progress_cb=on_progress, cancel_event=self._cancel_event,
                )
                overall_done += result.success
                total_planned += result.total_planned
                failures.extend(result.failures)
                output_dirs.extend(result.output_dirs)
                if result.cancelled:
                    cancelled = True
                    break

            self.finished.emit(GenerateResult(
                total_planned=total_planned, success=overall_done,
                failures=failures, output_dirs=output_dirs, cancelled=cancelled,
            ))
        except Exception as exc:  # noqa: BLE001 - 交给界面提示
            self.failed.emit(str(exc))


class FetchVersionThread(QThread):
    done = Signal(object)

    def __init__(self, update_url: str, parent=None):
        super().__init__(parent)
        self._update_url = update_url

    def run(self) -> None:
        try:
            manifest = update_service.fetch_version(self._update_url)
        except Exception:  # noqa: BLE001
            manifest = None
        self.done.emit(manifest)


class FetchHistoryThread(QThread):
    done = Signal(object)

    def __init__(self, update_url: str, parent=None):
        super().__init__(parent)
        self._update_url = update_url

    def run(self) -> None:
        try:
            entries = update_service.fetch_history(self._update_url)
        except Exception:  # noqa: BLE001
            entries = None
        self.done.emit(entries)
