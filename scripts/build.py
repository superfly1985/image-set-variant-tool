# -*- coding: utf-8 -*-
"""一键构建：门禁 -> PyInstaller(onedir) -> 组装发布目录 -> 打 zip。

用法：
    python scripts/build.py
产物：
    发布/version.json、发布/history.json
    发布/PhotoSetVariant工具v{semver}（{v}）/
    发布/PhotoSetVariant工具v{semver}（{v}）.zip
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import version_gate  # noqa: E402

APP_NAME = "PhotoSetVariant"


def _fail(message: str) -> int:
    print(f"构建失败：{message}")
    return 1


def _clean_dir(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)


# 实际用到的 PySide6 运行库白名单（QtCore/QtGui/QtWidgets + 平台/样式/图片插件 + 中文翻译）
_PYSIDE_KEEP_FILES = {
    "Qt6Core.dll", "Qt6Gui.dll", "Qt6Widgets.dll",
    "QtCore.pyd", "QtGui.pyd", "QtWidgets.pyd",
    "pyside6.abi3.dll",
    "MSVCP140.dll", "MSVCP140_1.dll", "MSVCP140_2.dll",
}
_PYSIDE_KEEP_PLUGINS = {
    "platforms/qwindows.dll",
    "styles/qmodernwindowsstyle.dll",
    "imageformats/qjpeg.dll",
    "imageformats/qwebp.dll",
    "imageformats/qico.dll",
}
_PYSIDE_KEEP_TRANSLATIONS = {"qtbase_zh_CN.qm", "qt_zh_CN.qm"}
# 未使用的第三方包/重复运行库
_PRUNE_UNUSED = (
    "cv2", "numpy", "numpy.libs", "psutil",
    "pyreadline3-*.dist-info", "yaml", "win32", "pywin32_system32",
    "_wmi.pyd", "libcrypto-3-x64.dll", "libssl-3-x64.dll",
)
# Pillow 未用到的可选解码器（_webp 保留用于读取 webp 原图）
_PRUNE_PIL = ("_avif*.pyd", "_imagingtk*.pyd")


def _prune_built(built_dir: Path) -> None:
    """裁剪 PyInstaller 多收集的运行库/插件/翻译，只保留实际用到的文件。"""
    internal = built_dir / "_internal"
    if not internal.is_dir():
        return

    pyside = internal / "PySide6"
    if pyside.is_dir():
        for path in list(pyside.iterdir()):
            if path.is_file() and path.name not in _PYSIDE_KEEP_FILES:
                path.unlink()
        plugins = pyside / "plugins"
        if plugins.is_dir():
            for path in list(plugins.rglob("*")):
                if path.is_file():
                    rel = path.relative_to(plugins).as_posix()
                    if rel not in _PYSIDE_KEEP_PLUGINS:
                        path.unlink()
            for path in sorted(plugins.rglob("*"), reverse=True):
                if path.is_dir() and not any(path.iterdir()):
                    path.rmdir()
        trans = pyside / "translations"
        if trans.is_dir():
            for path in list(trans.iterdir()):
                if path.is_file() and path.name not in _PYSIDE_KEEP_TRANSLATIONS:
                    path.unlink()

    pil = internal / "PIL"
    if pil.is_dir():
        for pattern in _PRUNE_PIL:
            for path in pil.glob(pattern):
                path.unlink()

    for pattern in _PRUNE_UNUSED:
        for path in internal.glob(pattern):
            if path.is_dir():
                shutil.rmtree(path)
            elif path.exists():
                path.unlink()

    for path in sorted(internal.rglob("*"), reverse=True):
        if path.is_dir() and not any(path.iterdir()):
            path.rmdir()


def _build_zip(release_folder: Path, zip_path: Path) -> None:
    if zip_path.exists():
        zip_path.unlink()
    root_name = release_folder.name
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(release_folder.rglob("*")):
            if path.is_dir():
                continue
            arcname = f"{root_name}/{path.relative_to(release_folder).as_posix()}"
            zf.write(path, arcname)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    print("== 1/4 版本门禁 ==")
    try:
        manifest = version_gate.run_gate(ROOT)
    except version_gate.GateError as exc:
        return _fail(str(exc))
    print(f"版本检查通过：{manifest['label']}（提交计数 {manifest['_count']}，gap {manifest['_gap']}）")

    print("== 2/4 检查 PyInstaller ==")
    probe = subprocess.run([sys.executable, "-m", "PyInstaller", "--version"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    if probe.returncode != 0:
        return _fail("缺少 PyInstaller，请先执行：pip install pyinstaller")
    print(f"PyInstaller {probe.stdout.strip()}")

    print("== 3/4 PyInstaller 打包 ==")
    build_dir = ROOT / "build"
    pyi_root = build_dir / "pyinstaller"
    work_dir = pyi_root / "work"
    dist_dir = pyi_root / "dist"
    _clean_dir(pyi_root)
    pyi_root.mkdir(parents=True, exist_ok=True)

    add_data_sep = ";" if sys.platform == "win32" else ":"
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--windowed",
        "--name", APP_NAME,
        "--icon", str(ROOT / "assets" / "app.ico"),
        "--distpath", str(dist_dir),
        "--workpath", str(work_dir),
        "--specpath", str(pyi_root),
        "--paths", str(ROOT / "src"),
        "--add-data", f"{build_dir / 'version.json'}{add_data_sep}.",
        "--add-data", f"{build_dir / 'history-recent.json'}{add_data_sep}.",
        "--add-data", f"{ROOT / 'assets' / 'app.ico'}{add_data_sep}assets",
    ]
    # Qt 标准按钮等内置文案的中文翻译（是/否/确定/取消）
    try:
        from PySide6.QtCore import QLibraryInfo
        trans_dir = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
        for name in ("qtbase_zh_CN.qm", "qt_zh_CN.qm"):
            qm = trans_dir / name
            if qm.exists():
                cmd += ["--add-data", f"{qm}{add_data_sep}PySide6/translations"]
    except Exception:  # noqa: BLE001 - 缺翻译时仍可打包，仅按钮为英文
        pass
    cmd.append(str(ROOT / "src" / "main.py"))
    result = subprocess.run(cmd, cwd=str(ROOT))
    if result.returncode != 0:
        return _fail(f"PyInstaller 打包失败（退出码 {result.returncode}）")

    built_dir = dist_dir / APP_NAME
    built_exe = built_dir / f"{APP_NAME}.exe"
    if not built_exe.exists():
        return _fail(f"未找到打包产物：{built_exe}")
    _prune_built(built_dir)

    print("== 4/4 组装发布目录并打 zip ==")
    semver = manifest["id"].split("+")[0]
    v = manifest["v"]
    release_root = ROOT / "发布"
    release_root.mkdir(parents=True, exist_ok=True)
    release_name = f"{APP_NAME}工具v{semver}（{v}）"
    release_folder = release_root / release_name
    zip_path = release_root / f"{release_name}.zip"

    _clean_dir(release_folder)
    release_folder.mkdir(parents=True)

    for item in built_dir.iterdir():
        dst = release_folder / item.name
        if item.is_dir():
            shutil.copytree(item, dst)
        else:
            shutil.copy2(item, dst)

    shutil.copy2(ROOT / "config.sample.json", release_folder / "config.sample.json")
    shutil.copy2(ROOT / "config.sample.json", release_folder / "config.json")
    shutil.copy2(release_root / "version.json", release_folder / "version.json")
    shutil.copy2(release_root / "history.json", release_folder / "history.json")
    shutil.copy2(ROOT / "docs" / "使用说明.txt", release_folder / "使用说明.txt")

    _build_zip(release_folder, zip_path)

    size_mb = zip_path.stat().st_size / (1024 * 1024)
    print("")
    print(f"构建成功：{manifest['label']}")
    print(f"发布目录：{release_folder}")
    print(f"发布压缩包：{zip_path}（{size_mb:.1f} MB）")
    print(f"版本产物：{release_root / 'version.json'}、{release_root / 'history.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
