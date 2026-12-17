# -*- coding: utf-8 -*-
import random

import numpy as np

from core import image_ops, params


def test_load_sample_image(sample_image_path):
    bgr = image_ops.load_image_bgr(sample_image_path)
    assert bgr.shape == (1707, 1280, 3)
    assert bgr.dtype == np.uint8


def test_render_preserves_size_and_is_deterministic(sample_image_path):
    bgr = image_ops.load_image_bgr(sample_image_path)
    rng = random.Random(1)
    group = params.draw_group_photometric(rng, 0.06, 0.03)
    image_params = params.draw_image_variation(rng, 3.5)

    im1 = image_ops.render_bgr(bgr, group, image_params, 123)
    im2 = image_ops.render_bgr(bgr, group, image_params, 123)
    assert im1.size == (1280, 1707)
    assert np.array_equal(np.array(im1), np.array(im2))

    im3 = image_ops.render_bgr(bgr, group, image_params, 124)
    assert not np.array_equal(np.array(im1), np.array(im3))


def test_exposure_brightens_image(make_named_images):
    path = make_named_images(["E.jpg"])[0]
    bgr = image_ops.load_image_bgr(path)
    rng = random.Random(2)
    flat = params.draw_image_variation(rng, 0.0)
    image_params = dict(flat, blur=0.0, noise=0.0, vignette=0.0)
    neutral = {"exposure": 1.0, "temp_r": 1.0, "temp_b": 1.0, "tint_g": 1.0,
               "gamma": 1.0, "contrast": 1.0, "saturation": 1.0}
    brighter = dict(neutral, exposure=1.1)

    a = np.array(image_ops.render_bgr(bgr, neutral, image_params, 5)).mean()
    b = np.array(image_ops.render_bgr(bgr, brighter, image_params, 5)).mean()
    assert b > a


def test_save_jpeg(make_named_images, tmp_path):
    from PIL import Image

    path = make_named_images(["S.jpg"])[0]
    bgr = image_ops.load_image_bgr(path)
    rng = random.Random(3)
    group = params.draw_group_photometric(rng, 0.05, 0.02)
    image_params = params.draw_image_variation(rng, 2.0)
    pil = image_ops.render_bgr(bgr, group, image_params, 9)
    out = tmp_path / "out.jpg"
    image_ops.save_jpeg(pil, out, 90)
    assert out.exists() and out.stat().st_size > 0
    with Image.open(out) as im:
        assert im.size == (240, 180)
