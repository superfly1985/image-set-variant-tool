# -*- coding: utf-8 -*-
from core import naming


def test_digits_and_index():
    assert naming.digits_for_count(10) == 2
    assert naming.digits_for_count(99) == 2
    assert naming.digits_for_count(100) == 3
    assert naming.index_text(7, 10) == "07"
    assert naming.index_text(7, 100) == "007"


def test_group_folder_name():
    assert naming.group_folder_name("A", 1, 10) == "A_01"
    assert naming.group_folder_name("A", 12, 100) == "A_012"


def test_image_folder_name():
    assert naming.image_folder_name("A") == "A_按图"
    assert naming.image_folder_name("IMG_001") == "IMG_001_按图"


def test_resolve_unique_dir(tmp_path):
    (tmp_path / "A_01").mkdir()
    assert naming.resolve_unique_dir(tmp_path, "A_01").name == "A_01 (2)"
    (tmp_path / "A_01 (2)").mkdir()
    assert naming.resolve_unique_dir(tmp_path, "A_01").name == "A_01 (3)"
    assert naming.resolve_unique_dir(tmp_path, "B_01").name == "B_01"


def test_resolve_unique_file(tmp_path):
    (tmp_path / "A_01.jpg").write_bytes(b"x")
    assert naming.resolve_unique_file(tmp_path, "A_01", ".jpg").name == "A_01 (2).jpg"
    (tmp_path / "A_01 (2).jpg").write_bytes(b"x")
    assert naming.resolve_unique_file(tmp_path, "A_01", ".jpg").name == "A_01 (3).jpg"
    assert naming.resolve_unique_file(tmp_path, "B_01", ".jpg").name == "B_01.jpg"
