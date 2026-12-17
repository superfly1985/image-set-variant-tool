# -*- coding: utf-8 -*-
"""透视重采样与拍摄差异后期处理（纯 Pillow，不依赖 numpy / OpenCV）。"""
from __future__ import annotations

import math
import random
from functools import lru_cache
from pathlib import Path
from typing import Dict, Sequence

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps

from core import geometry


@lru_cache(maxsize=4)
def _vignette_radial(width: int, height: int) -> Image.Image:
    """归一化径向距离平方/2 的 8 位蒙版，按尺寸缓存（0 = 中心，255 = 四角）。"""
    rg = Image.radial_gradient("L").resize((width, height), Image.Resampling.BILINEAR)
    lut = tuple(int(round((g / 255.0) ** 2 * 255.0)) for g in range(256))
    return rg.point(lut)


@lru_cache(maxsize=32)
def _noise_lut(sigma: float) -> Sequence[int]:
    """均匀噪声 LUT：把 0..255 均匀字节映射为均值 128、标准差约 sigma 的分布。"""
    amp = sigma * math.sqrt(3.0)
    lut = []
    for u in range(256):
        v = 128.0 + ((u / 255.0) * 2.0 - 1.0) * amp
        lut.append(max(0, min(255, int(round(v)))))
    return tuple(lut)


def _tone_lut(group: Dict[str, float]) -> list:
    """把曝光、白平衡、伽马、对比度合并成每通道 256 项的查找表（同组共享）。"""
    exposure = group["exposure"]
    gains = (exposure * group["temp_r"], exposure * group["tint_g"], exposure * group["temp_b"])
    gamma = float(group["gamma"])
    contrast = float(group["contrast"])
    do_gamma = abs(gamma - 1.0) > 1e-6
    do_contrast = abs(contrast - 1.0) > 1e-6
    lut = []
    for gain in gains:
        for v in range(256):
            x = (v / 255.0) * gain
            if x > 1.0:
                x = 1.0
            if do_gamma:
                x = x ** gamma
            if do_contrast:
                x = (x - 0.45) * contrast + 0.45
            if x < 0.0:
                x = 0.0
            elif x > 1.0:
                x = 1.0
            lut.append(int(round(x * 255.0)))
    return lut


def load_image_rgb(path: Path | str) -> Image.Image:
    """读取图片为 RGB PIL 图像，自动处理 EXIF 方向。"""
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        return im.convert("RGB")


def render_rgb(src_img: Image.Image, group: Dict[str, float], image_params: Dict[str, float],
               seed: int) -> Image.Image:
    """对一张原图按同组参数 + 逐张参数渲染，返回 RGB PIL 图像（与原图同尺寸）。"""
    width, height = src_img.size

    rot = geometry.rotation_matrix(image_params["yaw"], image_params["pitch"], image_params["roll"])
    f = geometry.focal_px(width)
    zoom = geometry.solve_zoom(width, height, f, rot, image_params["panx"], image_params["pany"])
    zoom *= image_params["extra_zoom"]
    m = geometry.dst_to_src_matrix(width, height, f, zoom, rot, image_params["panx"], image_params["pany"])
    m22 = m[2][2]
    coeffs = [m[0][0] / m22, m[0][1] / m22, m[0][2] / m22,
              m[1][0] / m22, m[1][1] / m22, m[1][2] / m22,
              m[2][0] / m22, m[2][1] / m22]
    img = src_img.transform((width, height), Image.Transform.PERSPECTIVE, coeffs,
                            Image.Resampling.BICUBIC)

    # 曝光、白平衡、伽马、对比度（同组共享）
    img = img.point(_tone_lut(group))

    # 饱和度（同组共享）
    sat = float(group["saturation"])
    if abs(sat - 1.0) > 1e-6:
        img = ImageEnhance.Color(img).enhance(sat)

    # 暗角（每张独立）
    vig = float(image_params["vignette"])
    if vig > 0.0:
        v_lut = tuple(max(0, min(255, int(round(255.0 - vig * r)))) for r in range(256))
        mask = _vignette_radial(width, height).point(v_lut).convert("RGB")
        img = ImageChops.multiply(img, mask)

    # 轻微失焦
    blur = float(image_params["blur"])
    if blur > 0.0:
        img = img.filter(ImageFilter.BoxBlur(blur))

    # 噪点（每张独立）：均匀分布匹配高斯标准差，速度远快于逐像素高斯采样
    sigma = float(image_params["noise"])
    if sigma > 0.0:
        raw = random.Random(seed).randbytes(width * height)
        noise = Image.frombytes("L", (width, height), raw).point(_noise_lut(sigma)).convert("RGB")
        img = ImageChops.add(img, noise, 1.0, -128)

    return img


def save_jpeg(pil_img: Image.Image, path: Path | str, quality: int) -> None:
    pil_img.save(path, "JPEG", quality=int(quality))
