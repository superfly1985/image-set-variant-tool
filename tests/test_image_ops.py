# -*- coding: utf-8 -*-
import random

from PIL import Image, ImageStat

from core import image_ops, params


def test_load_sample_image(sample_image_path):
    img = image_ops.load_image_rgb(sample_image_path)
    assert img.size == (1280, 1707)
    assert img.mode == "RGB"


def test_render_preserves_size_and_is_deterministic(sample_image_path):
    src = image_ops.load_image_rgb(sample_image_path)
    rng = random.Random(1)
    group = params.draw_group_photometric(rng, 0.06, 0.03)
    image_params = params.draw_image_variation(rng, 3.5)

    im1 = image_ops.render_rgb(src, group, image_params, 123)
    im2 = image_ops.render_rgb(src, group, image_params, 123)
    assert im1.size == (1280, 1707)
    assert im1.mode == "RGB"
    assert im1.tobytes() == im2.tobytes()

    im3 = image_ops.render_rgb(src, group, image_params, 124)
    assert im1.tobytes() != im3.tobytes()


def test_exposure_brightens_image(make_named_images):
    path = make_named_images(["E.jpg"])[0]
    src = image_ops.load_image_rgb(path)
    rng = random.Random(2)
    flat = params.draw_image_variation(rng, 0.0)
    image_params = dict(flat, blur=0.0, noise=0.0, vignette=0.0)
    neutral = {"exposure": 1.0, "temp_r": 1.0, "temp_b": 1.0, "tint_g": 1.0,
               "gamma": 1.0, "contrast": 1.0, "saturation": 1.0}
    brighter = dict(neutral, exposure=1.1)

    a = sum(ImageStat.Stat(image_ops.render_rgb(src, neutral, image_params, 5)).mean) / 3.0
    b = sum(ImageStat.Stat(image_ops.render_rgb(src, brighter, image_params, 5)).mean) / 3.0
    assert b > a


def test_save_jpeg(make_named_images, tmp_path):
    path = make_named_images(["S.jpg"])[0]
    src = image_ops.load_image_rgb(path)
    rng = random.Random(3)
    group = params.draw_group_photometric(rng, 0.05, 0.02)
    image_params = params.draw_image_variation(rng, 2.0)
    pil = image_ops.render_rgb(src, group, image_params, 9)
    out = tmp_path / "out.jpg"
    image_ops.save_jpeg(pil, out, 90)
    assert out.exists() and out.stat().st_size > 0
    with Image.open(out) as im:
        assert im.size == (240, 180)
