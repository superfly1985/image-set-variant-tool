# -*- coding: utf-8 -*-
"""界面冒烟测试：用 offscreen 平台创建主窗口、跑通两种输出模式的生成。"""
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QSettings
from PySide6.QtWidgets import QApplication

from ui.history_dialog import HistoryDialog
from ui.main_window import MainWindow


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def _wait_until(app, predicate, timeout=30.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_main_window_generates_both_modes(qapp, tmp_path, make_named_images):
    srcs = make_named_images(["A.jpg", "B.jpg"], size=(160, 120))
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    win = MainWindow(settings=settings)

    assert win.windowTitle() == "图片成套变体生成工具"
    assert win._version_btn.text().startswith("v")
    assert win._open_btn.isEnabled() is False

    win._add_set([str(p) for p in srcs])
    assert win._set_list.count_sets() == 1
    assert win._set_list.total_images() == 2

    win._params._count.setValue(2)
    win._params._radio_set.setChecked(True)
    win._params._out_edit.setText(str(tmp_path / "out_set"))
    win._on_start()
    assert _wait_until(qapp, lambda: not win._running, 30)
    assert sorted(p.name for p in (tmp_path / "out_set").iterdir()) == ["A_01", "A_02"]
    names = sorted(p.name for p in (tmp_path / "out_set" / "A_01").iterdir())
    assert names == ["A_01.jpg", "B_01.jpg"]
    assert win._progress.value() == win._progress.maximum()
    assert win._open_btn.isEnabled() is True

    win._params._radio_image.setChecked(True)
    win._params._out_edit.setText(str(tmp_path / "out_image"))
    win._on_start()
    assert _wait_until(qapp, lambda: not win._running, 30)
    out2 = tmp_path / "out_image"
    assert sorted(p.name for p in out2.iterdir()) == ["A_按图", "B_按图"]
    assert len(list((out2 / "A_按图").iterdir())) == 2
    assert len(list((out2 / "B_按图").iterdir())) == 2

    # 移除一套、清空
    win._set_list.remove_set(0)
    assert win._set_list.count_sets() == 0

    dialog = HistoryDialog(win._version, "", win)
    assert "更新履历" in dialog.windowTitle()
    dialog.close()
    win.close()


def test_window_activate_triggers_update_check(qapp, tmp_path):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    win = MainWindow(settings=settings)
    calls = []
    win._check_for_update = lambda: calls.append(1)
    QApplication.sendEvent(win, QEvent(QEvent.Type.WindowActivate))
    qapp.processEvents()
    assert len(calls) == 1
    win.close()
