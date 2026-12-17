# -*- coding: utf-8 -*-
import random

import numpy as np

from core import geometry, params


def test_rotation_matrix_is_orthogonal():
    rot = geometry.rotation_matrix(3.0, -2.0, 1.5)
    assert np.allclose(rot @ rot.T, np.eye(3), atol=1e-9)
    assert abs(np.linalg.det(rot) - 1.0) < 1e-9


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
