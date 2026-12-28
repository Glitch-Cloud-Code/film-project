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


def _stage(*things):
    """Half-size green plate with textured boxes (x, y, w, h, colour)."""
    img = np.zeros((270, 480, 3), np.float32)
    img[..., 1] = 0.7
    for x, y, w, h, colour in things:
        stripes = 0.85 + 0.15 * np.sin(np.arange(h) / 4)[:, None, None]
        img[y:y + h, x:x + w] = np.float32(colour) * stripes
    return img


def test_person_keeps_number_behind_another():
    follower = im.Follower()
    for t in range(80):
        labels = follower.follow(_stage(
            (40 + 4 * t, 80, 40, 120, (0.2, 0.2, 0.8)),      # walks behind
            (200, 70, 50, 150, (0.8, 0.3, 0.3))))            # stands in front
    front, back = labels[100, 220], labels[100, 40 + 4 * 79 + 20]
    assert follower.count == 2 and front != back
    assert (labels == back).sum() > 0.95 * 40 * 120
    assert labels[100, 100] == 0
    # number 2 or 1, but the same as at the start
    start = im.Follower().follow(_stage((40, 80, 40, 120, (0.2, 0.2, 0.8)),
                                        (200, 70, 50, 150, (0.8, 0.3, 0.3))))
    assert start[100, 60] == back


def test_equipment_and_crosses_are_no_subjects():
    follower = im.Follower()
    for _ in range(3):
        labels = follower.follow(_stage(
            (440, 0, 40, 270, (0.3, 0.2, 0.1)),              # post at the edge
            (100, 100, 24, 5, (0.9, 0.9, 0.9)),              # cross
            (110, 91, 5, 24, (0.9, 0.9, 0.9)),
            (250, 80, 40, 120, (0.7, 0.3, 0.3))))
    assert follower.count == 1
    assert labels[100, 460] == im.STUDIO


def test_late_arrival_is_followed_back_to_the_edge():
    follower, plates, seen = im.Follower(), [], []
    for t in range(20):
        x = -30 + 4 * t
        plates.append(_stage((max(0, x), 80, 40 + min(0, x), 120,
                              (0.2, 0.2, 0.8))))
        seen.append(follower.follow(plates[-1]))
    number, birth = follower.births[0]
    later = seen[birth - 1] == number
    for t in range(birth - 2, 4, -1):
        later = im.trace_back(plates[t], seen[t], later, (-4, 0))
        assert later is not None and later.sum() > 0.9 * 120 * max(
            1, 40 + min(0, -30 + 4 * t))


def test_ownership_covers_soft_edges_once():
    labels = np.zeros((60, 100), np.uint8)
    labels[10:50, 20:50], labels[10:50, 50:80] = 1, 2
    a, b = im.ownership(labels, [[1], [2]], reach=10)
    assert a[30, 15] and not b[30, 15] and b[30, 85] and not a[30, 85]
    assert (a & b).any(0).sum() == 4
