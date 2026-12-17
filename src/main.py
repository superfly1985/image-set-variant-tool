# -*- coding: utf-8 -*-
"""程序入口：PhotoSetVariant。"""
from __future__ import annotations

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ui.main_window import MainWindow  # noqa: E402


def _icon_path() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and meipass:
        return Path(meipass) / "assets" / "app.ico"
    return SRC_DIR.parent / "assets" / "app.ico"


def _install_translators(app: QApplication) -> list:
    """加载 Qt 自带的中文翻译（标准按钮的“是/否/确定/取消”等）。"""
    folders = []
    meipass = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and meipass:
        folders.append(Path(meipass) / "PySide6" / "translations")
    folders.append(Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)))

    locale = QLocale(QLocale.Language.Chinese, QLocale.Country.China)
    translators = []
    for name in ("qtbase", "qt"):
        translator = QTranslator(app)
        for folder in folders:
            if translator.load(locale, name, "_", str(folder)):
                app.installTranslator(translator)
                translators.append(translator)
                break
    return translators


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("PhotoSetVariant")
    app.setOrganizationName("AwesomeProject")
    app._translators = _install_translators(app)  # 持有引用，防止被回收
    icon = _icon_path()
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
