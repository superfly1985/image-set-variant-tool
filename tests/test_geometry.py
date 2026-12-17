# -*- coding: utf-8 -*-
import random

from core import geometry, params


def _det3(m):
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def test_rotation_matrix_is_orthogonal():
    rot = geometry.rotation_matrix(3.0, -2.0, 1.5)
    prod = geometry.mat_mul(rot, geometry.mat_transpose(rot))
    for i in range(3):
        for j in range(3):
            expected = 1.0 if i == j else 0.0
            assert abs(prod[i][j] - expected) < 1e-9, (i, j, prod[i][j])
    assert abs(_det3(rot) - 1.0) < 1e-9


def test_zoom_covers_all_random_parameters():
    width, height = 1280, 1707
    f = geometry.focal_px(width)
    pts = geometry.boundary_points(width, height)
    rng = random.Random(42)
    for _ in range(200):
        image_params = params.draw_image_variation(rng, params.DEFAULT_MAX_ANGLE)
        rot = geometry.rotation_matrix(image_params["yaw"], image_params["pitch"], image_params["roll"])
        zoom = geometry.solve_zoom(width, height, f, rot, image_params["panx"], image_params["pany"], pts)
        matrix = geometry.dst_to_src_matrix(width, height, f, zoom, rot,
                                            image_params["panx"], image_params["pany"])
        assert geometry.covered(matrix, width, height, pts, margin=1.0)
        assert zoom <= 1.35


def test_focal_scales_with_width():
    assert geometry.focal_px(1280) == 1000.0
    assert geometry.focal_px(640) == 500.0
