# -*- coding: utf-8 -*-
"""生成参数的默认值、滑块范围与随机抽样。"""
from __future__ import annotations

import random
from typing import Dict

# 界面默认值
DEFAULT_COUNT = 10
DEFAULT_MAX_ANGLE = 3.5          # 度
DEFAULT_EXPOSURE_AMP = 0.06      # 曝光 ±6%
DEFAULT_WB_AMP = 0.03            # 色温 ±3%

# 滑块范围
COUNT_MIN, COUNT_MAX = 1, 999
ANGLE_MAX_TENTHS = 60            # 0.0 - 6.0 度
EXPOSURE_MAX_PERCENT = 15        # 0 - 15 %
WB_MAX_PERCENT = 10              # 0 - 10 %

# 几何比例
PITCH_FACTOR = 0.8
ROLL_FACTOR = 0.65
PAN_RANGE = 0.012
EXTRA_ZOOM_RANGE = (1.00, 1.03)

# 同组共享的拍摄参数范围
GAMMA_RANGE = (0.97, 1.03)
CONTRAST_RANGE = (0.97, 1.03)
SATURATION_RANGE = (0.92, 1.06)

# 每张独立的拍摄参数范围
VIGNETTE_RANGE = (0.04, 0.13)
BLUR_RANGE = (0.0, 0.3)          # 高斯模糊 sigma, px
NOISE_RANGE = (1.2, 3.0)         # 噪点 sigma, 0-255 刻度
JPEG_QUALITY_RANGE = (84, 94)


def draw_group_photometric(rng: random.Random, exposure_amp: float, wb_amp: float) -> Dict[str, float]:
    """同组共享的明暗/色彩参数（第 k 组跨各原图一致）。"""
    return {
        "exposure": 1.0 + rng.uniform(-exposure_amp, exposure_amp),
        "temp_r": 1.0 + rng.uniform(-wb_amp, wb_amp),
        "temp_b": 1.0 + rng.uniform(-wb_amp, wb_amp),
        "tint_g": 1.0 + rng.uniform(-wb_amp / 3.0, wb_amp / 3.0),
        "gamma": rng.uniform(*GAMMA_RANGE),
        "contrast": rng.uniform(*CONTRAST_RANGE),
        "saturation": rng.uniform(*SATURATION_RANGE),
    }


def draw_image_variation(rng: random.Random, max_angle: float) -> Dict[str, float]:
    """每张独立的几何/取景/逐张拍摄参数。"""
    return {
        "yaw": rng.uniform(-max_angle, max_angle),
        "pitch": rng.uniform(-max_angle * PITCH_FACTOR, max_angle * PITCH_FACTOR),
        "roll": rng.uniform(-max_angle * ROLL_FACTOR, max_angle * ROLL_FACTOR),
        "panx": rng.uniform(-PAN_RANGE, PAN_RANGE),
        "pany": rng.uniform(-PAN_RANGE, PAN_RANGE),
        "extra_zoom": rng.uniform(*EXTRA_ZOOM_RANGE),
        "vignette": rng.uniform(*VIGNETTE_RANGE),
        "blur": rng.uniform(*BLUR_RANGE),
        "noise": rng.uniform(*NOISE_RANGE),
        "jpg_quality": rng.randint(*JPEG_QUALITY_RANGE),
    }
