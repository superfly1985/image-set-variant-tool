# -*- coding: utf-8 -*-
import threading

from PIL import Image

from core import generator


def test_set_mode_structure(make_named_images, tmp_path):
    srcs = make_named_images(["A.jpg", "B.jpg", "C.jpg"])
    out = tmp_path / "out"
    events = []
    result = generator.generate_set(
        srcs, out, count=4, max_angle=2.0, exposure_amp=0.05, wb_amp=0.02,
        mode=generator.MODE_SET, seed=7,
        progress_cb=lambda done, total, text: events.append((done, total)),
    )
    assert result.cancelled is False
    assert result.success == 12
    assert result.total_planned == 12
    assert result.failures == []
    assert sorted(p.name for p in out.iterdir()) == ["A_01", "A_02", "A_03", "A_04"]
    for k in range(1, 5):
        names = sorted(p.name for p in (out / f"A_{k:02d}").iterdir())
        assert names == [f"A_{k:02d}.jpg", f"B_{k:02d}.jpg", f"C_{k:02d}.jpg"]
    with Image.open(out / "A_01" / "A_01.jpg") as im:
        assert im.size == (240, 180)
    assert len(events) == 12
    assert events[-1] == (12, 12)


def test_set_mode_collision_adds_suffix(make_named_images, tmp_path):
    srcs = make_named_images(["A.jpg", "B.jpg"])
    out = tmp_path / "out"
    generator.generate_set(srcs, out, count=2, max_angle=0.0, exposure_amp=0.0,
                           wb_amp=0.0, mode=generator.MODE_SET, seed=1)
    result = generator.generate_set(srcs, out, count=1, max_angle=0.0, exposure_amp=0.0,
                                    wb_amp=0.0, mode=generator.MODE_SET, seed=2)
    assert result.success == 2
    assert (out / "A_01").is_dir() and (out / "A_01 (2)").is_dir()


def test_image_mode_structure(make_named_images, tmp_path):
    srcs = make_named_images(["A.jpg", "B.jpg", "C.jpg"])
    out = tmp_path / "out"
    result = generator.generate_set(
        srcs, out, count=3, max_angle=2.0, exposure_amp=0.05, wb_amp=0.02,
        mode=generator.MODE_IMAGE, seed=11,
    )
    assert result.success == 9
    assert sorted(p.name for p in out.iterdir()) == ["A_按图", "B_按图", "C_按图"]
    for stem in ("A", "B", "C"):
        names = sorted(p.name for p in (out / f"{stem}_按图").iterdir())
        assert names == [f"{stem}_01.jpg", f"{stem}_02.jpg", f"{stem}_03.jpg"]


def test_duplicate_stems_in_set_mode(make_named_images, tmp_path):
    s1 = make_named_images(["A.jpg", "B.jpg"], folder="s1")
    s2 = make_named_images(["A.jpg"], folder="s2")
    out = tmp_path / "out"
    result = generator.generate_set(
        [s1[0], s2[0], s1[1]], out, count=2, max_angle=0.0, exposure_amp=0.0,
        wb_amp=0.0, mode=generator.MODE_SET, seed=5,
    )
    assert result.success == 6
    names = sorted(p.name for p in (out / "A_01").iterdir())
    assert names == ["A_01 (2).jpg", "A_01.jpg", "B_01.jpg"]


def test_duplicate_stems_in_image_mode(make_named_images, tmp_path):
    s1 = make_named_images(["A.jpg", "B.jpg"], folder="s1")
    s2 = make_named_images(["A.jpg"], folder="s2")
    out = tmp_path / "out"
    result = generator.generate_set(
        [s1[0], s2[0], s1[1]], out, count=1, max_angle=0.0, exposure_amp=0.0,
        wb_amp=0.0, mode=generator.MODE_IMAGE, seed=5,
    )
    assert result.success == 3
    assert sorted(p.name for p in out.iterdir()) == ["A_按图", "A_按图 (2)", "B_按图"]


def test_group_sync_and_independent_geometry(make_named_images, tmp_path, monkeypatch):
    srcs = make_named_images(["A.jpg", "B.jpg", "C.jpg"])
    calls = []

    def fake_render(src_img, group, image_params, seed):
        calls.append((dict(group), dict(image_params), seed))
        return Image.new("RGB", (8, 8), (10, 20, 30))

    monkeypatch.setattr(generator.image_ops, "render_rgb", fake_render)
    result = generator.generate_set(
        srcs, tmp_path / "out", count=3, max_angle=3.5, exposure_amp=0.06,
        wb_amp=0.03, mode=generator.MODE_SET, seed=42,
    )
    assert result.success == 9
    assert len(calls) == 9

    shared_keys = ["exposure", "temp_r", "temp_b", "tint_g", "gamma", "contrast", "saturation"]
    for k in range(3):
        group_calls = calls[k * 3:(k + 1) * 3]
        for key in shared_keys:
            assert len({round(c[0][key], 12) for c in group_calls}) == 1, key
        geoms = {(round(c[1]["yaw"], 12), round(c[1]["pitch"], 12),
                  round(c[1]["roll"], 12), round(c[1]["panx"], 12)) for c in group_calls}
        assert len(geoms) == 3
        assert len({c[2] for c in group_calls}) == 3

    # 不同组之间，共享参数应重新抽取（至少一个不同）
    assert (calls[0][0]["exposure"], calls[0][0]["saturation"]) != \
           (calls[3][0]["exposure"], calls[3][0]["saturation"])


def test_image_mode_same_group_sync(make_named_images, tmp_path, monkeypatch):
    srcs = make_named_images(["A.jpg", "B.jpg"])
    calls = []

    def fake_render(src_img, group, image_params, seed):
        calls.append((dict(group), dict(image_params), seed))
        return Image.new("RGB", (8, 8), (10, 20, 30))

    monkeypatch.setattr(generator.image_ops, "render_rgb", fake_render)
    generator.generate_set(srcs, tmp_path / "out", count=2, max_angle=2.0, exposure_amp=0.06,
                           wb_amp=0.03, mode=generator.MODE_IMAGE, seed=9)
    assert len(calls) == 4
    # 第 k 组在 calls 里的位置是 [2*(k-1), 2*(k-1)+1]
    for k in range(2):
        pair = calls[k * 2:(k + 1) * 2]
        assert pair[0][0] == pair[1][0]
        assert pair[0][1]["yaw"] != pair[1][1]["yaw"]


def test_cancel_before_start(make_named_images, tmp_path):
    srcs = make_named_images(["A.jpg", "B.jpg"])
    event = threading.Event()
    event.set()
    result = generator.generate_set(
        srcs, tmp_path / "out", count=2, max_angle=2.0, exposure_amp=0.05, wb_amp=0.02,
        mode=generator.MODE_SET, seed=1, cancel_event=event,
    )
    assert result.cancelled is True
    assert result.success == 0


def test_invalid_source_is_skipped(make_named_images, tmp_path):
    srcs = make_named_images(["A.jpg", "B.jpg"])
    bad = tmp_path / "bad.jpg"
    bad.write_text("not an image", encoding="utf-8")
    result = generator.generate_set(
        [srcs[0], bad, srcs[1]], tmp_path / "out", count=1, max_angle=1.0,
        exposure_amp=0.05, wb_amp=0.02, mode=generator.MODE_IMAGE, seed=3,
    )
    assert result.success == 2
    assert result.total_planned == 2
    assert len(result.failures) == 1
    assert "bad.jpg" in result.failures[0]
