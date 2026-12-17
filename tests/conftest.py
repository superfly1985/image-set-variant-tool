# -*- coding: utf-8 -*-
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "src", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


@pytest.fixture
def sample_image_path() -> Path:
    return Path(__file__).resolve().parent / "fixtures" / "sample.jpg"


@pytest.fixture
def make_named_images(tmp_path):
    """生成指定名字的测试图片，返回路径列表。"""

    def _make(names, size=(240, 180), folder="src"):
        folder_path = tmp_path / folder
        folder_path.mkdir(parents=True, exist_ok=True)
        out = []
        for i, name in enumerate(names):
            im = Image.new("RGB", size, (30 + i * 50, 110, 170))
            draw = ImageDraw.Draw(im)
            draw.rectangle((10, 10, size[0] // 2, size[1] // 2), fill=(220, 60, 40))
            draw.ellipse((size[0] // 2, size[1] // 2, size[0] - 10, size[1] - 10), fill=(30, 40, 60))
            path = folder_path / name
            im.save(path, "JPEG", quality=92)
            out.append(path)
        return out

    return _make
