# -*- coding: utf-8 -*-
"""套/组调度：同组共享明暗参数，逐张生成并输出。"""
from __future__ import annotations

import os
import random
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Set

from core import image_ops, naming, params

MODE_SET = "set"        # 成套输出：一套一个文件夹
MODE_IMAGE = "image"    # 按图输出：一张原图一个文件夹

MAX_WORKERS = 4
LARGE_IMAGE_PIXELS = 12_000_000

ProgressCallback = Callable[[int, int, str], None]


@dataclass
class GenerateResult:
    total_planned: int
    success: int
    failures: List[str] = field(default_factory=list)
    output_dirs: List[Path] = field(default_factory=list)
    cancelled: bool = False


def _render_job(src_bgr, group_params: Dict[str, float], image_params: Dict[str, float],
                seed: int, out_path: Path) -> None:
    pil_img = image_ops.render_bgr(src_bgr, group_params, image_params, seed)
    image_ops.save_jpeg(pil_img, out_path, int(image_params["jpg_quality"]))


def generate_set(image_paths: Sequence[Path | str], out_root: Path | str, count: int,
                 max_angle: float, exposure_amp: float, wb_amp: float, mode: str,
                 seed: Optional[int] = None, progress_cb: Optional[ProgressCallback] = None,
                 cancel_event: Optional[threading.Event] = None) -> GenerateResult:
    """生成一套原图的全部变体。

    - 第 k 组：先抽一组共享的曝光/色温/饱和度等参数，各原图共用；
    - 每张原图：再抽各自独立的几何、取景、噪点、JPEG 质量参数；
    - 同组内各原图并行渲染（线程池），组与组之间按顺序进行。
    """
    if mode not in (MODE_SET, MODE_IMAGE):
        raise ValueError(f"未知输出模式：{mode}")
    if count < 1:
        raise ValueError("生成张数必须大于等于 1")

    out_root_path = Path(out_root)
    out_root_path.mkdir(parents=True, exist_ok=True)

    if seed is None:
        seed = random.randrange(0, 2 ** 31 - 1)
    rng = random.Random(seed)
    width = naming.digits_for_count(count)

    sources = []      # (path, stem, bgr)
    failures: List[str] = []
    for p in image_paths:
        pp = Path(p)
        try:
            bgr = image_ops.load_image_bgr(pp)
        except Exception as exc:  # noqa: BLE001 - 单张读取失败不影响其它图片
            failures.append(f"{pp.name}：无法读取图片（{exc}）")
            continue
        sources.append((pp, pp.stem, bgr))
    if not sources:
        raise ValueError("没有可用的图片")

    output_dirs: List[Path] = []
    image_folders: List[Path] = []
    group_folders: Dict[int, Path] = {}
    reserved: Set[Path] = set()

    if mode == MODE_IMAGE:
        for _path, stem, _bgr in sources:
            folder = naming.resolve_unique_dir(out_root_path, naming.image_folder_name(stem), reserved=reserved)
            folder.mkdir(parents=True, exist_ok=False)
            image_folders.append(folder)
            output_dirs.append(folder)
    else:
        for k in range(1, count + 1):
            base = naming.group_folder_name(sources[0][1], k, count)
            group_folders[k] = naming.resolve_unique_dir(out_root_path, base, reserved=reserved)

    max_pixels = max(bgr.shape[0] * bgr.shape[1] for _p, _s, bgr in sources)
    workers = min(len(sources), os.cpu_count() or 1, MAX_WORKERS)
    if max_pixels > LARGE_IMAGE_PIXELS:
        workers = min(workers, 2)

    total_planned = len(sources) * count
    done = 0
    cancelled = False

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for k in range(1, count + 1):
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                break
            group_params = params.draw_group_photometric(rng, exposure_amp, wb_amp)

            folder: Optional[Path] = None
            if mode == MODE_SET:
                folder = group_folders[k]
                folder.mkdir(parents=True, exist_ok=True)
                output_dirs.append(folder)

            jobs = []
            for j, (src_path, stem, bgr) in enumerate(sources):
                image_params = params.draw_image_variation(rng, max_angle)
                img_seed = rng.randrange(0, 2 ** 32)
                if mode == MODE_SET:
                    base_file = f"{stem}_{k:0{width}d}"
                    out_path = naming.resolve_unique_file(folder, base_file, ".jpg", reserved=reserved)
                else:
                    out_path = image_folders[j] / f"{stem}_{k:0{width}d}.jpg"
                future = pool.submit(_render_job, bgr, group_params, image_params, img_seed, out_path)
                jobs.append((future, src_path))

            for future, src_path in jobs:
                try:
                    future.result()
                    done += 1
                except Exception as exc:  # noqa: BLE001 - 单张失败继续生成其余
                    failures.append(f"{src_path.name} 第 {k} 套：{exc}")
                if progress_cb is not None:
                    progress_cb(done, total_planned, f"第 {k}/{count} 套 · {src_path.name}")

            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                break

    return GenerateResult(total_planned=total_planned, success=done, failures=failures,
                          output_dirs=output_dirs, cancelled=cancelled)
