# -*- coding: utf-8 -*-
"""相机旋转透视矩阵与缩放求解。"""
from __future__ import annotations

import math
import numpy as np


def focal_px(width: int) -> float:
    """按图像宽度估算焦距（像素）：1280 宽对应 1000 px。"""
    return 1000.0 * (width / 1280.0)


def rotation_matrix(yaw: float, pitch: float, roll: float) -> np.ndarray:
    """相机旋转 Rz(roll) @ Ry(yaw) @ Rx(pitch)，角度为度；图像坐标 x 右、y 下、z 前。"""
    y, p, r = map(math.radians, (yaw, pitch, roll))
    ry = np.array([[math.cos(y), 0.0, math.sin(y)],
                   [0.0, 1.0, 0.0],
                   [-math.sin(y), 0.0, math.cos(y)]], dtype=np.float64)
    rx = np.array([[1.0, 0.0, 0.0],
                   [0.0, math.cos(p), -math.sin(p)],
                   [0.0, math.sin(p), math.cos(p)]], dtype=np.float64)
    rz = np.array([[math.cos(r), -math.sin(r), 0.0],
                   [math.sin(r), math.cos(r), 0.0],
                   [0.0, 0.0, 1.0]], dtype=np.float64)
    return rz @ ry @ rx


def dst_to_src_matrix(width: int, height: int, f: float, zoom: float, rot: np.ndarray,
                      panx: float, pany: float) -> np.ndarray:
    """输出像素 -> 原图像素的单应矩阵（含中心缩放、平移与相机旋转逆变换）。"""
    cx, cy = width / 2.0, height / 2.0
    k = np.array([[f, 0.0, cx], [0.0, f, cy], [0.0, 0.0, 1.0]], dtype=np.float64)
    k_inv = np.linalg.inv(k)
    s = np.array([[1.0 / zoom, 0.0, cx * (1.0 - 1.0 / zoom)],
                  [0.0, 1.0 / zoom, cy * (1.0 - 1.0 / zoom)],
                  [0.0, 0.0, 1.0]], dtype=np.float64)
    t = np.array([[1.0, 0.0, -panx * width], [0.0, 1.0, -pany * height], [0.0, 0.0, 1.0]],
                 dtype=np.float64)
    return k @ rot.T @ k_inv @ t @ s


def boundary_points(width: int, height: int, step: int = 16) -> np.ndarray:
    xs = np.arange(0, width + 1, step)
    ys = np.arange(0, height + 1, step)
    pts = []
    for x in xs:
        pts.append((float(x), 0.0))
        pts.append((float(x), float(height)))
    for y in ys:
        pts.append((0.0, float(y)))
        pts.append((float(width), float(y)))
    return np.array(pts, dtype=np.float64)


def covered(matrix: np.ndarray, width: int, height: int, pts: np.ndarray, margin: float = 1.5) -> bool:
    """判断输出边界是否全部映射在原图范围内。"""
    p = np.concatenate([pts, np.ones((len(pts), 1))], axis=1) @ matrix.T
    x = p[:, 0] / p[:, 2]
    y = p[:, 1] / p[:, 2]
    return bool((x >= margin).all() and (x <= width - 1 - margin).all()
                and (y >= margin).all() and (y <= height - 1 - margin).all())


def solve_zoom(width: int, height: int, f: float, rot: np.ndarray,
               panx: float, pany: float, pts: np.ndarray | None = None) -> float:
    """二分求最小缩放，使输出四边全部来自原图范围（无黑边）。"""
    if pts is None:
        pts = boundary_points(width, height)
    lo, hi = 0.8, 3.0
    for _ in range(40):
        mid = (lo + hi) / 2.0
        m = dst_to_src_matrix(width, height, f, mid, rot, panx, pany)
        if covered(m, width, height, pts):
            hi = mid
        else:
            lo = mid
    return hi
