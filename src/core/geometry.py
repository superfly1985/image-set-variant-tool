# -*- coding: utf-8 -*-
"""相机旋转透视矩阵与缩放求解（纯 Python，3x3 矩阵用嵌套元组表示）。"""
from __future__ import annotations

import math
from typing import List, Sequence, Tuple

Matrix = Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]
Point = Tuple[float, float]


def mat_mul(a: Matrix, b: Matrix) -> Matrix:
    return tuple(
        tuple(a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j] for j in range(3))
        for i in range(3)
    )  # type: ignore[return-value]


def mat_transpose(a: Matrix) -> Matrix:
    return tuple(tuple(a[j][i] for j in range(3)) for i in range(3))  # type: ignore[return-value]


def focal_px(width: int) -> float:
    """按图像宽度估算焦距（像素）：1280 宽对应 1000 px。"""
    return 1000.0 * (width / 1280.0)


def rotation_matrix(yaw: float, pitch: float, roll: float) -> Matrix:
    """相机旋转 Rz(roll) @ Ry(yaw) @ Rx(pitch)，角度为度；图像坐标 x 右、y 下、z 前。"""
    y, p, r = map(math.radians, (yaw, pitch, roll))
    ry: Matrix = ((math.cos(y), 0.0, math.sin(y)),
                  (0.0, 1.0, 0.0),
                  (-math.sin(y), 0.0, math.cos(y)))
    rx: Matrix = ((1.0, 0.0, 0.0),
                  (0.0, math.cos(p), -math.sin(p)),
                  (0.0, math.sin(p), math.cos(p)))
    rz: Matrix = ((math.cos(r), -math.sin(r), 0.0),
                  (math.sin(r), math.cos(r), 0.0),
                  (0.0, 0.0, 1.0))
    return mat_mul(mat_mul(rz, ry), rx)


def dst_to_src_matrix(width: int, height: int, f: float, zoom: float, rot: Matrix,
                      panx: float, pany: float) -> Matrix:
    """输出像素 -> 原图像素的单应矩阵（含中心缩放、平移与相机旋转逆变换）。"""
    cx, cy = width / 2.0, height / 2.0
    k: Matrix = ((f, 0.0, cx), (0.0, f, cy), (0.0, 0.0, 1.0))
    k_inv: Matrix = ((1.0 / f, 0.0, -cx / f), (0.0, 1.0 / f, -cy / f), (0.0, 0.0, 1.0))
    s: Matrix = ((1.0 / zoom, 0.0, cx * (1.0 - 1.0 / zoom)),
                 (0.0, 1.0 / zoom, cy * (1.0 - 1.0 / zoom)),
                 (0.0, 0.0, 1.0))
    t: Matrix = ((1.0, 0.0, -panx * width), (0.0, 1.0, -pany * height), (0.0, 0.0, 1.0))
    return mat_mul(mat_mul(mat_mul(mat_mul(k, mat_transpose(rot)), k_inv), t), s)


def boundary_points(width: int, height: int, step: int = 16) -> List[Point]:
    pts: List[Point] = []
    for x in range(0, width + 1, step):
        pts.append((float(x), 0.0))
        pts.append((float(x), float(height)))
    for y in range(0, height + 1, step):
        pts.append((0.0, float(y)))
        pts.append((float(width), float(y)))
    return pts


def covered(matrix: Matrix, width: int, height: int, pts: Sequence[Point],
            margin: float = 1.5) -> bool:
    """判断输出边界是否全部映射在原图范围内。"""
    (m00, m01, m02), (m10, m11, m12), (m20, m21, m22) = matrix
    x_lo, x_hi = margin, width - 1.0 - margin
    y_lo, y_hi = margin, height - 1.0 - margin
    for x, y in pts:
        w = m20 * x + m21 * y + m22
        sx = (m00 * x + m01 * y + m02) / w
        if sx < x_lo or sx > x_hi:
            return False
        sy = (m10 * x + m11 * y + m12) / w
        if sy < y_lo or sy > y_hi:
            return False
    return True


def solve_zoom(width: int, height: int, f: float, rot: Matrix,
               panx: float, pany: float, pts: Sequence[Point] | None = None) -> float:
    """二分求最小缩放，使输出四边全部来自原图范围（无黑边）。"""
    if pts is None:
        pts = boundary_points(width, height)
    lo, hi = 0.8, 3.0
    for _ in range(32):
        mid = (lo + hi) / 2.0
        m = dst_to_src_matrix(width, height, f, mid, rot, panx, pany)
        if covered(m, width, height, pts):
            hi = mid
        else:
            lo = mid
    return hi
