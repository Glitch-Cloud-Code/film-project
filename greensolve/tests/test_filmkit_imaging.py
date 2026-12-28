"""Maths of the Film Kit add-on, without Blender."""

import importlib.util
import os

import numpy as np

PATH = os.path.join(os.path.dirname(__file__), "..", "blender_addon",
                    "filmkit", "imaging.py")
spec = importlib.util.spec_from_file_location("filmkit_imaging", PATH)
im = importlib.util.module_from_spec(spec)
spec.loader.exec_module(im)


def test_components_joins_a_u_shape():
    m = np.zeros((8, 9), bool)
    m[1:6, 1] = m[1:6, 5] = m[5, 1:6] = True
    m[1, 8] = True
    labels, parts = im.components(m)
    assert sorted(p[4] for p in parts) == [1, 13]
    assert labels[1, 1] == labels[1, 5] != labels[1, 8]


def test_inflate_gives_a_ball():
    y, x = np.mgrid[-32:32, -32:32] + 0.5
    nx, ny, nz = im.inflate((np.hypot(x, y) < 24).astype(np.float32))
    assert nz[32, 32] > 0.98
    assert abs(nx[32, 48] - 16.5 / 24) < 0.12     # right side looks right
    assert ny[16, 32] > 0.5                       # upper side looks up


def test_lens_ray_and_map_are_inverse():
    lens = im.Lens(1252.0, -0.28, 0.123, -0.033, 1920, 1080)
    u, v = lens.source_maps()
    for px, py in ((100, 100), (960, 540), (1700, 900)):
        ray = lens.ray(u[py, px] + 0.5, v[py, px] + 0.5)
        assert abs(ray[0] * 1252 + 960 - (px + 0.5)) < 0.1
        assert abs(-ray[1] * 1252 + 540 - (py + 0.5)) < 0.1


def test_floor_is_chosen_over_wall():
    rng = np.random.default_rng(1)
    floor = np.c_[rng.uniform(-2, 2, 8), rng.uniform(1, 4, 8), np.zeros(8)]
    wall = np.c_[rng.uniform(-2, 2, 12), np.full(12, 5.0),
                 rng.uniform(0.3, 3, 12)]
    _, normal, index = im.find_floor(np.r_[wall, floor], np.array([0, 0, 1.0]),
                                     np.array([0, 0, 1.5]))
    assert sorted(index) == list(range(12, 20))
    assert normal[2] > 0.999


def test_light_and_dark_marks_are_found():
    img = np.zeros((200, 200, 3), np.float32)
    img[..., 1] = 0.7
    img[60:64, 50:70] = img[52:72, 58:62] = (0.9, 0.9, 0.9)
    img[140:144, 120:140] = img[132:152, 128:132] = (0.05, 0.3, 0.05)
    marks = im.find_marks(im.boost(img[..., 1]), im.is_green(img), None)
    assert len(marks) == 2
    assert abs(marks[0][0] - 120) < 3 and abs(marks[0][1] - 124) < 3
