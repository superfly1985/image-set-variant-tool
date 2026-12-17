# 图片成套变体生成工具（PhotoSetVariant）

把一个件的若干张不同位置原图（一套，典型 4 张）批量生成多套"看起来不是同一张、但物体与文字完全不变"的照片。
纯本地离线运行，Windows 10 22H2 可用，免安装绿色包。

## 功能

- 按套工作：一次拖入或选择的一组图片 = 一套，可连续添加多套排队生成。
- 参数：生成张数、角度上限、明暗幅度、色温幅度四个滑块，均有默认值。
- 两种输出模式（界面单选）：
  - 成套输出（默认）：一套一个文件夹，`A_01/` 内放 `A_01.jpg B_01.jpg …`
  - 按图输出：一张原图一个文件夹，`A_按图/A_01.jpg … A_10.jpg`
- 保真：只做几何透视变换和拍摄参数变化，不用 AI 重绘；物体与文字保持一致。
- 同组亮暗同步：第 k 组跨各原图共用同一套曝光/色温/饱和度参数；角度与取景各自独立。
- 不覆盖已有文件：重名文件夹/文件自动追加 ` (2)`、` (3)`。
- 版本号固定显示在右上角，点击打开更新履历弹窗；支持启动/回前台检查新版本（`config.json` 的 `UpdateUrl`，默认空 = 不联网）。
- 设置保存在 `%APPDATA%\AwesomeProject\PhotoSetVariant.ini`，不写注册表。

## 开发

```bash
# 运行（源码方式；先过一次门禁生成 build/version.json 才会有正确版本号）
python scripts/version_gate.py
python src/main.py

# 单元测试（含界面 offscreen 冒烟）
python -m pytest -q

# 一键构建：门禁 -> PyInstaller -> 组装发布目录 -> zip
python scripts/build.py
```

依赖：Python 3.12、PySide6、Pillow、numpy、opencv-python、PyInstaller、pytest。

## 构建与发布

- 门禁脚本：`scripts/version_gate.py`；构建入口：`scripts/build.py`。
- 构建产物：
  - `发布/version.json`、`发布/history.json`
  - `发布/PhotoSetVariant工具v{semver}（{v}）/`
  - `发布/PhotoSetVariant工具v{semver}（{v}）.zip`

## 版本号与更新履历

- 构建号 = `git rev-list --count HEAD`，展示为 `v1.0.0（1）`。
- 履历唯一真源是仓库根 `changelog.json`。
- 构建门禁校验最新履历 `v` 与提交计数：`gap` 为 0/1 放行；`<0` 报「履历落后」、`≥2` 报「v 超前」，直接构建失败。
- 发布批次的最后一笔提交必须带履历条目，`v` = 提交前「当前计数+1」；新功能进 MINOR，纯修复进 PATCH。
- 守卫验收：删最新履历条目跑构建必须报红，改超前必须报红，恢复后通过。

## 文档

- [需求规格](docs/需求规格.md)
- [技术方案](docs/技术方案.md)
- [版本号与更新履历门禁](docs/版本号与更新履历门禁.md)
- [发布与命名规范](docs/发布与命名规范.md)
- [使用说明](docs/使用说明.txt)
