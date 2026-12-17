# -*- coding: utf-8 -*-
"""透视重采样与拍摄差异后期处理。"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Dict

import cv2
import numpy as np
from PIL import Image, ImageOps

from core import geometry

_LUMA = np.array([0.299, 0.587, 0.114], dtype=np.float32)


@lru_cache(maxsize=4)
def _vignette_radial(height: int, width: int) -> np.ndarray:
    """归一化径向距离平方/2，按尺寸缓存（每张图复用同一份只读数组）。"""
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    r2 = ((xx - width / 2.0) / (width / 2.0)) ** 2 + ((yy - height / 2.0) / (height / 2.0)) ** 2
    return (r2 / 2.0).astype(np.float32)


def load_image_bgr(path: Path | str) -> np.ndarray:
    """读取图片为 BGR ndarray，自动处理 EXIF 方向。"""
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        rgb = np.array(im.convert("RGB"))
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def render_bgr(src_bgr: np.ndarray, group: Dict[str, float], image_params: Dict[str, float],
               seed: int) -> Image.Image:
    """对一张原图按同组参数 + 逐张参数渲染，返回 RGB PIL 图像（与原图同尺寸）。"""
    height, width = src_bgr.shape[:2]

    rot = geometry.rotation_matrix(image_params["yaw"], image_params["pitch"], image_params["roll"])
    f = geometry.focal_px(width)
    zoom = geometry.solve_zoom(width, height, f, rot, image_params["panx"], image_params["pany"])
    zoom *= image_params["extra_zoom"]
    m = geometry.dst_to_src_matrix(width, height, f, zoom, rot, image_params["panx"], image_params["pany"])

    warped = cv2.warpPerspective(
        src_bgr, m, (width, height),
        flags=cv2.INTER_LANCZOS4 | cv2.WARP_INVERSE_MAP,
        borderMode=cv2.BORDER_REPLICATE,
    )
    img = cv2.cvtColor(warped, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0

    # 曝光、白平衡、伽马、对比度、饱和度（同组共享）
    exposure = np.float32(group["exposure"])
    img *= np.array([exposure * group["temp_r"], exposure * group["tint_g"],
                     exposure * group["temp_b"]], dtype=np.float32)
    np.clip(img, 0.0, 1.0, out=img)

    gamma = float(group["gamma"])
    if abs(gamma - 1.0) > 1e-6:
        np.power(img, gamma, out=img)
    contrast = float(group["contrast"])
    if abs(contrast - 1.0) > 1e-6:
        img -= 0.45
        img *= contrast
        img += 0.45
    luma = (img @ _LUMA)[..., None]
    sat = float(group["saturation"])
    if abs(sat - 1.0) > 1e-6:
        img -= luma
        img *= sat
        img += luma
    np.clip(img, 0.0, 1.0, out=img)

    # 暗角（每张独立）
    radial = _vignette_radial(height, width)
    img *= (1.0 - np.float32(image_params["vignette"]) * radial)[..., None]

    # 轻微失焦
    if image_params["blur"] > 0:
        img = cv2.GaussianBlur(img, (0, 0), image_params["blur"])

    # 噪点
    noise_rng = np.random.default_rng(seed)
    noise = noise_rng.standard_normal(size=img.shape, dtype=np.float32)
    noise *= np.float32(image_params["noise"] / 255.0)
    img += noise
    np.clip(img, 0.0, 1.0, out=img)

    return Image.fromarray((img * 255.0 + 0.5).astype(np.uint8))


def save_jpeg(pil_img: Image.Image, path: Path | str, quality: int) -> None:
    pil_img.save(path, "JPEG", quality=int(quality))
